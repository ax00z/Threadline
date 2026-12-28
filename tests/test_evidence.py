"""Evidence handling: nothing is lost silently, dates are read one way per file,
and the original file can be tied to what was imported."""

import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from threadline.api import app
from threadline.crypto import hash_file
from threadline.parser import ParseReport, parse_file

client = TestClient(app)
ROOT = Path(__file__).resolve().parent.parent
LRM, RLM = "\u200e", "\u200f"


def parse(tmp_path, text, name="chat.txt", order="auto"):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    report = ParseReport()
    return list(parse_file(str(p), order, report)), report


# --- dates -----------------------------------------------------------------

def test_day_first_is_detected_from_the_whole_file(tmp_path):
    # Only the last line proves the order; the first must be read the same way.
    msgs, rep = parse(tmp_path, "[01/12/2026, 09:15:00] A: x\n[13/12/2026, 09:16:00] B: y\n")
    assert [m.timestamp for m in msgs] == ["2026-12-01T09:15:00", "2026-12-13T09:16:00"]
    assert (rep.date_order, rep.date_order_basis) == ("dmy", "detected")
    assert rep.warnings() == []


def test_month_first_is_still_detected(tmp_path):
    msgs, rep = parse(tmp_path, "[1/2/25, 2:34 PM] A: x\n[1/15/25, 2:34 PM] A: y\n")
    assert msgs[0].timestamp == "2025-01-02T14:34:00"
    assert (rep.date_order, rep.date_order_basis) == ("mdy", "detected")


def test_ambiguous_dates_warn_and_can_be_set(tmp_path):
    chat = "[01/12/2026, 09:15:00] A: x\n"
    _, rep = parse(tmp_path, chat)
    assert rep.date_order_basis == "assumed"
    assert any("two ways" in w for w in rep.warnings())
    msgs, rep = parse(tmp_path, chat, order="dmy")
    assert msgs[0].timestamp == "2026-12-01T09:15:00"
    assert rep.warnings() == []


def test_impossible_date_keeps_the_message(tmp_path):
    msgs, rep = parse(tmp_path, "[13/12/2026, 09:15] A: x\n[12/25/2026, 09:16] B: y\n")
    assert [m.body for m in msgs] == ["x", "y"]
    assert rep.date_order_basis == "conflict"
    assert rep.undated == 1
    assert len(rep.warnings()) == 2


@pytest.mark.parametrize("t,expected", [
    ("12:05 am", "00:05:00"), ("12:05 PM", "12:05:00"), ("2:05\u202fpm", "14:05:00"), ("2:05 p.m.", "14:05:00"),
])
def test_twelve_hour_clock(tmp_path, t, expected):
    msgs, _ = parse(tmp_path, f"[13/12/2026, {t}] A: x\n")
    assert msgs[0].timestamp == f"2026-12-13T{expected}"


def test_csv_uses_one_order_for_every_row(tmp_path):
    csv = "timestamp,sender,body\n01/12/2026 09:00:00,A,x\n13/12/2026 09:00:00,B,y\n"
    msgs, rep = parse(tmp_path, csv, "sms.csv")
    assert [m.timestamp for m in msgs] == ["2026-12-01T09:00:00", "2026-12-13T09:00:00"]
    assert rep.date_order == "dmy"


# --- Arabic ----------------------------------------------------------------

def test_arabic_digits_comma_and_am_pm(tmp_path):
    chat = "[٠١/١٢/٢٠٢٦، ٩:١٥:٠٠ ص] أحمد: أرسل ٥٠٠ درهم\n[٠١/١٢/٢٠٢٦، ٩:١٦:٠٠ م] سارة: تمام\n"
    msgs, rep = parse(tmp_path, chat)
    assert [m.timestamp for m in msgs] == ["2026-12-01T09:15:00", "2026-12-01T21:16:00"]
    assert msgs[0].sender == "أحمد"
    assert msgs[0].body == "أرسل ٥٠٠ درهم"  # digits in the message stay as written
    assert rep.date_order == "dmy"


def test_direction_marks_do_not_hide_or_split_people(tmp_path):
    chat = f"{RLM}[13/12/2026, 9:15 ص] أحمد: مرحبا\n[13/12/2026, 9:16 ص] {RLM}أحمد{LRM}: {RLM}تمام\n"
    msgs, _ = parse(tmp_path, chat)
    assert {m.sender for m in msgs} == {"أحمد"}
    assert msgs[1].body == f"{RLM}تمام"


# --- nothing disappears ----------------------------------------------------

@pytest.mark.parametrize("body", [
    "I left the money", "he added me yesterday", "removed the sim", "phone turned off", "she created group chats",
])
def test_ordinary_words_are_not_system_notices(tmp_path, body):
    msgs, rep = parse(tmp_path, f"[13/12/2026, 09:15] A: {body}\n")
    assert [m.body for m in msgs] == [body]
    assert rep.excluded == []


def test_notice_is_not_glued_to_previous_message(tmp_path):
    chat = "[13/12/2026, 09:15] A: hello\n[13/12/2026, 09:16] B added C\n[13/12/2026, 09:17] C: hi\n"
    msgs, rep = parse(tmp_path, chat)
    assert [m.body for m in msgs] == ["hello", "hi"]
    assert [(e["line_number"], e["reason"]) for e in rep.excluded] == [(2, "system notice")]


def test_marked_notice_is_excluded_and_recorded(tmp_path):
    msgs, rep = parse(tmp_path, f"[13/12/2026, 09:15] Group: {LRM}B left\n[13/12/2026, 09:16] B: {LRM}image omitted\n")
    assert [m.body for m in msgs] == [f"{LRM}image omitted"]
    assert "B left" in rep.excluded[0]["text"]


def test_multiline_keeps_blank_lines_and_points_at_first_line(tmp_path):
    msgs, _ = parse(tmp_path, "[13/12/2026, 09:15] A: one\n\ntwo\n[13/12/2026, 09:16] B: x\n")
    assert msgs[0].body == "one\n\ntwo"
    assert [m.line_number for m in msgs] == [1, 4]


def test_telegram_media_is_reported(tmp_path):
    data = [{"type": "message", "from": "A", "date": "2026-12-01T09:00:00", "text": "", "photo": "p.jpg"},
            {"type": "message", "from": "A", "date": "2026-12-01T09:01:00", "text": "hi"}]
    msgs, rep = parse(tmp_path, json.dumps(data), "t.json")
    assert len(msgs) == 1
    assert rep.excluded == [{"line_number": 0, "reason": "no text", "text": "photo"}]


# --- custody ---------------------------------------------------------------

CHAT = "[13/12/2026, 09:15] أحمد: I left the \"money\"\tthere\n[13/12/2026, 09:16] B: ok 👍\nsecond line\n"


def test_hash_file_matches_sha256(tmp_path):
    p = tmp_path / "x.bin"
    p.write_bytes(b"\xff\x00evidence")
    assert hash_file(str(p)) == {"sha256": hashlib.sha256(b"\xff\x00evidence").hexdigest(), "size_bytes": 10}


def test_upload_reports_source_hash_and_decisions():
    raw = CHAT.encode()
    d = client.post("/api/upload", files={"file": ("c.txt", raw, "text/plain")}).json()
    assert d["source"]["sha256"] == hashlib.sha256(raw).hexdigest()
    assert d["source"]["filename"] == "c.txt"
    assert d["parse_report"]["date_order"] == "dmy"
    assert d["chain"] == {"valid": True, "checked": 2, "broken_at": None}


def test_upload_date_order():
    f = {"file": ("c.txt", "[01/12/2026, 09:15] A: x\n", "text/plain")}
    d = client.post("/api/upload", files=f, data={"date_order": "dmy"}).json()
    assert d["messages"][0]["timestamp"] == "2026-12-01T09:15:00"
    assert client.post("/api/upload", files=f, data={"date_order": "ymd"}).status_code == 400


def test_upload_actually_verifies_the_chain(monkeypatch):
    import threadline.api as api

    def tamper(messages):
        messages[1]["body"] = "changed"
        return None

    monkeypatch.setattr(api, "analyze_intel", tamper)
    d = client.post("/api/upload", files={"file": ("c.txt", CHAT, "text/plain")}).json()
    assert d["chain"]["valid"] is False
    assert d["chain"]["broken_at"] == 1


@pytest.fixture(scope="session")
def verifier(tmp_path_factory):
    if not shutil.which("cargo"):
        pytest.skip("cargo not installed")
    target = tmp_path_factory.mktemp("target")
    r = subprocess.run(["cargo", "build", "-q", "--release", "--target-dir", str(target)],
                       cwd=ROOT / "rust", capture_output=True, text=True)
    if r.returncode:
        pytest.skip(f"rust build failed: {r.stderr[-200:]}")
    return target / "release" / "threadline-verify"


def test_exported_messages_pass_the_rust_verifier(verifier, tmp_path):
    msgs = client.post("/api/upload", files={"file": ("c.txt", CHAT, "text/plain")}).json()["messages"]
    out = tmp_path / "e.jsonl"

    def check():
        out.write_text("\n".join(json.dumps(m, ensure_ascii=False) for m in msgs), encoding="utf-8")
        return subprocess.run([str(verifier), str(out)], capture_output=True).returncode

    assert check() == 0
    msgs[0]["body"] += "!"
    assert check() == 2


# --- CLI -------------------------------------------------------------------

def run_cli(*args):
    env = {"PYTHONPATH": str(ROOT / "src"), "PYTHONDONTWRITEBYTECODE": "1", "PYTHONIOENCODING": "utf-8"}
    return subprocess.run([sys.executable, "-m", "threadline", "parse", *map(str, args)],
                          capture_output=True, text=True, encoding="utf-8", env=env)


def test_cli_fails_loudly_when_nothing_is_found(tmp_path):
    p = tmp_path / "c.txt"
    p.write_text("not a chat\n", encoding="utf-8")
    r = run_cli(p)
    assert r.returncode == 2
    assert "no messages found" in r.stderr


def test_cli_chain_and_report(tmp_path):
    p, rep, out = tmp_path / "c.txt", tmp_path / "r.json", tmp_path / "o.jsonl"
    p.write_text(CHAT, encoding="utf-8")
    r = run_cli(p, "--chain", "--report", rep, "-o", out)
    assert r.returncode == 0, r.stderr
    assert json.loads(rep.read_text(encoding="utf-8"))["source"]["sha256"] == hash_file(str(p))["sha256"]
    assert "chain_hash" in json.loads(out.read_text(encoding="utf-8").splitlines()[0])
