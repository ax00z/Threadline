from __future__ import annotations
import re
from dataclasses import dataclass, asdict
from typing import Generator


@dataclass(slots=True)
class Entity:
    text: str
    label: str
    start: int
    end: int

    def to_dict(self) -> dict:
        return asdict(self)


# ---------------------------------------------------------------------------
# GLiNER — zero-shot NER (lazy loaded, optional)
# ---------------------------------------------------------------------------
_gliner_model = None
_gliner_tried = False


def _load_gliner():
    global _gliner_model, _gliner_tried
    if _gliner_tried:
        return _gliner_model
    _gliner_tried = True
    try:
        from gliner import GLiNER
        _gliner_model = GLiNER.from_pretrained("urchade/gliner_multi-v2.1")
    except Exception:
        _gliner_model = None
    return _gliner_model


def gliner_available() -> bool:
    return _load_gliner() is not None


# Fallback: try loading spacy if GLiNER is not available
_nlp = None
try:
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        import spacy
        _nlp = spacy.load("en_core_web_sm", disable=["parser", "lemmatizer"])
except Exception:
    _nlp = None

_SPACY_LABEL_MAP = {
    "PERSON": "PERSON",
    "ORG": "ORG",
    "GPE": "LOCATION",
    "LOC": "LOCATION",
    "FAC": "LOCATION",
}


# ---------------------------------------------------------------------------
# GLiNER label configuration
# ---------------------------------------------------------------------------
_DEFAULT_GLINER_LABELS = [
    "person", "organization", "location",
    "drug name", "weapon", "vehicle", "alias",
]

_GLINER_LABEL_MAP = {
    "person": "PERSON",
    "organization": "ORG",
    "location": "LOCATION",
    "drug name": "DRUG",
    "weapon": "WEAPON",
    "vehicle": "VEHICLE",
    "alias": "ALIAS",
}


# ---------------------------------------------------------------------------
# Regex patterns (deterministic, always active, take priority)
# ---------------------------------------------------------------------------
_PHONE = re.compile(
    r"(?<!\d)"
    r"(?:\+?\d{1,3}[\s\-.]?)?"
    r"(?:\(?\d{2,4}\)?[\s\-.]?)"
    r"\d{3,4}[\s\-.]?"
    r"\d{3,4}"
    r"(?!\d)",
)

_EMAIL = re.compile(
    r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}",
)

_URL = re.compile(
    r"https?://[^\s<>\"']+|www\.[^\s<>\"']+",
)

_MONEY = re.compile(
    r"(?:[$\u20ac\u00a3])\s?\d[\d,]*\.?\d*"
    r"|"
    r"\d[\d,]*\.?\d*\s?(?:USD|EUR|GBP|CAD|AUD|BTC|ETH)",
    re.IGNORECASE,
)

_DATE = re.compile(
    r"\b\d{1,2}[/\-\.]\d{1,2}[/\-\.]\d{2,4}\b"
    r"|"
    r"\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*"
    r"[\s\-]\d{1,2}(?:[\s,\-]+\d{2,4})?\b",
    re.IGNORECASE,
)

# TODO: add monero, litecoin etc
_CRYPTO = re.compile(
    r"\b(?:"
    r"(?:bc1|[13])[a-zA-HJ-NP-Z0-9]{25,39}"  # btc
    r"|"
    r"0x[0-9a-fA-F]{40}"  # eth
    r")\b",
)

_COORDS = re.compile(
    r"-?\d{1,3}\.\d{4,},\s?-?\d{1,3}\.\d{4,}",
)


_PATTERNS: list[tuple[re.Pattern, str]] = [
    (_URL, "URL"),
    (_EMAIL, "EMAIL"),
    (_CRYPTO, "CRYPTO_WALLET"),
    (_MONEY, "MONEY"),
    (_PHONE, "PHONE"),
    (_COORDS, "COORDINATES"),
    (_DATE, "DATE"),
]


def _overlaps(span: tuple[int, int], seen: set[tuple[int, int]]) -> bool:
    for s, e in seen:
        if span[0] < e and span[1] > s:
            return True
    return False


def extract_entities(text: str) -> list[Entity]:
    entities: list[Entity] = []
    seen_spans: set[tuple[int, int]] = set()

    # regex first — these are deterministic and take priority
    for pattern, label in _PATTERNS:
        for m in pattern.finditer(text):
            span = (m.start(), m.end())
            if _overlaps(span, seen_spans):
                continue
            match_text = m.group().strip()
            if label == "PHONE" and len(re.sub(r"\D", "", match_text)) < 7:
                continue
            entities.append(Entity(
                text=match_text,
                label=label,
                start=m.start(),
                end=m.end(),
            ))
            seen_spans.add(span)

    # GLiNER pass for zero-shot NER (preferred over spaCy)
    model = _load_gliner()
    if model is not None and text.strip():
        try:
            gliner_ents = model.predict_entities(
                text, _DEFAULT_GLINER_LABELS, threshold=0.5,
            )
            for ent in gliner_ents:
                span = (ent["start"], ent["end"])
                if _overlaps(span, seen_spans):
                    continue
                cleaned = ent["text"].strip()
                if len(cleaned) < 2:
                    continue
                raw_label = ent["label"]
                mapped = _GLINER_LABEL_MAP.get(
                    raw_label, raw_label.upper().replace(" ", "_"),
                )
                entities.append(Entity(
                    text=cleaned,
                    label=mapped,
                    start=ent["start"],
                    end=ent["end"],
                ))
                seen_spans.add(span)
        except Exception:
            pass  # graceful degradation
    elif _nlp is not None and text.strip():
        # Fallback: spacy pass for names/orgs/locations
        doc = _nlp(text)
        for ent in doc.ents:
            mapped = _SPACY_LABEL_MAP.get(ent.label_)
            if not mapped:
                continue
            span = (ent.start_char, ent.end_char)
            if _overlaps(span, seen_spans):
                continue
            cleaned = ent.text.strip()
            if len(cleaned) < 2:
                continue
            entities.append(Entity(
                text=cleaned,
                label=mapped,
                start=ent.start_char,
                end=ent.end_char,
            ))
            seen_spans.add(span)

    entities.sort(key=lambda e: e.start)
    return entities


def spacy_available() -> bool:
    return _nlp is not None


def _extract_regex_only(text: str) -> list[Entity]:
    """Fast regex-only extraction (no spaCy/GLiNER)."""
    entities: list[Entity] = []
    seen_spans: set[tuple[int, int]] = set()
    for pattern, label in _PATTERNS:
        for m in pattern.finditer(text):
            span = (m.start(), m.end())
            if _overlaps(span, seen_spans):
                continue
            match_text = m.group().strip()
            if label == "PHONE" and len(re.sub(r"\D", "", match_text)) < 7:
                continue
            entities.append(Entity(text=match_text, label=label, start=m.start(), end=m.end()))
            seen_spans.add(span)
    return entities


def extract_from_messages(
    messages: list[dict],
    *,
    custom_labels: list[str] | None = None,
    _body_cache: dict | None = None,
) -> dict:
    label_counts: dict[str, int] = {}
    sender_entities: dict[str, dict[str, set[str]]] = {}
    unique: dict[str, dict] = {}
    total_found = 0
    cache = _body_cache if _body_cache is not None else {}

    # Phase 1: fast regex pass on all messages
    for msg in messages:
        body = msg.get("body", "")
        if not body:
            continue
        sender = msg.get("sender", "Unknown")

        if body in cache:
            ents = cache[body]
        else:
            ents = _extract_regex_only(body)
            if len(body) < 200:
                cache[body] = ents

        for e in ents:
            total_found += 1
            label_counts[e.label] = label_counts.get(e.label, 0) + 1
            sender_entities.setdefault(sender, {}).setdefault(e.label, set()).add(e.text)
            key = f"{e.label}:{e.text}"
            if key not in unique:
                unique[key] = {"text": e.text, "label": e.label, "count": 0, "senders": []}
            unique[key]["count"] += 1
            if sender not in unique[key]["senders"]:
                unique[key]["senders"].append(sender)

    # Phase 2: GLiNER batch pass (zero-shot NER, preferred)
    model = _load_gliner()
    if model is not None:
        all_labels = list(_DEFAULT_GLINER_LABELS)
        if custom_labels:
            for cl in custom_labels:
                cl_clean = cl.strip().lower()
                if cl_clean and cl_clean not in all_labels:
                    all_labels.append(cl_clean)

        # Deduplicate bodies to avoid processing the same text twice
        body_senders: dict[str, list[str]] = {}
        for msg in messages:
            body = msg.get("body", "")
            if body and len(body) > 2:
                body_senders.setdefault(body, []).append(msg.get("sender", "Unknown"))

        unique_bodies = list(body_senders.keys())

        # Build regex spans per body for overlap checking
        body_regex_spans: dict[str, set[tuple[int, int]]] = {}
        for body in unique_bodies:
            spans: set[tuple[int, int]] = set()
            for e in _extract_regex_only(body):
                spans.add((e.start, e.end))
            body_regex_spans[body] = spans

        for body in unique_bodies:
            try:
                gliner_ents = model.predict_entities(
                    body, all_labels, threshold=0.5,
                )
            except Exception:
                continue

            senders = body_senders[body]
            regex_spans = body_regex_spans[body]

            for ent in gliner_ents:
                span = (ent["start"], ent["end"])
                if _overlaps(span, regex_spans):
                    continue
                cleaned = ent["text"].strip()
                if len(cleaned) < 2:
                    continue
                raw_label = ent["label"]
                mapped = _GLINER_LABEL_MAP.get(
                    raw_label, raw_label.upper().replace(" ", "_"),
                )
                count_mult = len(senders)
                total_found += count_mult
                label_counts[mapped] = label_counts.get(mapped, 0) + count_mult
                key = f"{mapped}:{cleaned}"
                if key not in unique:
                    unique[key] = {"text": cleaned, "label": mapped, "count": 0, "senders": []}
                unique[key]["count"] += count_mult
                for s in set(senders):
                    sender_entities.setdefault(s, {}).setdefault(mapped, set()).add(cleaned)
                    if s not in unique[key]["senders"]:
                        unique[key]["senders"].append(s)

    elif _nlp is not None:
        # Fallback: spaCy batch pass
        body_senders: dict[str, list[str]] = {}
        for msg in messages:
            body = msg.get("body", "")
            if body and len(body) > 2:
                body_senders.setdefault(body, []).append(msg.get("sender", "Unknown"))

        unique_bodies = list(body_senders.keys())
        for doc, body in zip(_nlp.pipe(unique_bodies, batch_size=256), unique_bodies):
            senders = body_senders[body]
            for ent in doc.ents:
                mapped = _SPACY_LABEL_MAP.get(ent.label_)
                if not mapped:
                    continue
                cleaned = ent.text.strip()
                if len(cleaned) < 2:
                    continue
                count_mult = len(senders)
                total_found += count_mult
                label_counts[mapped] = label_counts.get(mapped, 0) + count_mult
                key = f"{mapped}:{cleaned}"
                if key not in unique:
                    unique[key] = {"text": cleaned, "label": mapped, "count": 0, "senders": []}
                unique[key]["count"] += count_mult
                for s in set(senders):
                    sender_entities.setdefault(s, {}).setdefault(mapped, set()).add(cleaned)
                    if s not in unique[key]["senders"]:
                        unique[key]["senders"].append(s)

    unique_list = sorted(unique.values(), key=lambda x: x["count"], reverse=True)

    # Build minimal entities list for anomaly detector (not the full per-message list)
    entities_summary = [
        {"label": e["label"], "senders": e["senders"]}
        for e in unique_list
    ]

    return {
        "entities": entities_summary,
        "unique_entities": unique_list,
        "label_counts": label_counts,
        "sender_entities": {
            s: {lbl: sorted(texts) for lbl, texts in labels.items()}
            for s, labels in sender_entities.items()
        },
        "total_found": total_found,
        "spacy_active": spacy_available(),
        "gliner_active": gliner_available(),
    }
