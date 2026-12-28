from __future__ import annotations
import csv
import json
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Generator

from .models import Message

DATE_ORDERS = ("auto", "dmy", "mdy")


@dataclass
class ParseReport:
    """What the parser decided and what it left out.

    An investigator has to be able to see anything that did not become a
    message, so nothing is skipped without an entry here.
    """
    source_format: str = ""
    messages: int = 0
    date_order: str = ""        # "dmy", "mdy", or "" when the format has no ambiguity
    date_order_basis: str = ""  # set | detected | arabic | assumed | conflict
    undated: int = 0            # messages kept with an empty or unreadable timestamp
    excluded: list[dict] = field(default_factory=list)  # {line_number, reason, text}

    def exclude(self, line_number: int, reason: str, text: str) -> None:
        self.excluded.append({"line_number": line_number, "reason": reason, "text": text})

    def warnings(self) -> list[str]:
        out = []
        if self.date_order_basis == "assumed":
            label = "month/day" if self.date_order == "mdy" else "day/month"
            out.append(f"Dates could be read two ways. Assumed {label}; confirm before relying on them.")
        elif self.date_order_basis == "conflict":
            out.append("Some dates only work as day/month and others only as month/day. Check them by hand.")
        if self.undated:
            out.append(f"{self.undated} message(s) kept without a readable timestamp.")
        if self.excluded:
            out.append(f"{len(self.excluded)} item(s) were not imported as messages. See the excluded list.")
        return out

    def to_dict(self) -> dict:
        return {**asdict(self), "warnings": self.warnings()}


# ---------------------------------------------------------------------------
# WhatsApp
# ---------------------------------------------------------------------------

# Invisible direction marks that phones put around right-to-left text, plus BOM.
_INVISIBLE = "\u200e\u200f\u061c\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069\ufeff"
_STRIP_INVISIBLE = {ord(c): None for c in _INVISIBLE}

# Arabic-Indic and Persian digits, and the Arabic comma. One-to-one, so offsets hold.
_TO_LATIN = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹،", "01234567890123456789,")
_ARABIC_HEADER = re.compile("[٠-٩۰-۹،صم]")

_DATE = r"(\d{1,4}[/.\-]\d{1,2}[/.\-]\d{1,4})"
_TIME = r"(\d{1,2}:\d{2}(?::\d{2})?(?:\s*(?:[AaPp]\.?\s?[Mm]\.?|[صم]))?)"

# [1/15/25, 2:34:00 PM] ...   |   1/15/25, 2:34 AM - ...
_BRACKET = re.compile(rf"^\[{_DATE},?\s*{_TIME}\]\s*(.*)$", re.DOTALL)
_DASH = re.compile(rf"^{_DATE},?\s*{_TIME}\s*-\s*(.*)$", re.DOTALL)

# WhatsApp compact (no delimiters):  [010125, 080000] Name: body  (MMDDYY, HHMMSS)
_COMPACT = re.compile(r"^\[(\d{6}),\s*(\d{6})\]\s*(.*)$", re.DOTALL)

_SENDER = re.compile(r"^([^:]+):(?:\s+|$)")

_ENCRYPTION_NOTICE = "messages and calls are end-to-end encrypted"
_NOTICE_TOKENS = (
    "created group",
    "created this group",
    "added",
    "removed",
    "left",
    "changed the subject",
    "changed this group",
    "changed the group",
    "changed their phone number",
    "security code",
    "joined using",
    "pinned a message",
    "disappearing messages",
    "turned on",
    "turned off",
)


def _is_system(raw_body: str) -> bool:
    """True only for notices WhatsApp wrote itself.

    People type words like "left" and "added" all the time, so a keyword is not
    enough. WhatsApp puts an invisible U+200E mark in front of its own notices.
    """
    body = raw_body.lstrip()
    lo = body.translate(_STRIP_INVISIBLE).lower()
    if lo.startswith(_ENCRYPTION_NOTICE):
        return True
    return body.startswith("\u200e") and any(t in lo for t in _NOTICE_TOKENS)


def _match_header(line: str):
    """Return (kind, date, time, rest, is_arabic) or None.

    Only the date and time are normalised. `rest` is the original text.
    """
    if not line or line[0] not in _HEADER_START:
        return None
    # A header is short; matching a prefix keeps long bodies cheap.
    visible = [i for i, c in enumerate(line[:80]) if c not in _INVISIBLE]
    head = "".join(line[i] for i in visible)
    norm = head.translate(_TO_LATIN)
    for kind, pattern in (("std", _BRACKET), ("std", _DASH), ("compact", _COMPACT)):
        m = pattern.match(norm)
        if not m:
            continue
        # Resume right after the last header character, keeping any mark that
        # follows it: _is_system needs to see it.
        rest = line[visible[m.start(3) - 1] + 1:]
        arabic = bool(_ARABIC_HEADER.search(head[: m.start(3)]))
        return kind, m.group(1), m.group(2), rest, arabic
    return None


_HEADER_START = set("[0123456789٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹" + _INVISIBLE)


def _date_votes(date_str: str) -> tuple[bool, bool]:
    """(only works as day-first, only works as month-first)"""
    a, b = (int(x) for x in re.split(r"[/.\-]", date_str)[:2])
    return 12 < a <= 31 and b <= 12, 12 < b <= 31 and a <= 12


def _decide_order(day_first: int, month_first: int, arabic: bool) -> tuple[str, str]:
    if day_first and month_first:
        return ("dmy" if day_first >= month_first else "mdy"), "conflict"
    if day_first:
        return "dmy", "detected"
    if month_first:
        return "mdy", "detected"
    if arabic:
        return "dmy", "arabic"
    return "mdy", "assumed"


def _whatsapp_date_order(path: str) -> tuple[str, str]:
    """One order for the whole file, from every date in it.

    Deciding line by line would read 01/12 as January and 13/12 as December in
    the same chat.
    """
    day_first = month_first = 0
    arabic = seen = False
    with open(path, encoding="utf-8", errors="replace") as fh:
        for raw in fh:
            h = _match_header(raw.rstrip("\r\n"))
            if not h or h[0] == "compact" or re.match(r"\d{4}", h[1]):
                continue
            seen = True
            d, m = _date_votes(h[1])
            day_first += d
            month_first += m
            arabic = arabic or h[4]
    return _decide_order(day_first, month_first, arabic) if seen else ("", "")


def _parse_whatsapp_ts(date_str: str, time_str: str, order: str) -> str:
    """ISO timestamp, or "" when the date is impossible in this order."""
    a, b, c = (int(x) for x in re.split(r"[/.\-]", date_str))
    if a > 999:
        year, month, day = a, b, c
    elif order == "dmy":
        day, month, year = a, b, c
    else:
        month, day, year = a, b, c
    if year < 100:
        year += 2000

    hour, minute, *sec = (int(x) for x in re.findall(r"\d+", time_str))
    marker = re.sub(r"[\d:.\s]", "", time_str).lower()
    if marker in ("pm", "م") and hour < 12:
        hour += 12
    elif marker in ("am", "ص") and hour == 12:
        hour = 0
    try:
        return datetime(year, month, day, hour, minute, sec[0] if sec else 0).isoformat()
    except ValueError:
        return ""


def _parse_compact_ts(date_str: str, time_str: str) -> str:
    """Parse compact MMDDYY, HHMMSS format (no delimiters)."""
    try:
        return datetime.strptime(date_str + time_str, "%m%d%y%H%M%S").isoformat()
    except ValueError:
        return ""


def _parse_whatsapp(path: str, date_order: str, report: ParseReport) -> Generator[Message, None, None]:
    if date_order == "auto":
        order, basis = _whatsapp_date_order(path)
    else:
        order, basis = date_order, "set"
    report.date_order, report.date_order_basis = order, basis

    pending: Message | None = None

    with open(path, encoding="utf-8", errors="replace") as fh:
        for line_num, raw in enumerate(fh, 1):
            line = raw.rstrip("\r\n")
            h = _match_header(line)

            if not h:
                if pending:
                    pending.body += "\n" + line
                elif line.strip():
                    report.exclude(line_num, "text before first message", line)
                continue

            if pending:
                yield _finish(pending)
                pending = None

            kind, date_str, time_str, rest, _ = h
            who = _SENDER.match(rest)
            # No "Name:" means WhatsApp wrote the line. It must not be glued on
            # to the previous person's message.
            if not who or _is_system(rest[who.end():]):
                report.exclude(line_num, "system notice", line)
                continue

            if kind == "compact":
                ts = _parse_compact_ts(date_str, time_str)
            else:
                ts = _parse_whatsapp_ts(date_str, time_str, order)
            pending = Message(
                timestamp=ts,
                sender=who.group(1).translate(_STRIP_INVISIBLE).strip(),
                body=rest[who.end():],
                line_number=line_num,
                source_format="whatsapp",
            )

    if pending:
        yield _finish(pending)


def _finish(msg: Message) -> Message:
    msg.body = msg.body.strip()
    return msg


def _parse_telegram(path: str, report: ParseReport) -> Generator[Message, None, None]:
    with open(path, encoding="utf-8", errors="replace") as fh:
        data = json.load(fh)

    messages = data if isinstance(data, list) else data.get("messages", [])

    for i, msg in enumerate(messages):
        if msg.get("type") != "message":
            report.exclude(i, "system notice", str(msg.get("action") or msg.get("type") or ""))
            continue

        # Resolve sender: from → from_id → forwarded_from → "Unknown"
        sender = msg.get("from") or None
        if not sender:
            fid = msg.get("from_id")
            if fid and str(fid) not in ("None", "null"):
                sender = str(fid)
        if not sender:
            sender = msg.get("forwarded_from") or "Unknown"

        ts_raw = msg.get("date") or msg.get("date_unixtime", "")

        if str(ts_raw).isdigit():
            ts = datetime.utcfromtimestamp(int(ts_raw)).strftime(
                "%Y-%m-%dT%H:%M:%S"
            )
        else:
            ts = str(ts_raw)

        text = msg.get("text", "")
        if isinstance(text, list):
            parts = []
            for part in text:
                if isinstance(part, str):
                    parts.append(part)
                elif isinstance(part, dict):
                    parts.append(part.get("text", ""))
            text = "".join(parts)

        if not text.strip():
            kind = msg.get("media_type") or ("photo" if msg.get("photo") else "file" if msg.get("file") else "empty")
            report.exclude(i, "no text", str(kind))
            continue

        # Store reply_to for graph edge building
        reply_to = msg.get("reply_to_message_id")

        yield Message(
            timestamp=ts,
            sender=str(sender),
            body=str(text).strip(),
            line_number=i,
            source_format="telegram",
            reply_to=reply_to,
            message_id=msg.get("id"),
        )


_CSV_TS_FORMATS = [
    "%Y-%m-%d %H:%M:%S",        # Standard
    "%Y-%m-%d %H:%M",           # No seconds
    "%b %d, %Y %I:%M %p",       # Aug 12, 2025 04:22 PM
    "%b %d, %Y %I:%M:%S %p",    # Aug 12, 2025 04:22:00 PM
    "%B %d, %Y %I:%M %p",       # August 12, 2025 04:22 PM
    "%Y/%m/%d %H:%M:%S",        # JP
]

# 01/12/2026 09:15[:00] [AM] — the order of the first two numbers is ambiguous
_NUMERIC_TS = re.compile(rf"^(\d{{1,2}}[/.\-]\d{{1,2}}[/.\-]\d{{2,4}}),?\s+{_TIME}$")


def _clean_ts(raw: str) -> str:
    return raw.translate(_STRIP_INVISIBLE).translate(_TO_LATIN).strip().strip('"')


def _normalize_ts(raw: str, order: str = "mdy") -> str:
    """Try to parse a timestamp string into ISO format."""
    raw = _clean_ts(raw)
    if not raw:
        return ""

    # Unix epoch (all digits, 10+ chars)
    if raw.isdigit() and len(raw) >= 10:
        try:
            return datetime.utcfromtimestamp(int(raw)).strftime("%Y-%m-%dT%H:%M:%S")
        except (ValueError, OSError):
            pass

    # Already ISO-ish
    if re.match(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}", raw):
        return raw.replace("Z", "")

    m = _NUMERIC_TS.match(raw)
    if m:
        return _parse_whatsapp_ts(m.group(1), m.group(2), order) or raw

    # Try known formats
    for fmt in _CSV_TS_FORMATS:
        try:
            return datetime.strptime(raw, fmt).strftime("%Y-%m-%dT%H:%M:%S")
        except ValueError:
            continue

    return raw


def _fuzzy_pick(row: dict, candidates: tuple) -> str:
    """Match column names flexibly: strip, lowercase, check if any candidate
    word appears in the column name or vice versa."""
    cleaned = {k.strip().lower(): v for k, v in row.items()}

    # Exact match first
    for c in candidates:
        if c in cleaned:
            return cleaned[c] or ""

    # Substring match: candidate appears inside column name
    for col_key, val in cleaned.items():
        for c in candidates:
            if c in col_key or col_key.startswith(c):
                return val or ""

    # Reverse substring: column name word appears in a candidate
    for col_key, val in cleaned.items():
        col_words = re.split(r"[\s_\-()]+", col_key)
        for word in col_words:
            if word and word in candidates:
                return val or ""

    return ""


_TS_KEYS = ("timestamp", "date", "datetime", "time", "sent", "date_sent", "created")
_FROM_KEYS = ("sender", "from", "from_name", "name", "author", "contact", "user", "party", "source", "originator")
_BODY_KEYS = ("body", "message", "text", "content", "msg")


def _csv_rows(path: str) -> Generator[dict, None, None]:
    with open(path, encoding="utf-8", errors="replace", newline="") as fh:
        sample = fh.read(8192)
        fh.seek(0)
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
        except csv.Error:
            dialect = csv.excel
        for row in csv.DictReader(fh, dialect=dialect):
            row.pop(None, None)  # cells beyond the header have no column name
            yield row


def _csv_date_order(path: str) -> tuple[str, str]:
    day_first = month_first = 0
    seen = False
    for row in _csv_rows(path):
        m = _NUMERIC_TS.match(_clean_ts(_fuzzy_pick(row, _TS_KEYS)))
        if m:
            seen = True
            d, mo = _date_votes(m.group(1))
            day_first += d
            month_first += mo
    return _decide_order(day_first, month_first, False) if seen else ("", "")


def _parse_csv(path: str, date_order: str, report: ParseReport) -> Generator[Message, None, None]:
    order, basis = _csv_date_order(path)
    if date_order != "auto" and order:
        order, basis = date_order, "set"
    report.date_order, report.date_order_basis = order, basis

    for i, row in enumerate(_csv_rows(path)):
        ts = _fuzzy_pick(row, _TS_KEYS)
        sender = _fuzzy_pick(row, _FROM_KEYS)
        body = _fuzzy_pick(row, _BODY_KEYS)
        if not body:
            report.exclude(i, "no text", " | ".join(v for v in row.values() if v))
            continue
        yield Message(
            timestamp=_normalize_ts(ts, order or "mdy") if ts else "",
            sender=sender or "Unknown",
            body=body.strip(),
            line_number=i,
            source_format="csv",
        )


def detect_format(path: str) -> str:
    p = Path(path)
    ext = p.suffix.lower()
    if ext == ".json":
        return "telegram"
    if ext == ".csv":
        return "csv"
    return "whatsapp"


def _is_iso(ts: str) -> bool:
    try:
        datetime.fromisoformat(ts)
        return True
    except ValueError:
        return False


def parse_file(
    path: str, date_order: str = "auto", report: ParseReport | None = None
) -> Generator[Message, None, None]:
    """Stream messages from an export.

    date_order: "dmy", "mdy", or "auto" to work it out from the whole file.
    report: pass a ParseReport to learn what was decided and left out. It is
    complete only once the generator is exhausted.
    """
    if date_order not in DATE_ORDERS:
        raise ValueError(f"date_order must be one of {DATE_ORDERS}")
    report = report if report is not None else ParseReport()
    report.source_format = fmt = detect_format(path)
    if fmt == "telegram":
        rows = _parse_telegram(path, report)
    elif fmt == "csv":
        rows = _parse_csv(path, date_order, report)
    else:
        rows = _parse_whatsapp(path, date_order, report)
    for msg in rows:
        report.messages += 1
        if not _is_iso(msg.timestamp):
            report.undated += 1
        yield msg
