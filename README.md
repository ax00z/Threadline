# Threadline

Turns a long WhatsApp, Telegram or CSV chat export into something you can investigate: a searchable message log, a timeline, and a map of who talks to whom. It reads Arabic and English.

![Threadline showing five people in a made-up scam chat and how they are connected](threadline.png)

**Start with the [practice case](case-study/):** a fictional Arabic group chat about a fake parcel-fee page, with a written procedure for examining it and a finished [report](case-study/REPORT.md).

This is a personal project. It has not been used on real evidence.

---

## What it does

- Parses WhatsApp `.txt` exports, Telegram `.json` exports, and generic CSV from forensic tools
- Builds a searchable message table with per-sender color coding and cross-component filtering
- Network graph with degree, betweenness, closeness centrality, PageRank, and Louvain community detection
- Air-gapped NER: phones, emails, URLs, money, crypto wallets, coordinates, dates, persons, orgs, locations (regex + optional spaCy)
- Anomaly detection: burst activity, off-hours messaging, late-appearing contacts, keyword co-occurrence flagging
- Relationship timeline with per-pair sparklines, duration tracking, and sortable views
- Reads Arabic exports: Arabic and Persian digits, ص / م times, right-to-left marks
- Works out day/month or month/day from the whole file, and warns when the file can't settle it
- Lists system notices and media without text that it left out, with line numbers
- Records the SHA-256 and size of the original file before parsing
- Hash chain over the imported messages, so later changes to an export can be detected
- Export: JSONL messages and a JSON summary report
- Standalone Rust verifier binary for independent chain verification
- DuckDB SQL console for ad-hoc queries against the loaded dataset
- Streams files at O(1) memory — a 50k-line export uses ~400KB regardless of file size

---

## Stack

| Layer | Tech |
|---|---|
| Parser / Pipeline | Python 3.11+, FastAPI |
| Graph Engine | NetworkX (centrality, Louvain communities) |
| NLP | regex + spaCy (optional, air-gapped) |
| DB | DuckDB (in-memory analytical queries) |
| UI | SvelteKit 2, Svelte 5 |
| Graph Viz | Sigma.js + Graphology (WebGL) |
| Charts | Chart.js 4 |
| Chain Verification | Python hashlib + Rust standalone binary |

---

## Supported formats

| Format | Extension | Source |
|---|---|---|
| WhatsApp export | `.txt` | Settings → Chats → Export |
| Telegram export | `.json` | Telegram Desktop → Export |
| Generic CSV | `.csv` | Cellebrite, UFED, custom forensic tools |

CSV column names are auto-detected. It looks for variants of `timestamp`, `sender`, `body` — case-insensitive, handles common forensic tool column naming.

---

## Setup

**Requirements:** Python 3.11+, Node 18+

```bash
# backend
pip install -e ".[dev]"

# frontend
cd web && npm install
```

**Run dev servers:**

```bash
# terminal 1 — API on :8000
python -m threadline.api

# terminal 2 — UI on :5173
cd web && npm run dev
```

Open `http://localhost:5173` and drop a file.

---

## CLI

```bash
# parse to JSONL
python -m threadline parse evidence/chat.txt -o out.jsonl --stats

# Telegram export
python -m threadline parse export.json --stats

# CSV
python -m threadline parse sms_dump.csv --stats

# hash the source, chain the messages, and record what was excluded
python -m threadline parse chat.txt --date-order dmy --chain --report intake.json -o messages.jsonl
```

---

## Rust chain verifier

Independently verify the hash chain without trusting the Python pipeline:

```bash
cd rust && cargo build --release
./target/release/threadline-verify exported.jsonl
```

Reads JSONL from stdin or file arg. Recomputes every SHA-256 hash from scratch. Exits 0 if chain is intact, 2 if broken.

---

## What the hashes prove, and what they don't

- The **source SHA-256** identifies the exact file that was loaded. Compare it with the hash recorded when the file was collected.
- The **message chain** shows whether messages changed *after* import. It is built by this tool and is not signed, so someone who can edit an export can also rebuild the chain. Keep the source hash and the last chain hash somewhere separate.
- A full export verifies with the Rust tool. A filtered export skips messages, so its chain will not verify.
- Neither replaces a custody record of who handled the file, when, and why. A chat export is also weaker evidence than a full device extraction, because it can be edited before it reaches this tool.
- Some things are dropped without a warning: extra cells in a CSV row, and the fact that a Telegram message with a caption also had a photo. A full Telegram account export is not supported, only single chats. Always compare the import with the original.

---

## Case study

[`case-study/`](case-study/) has a fictional Arabic WhatsApp chat, a written procedure for examining it, and templates for the case log and report.

---

## Tests

```bash
pytest tests/ -v
```

Generate synthetic test data:

```bash
# WhatsApp format
python scripts/gen_test_data.py -n 10000 -p 8 --format whatsapp -o data/test.txt

# Telegram format
python scripts/gen_test_data.py -n 5000 -p 4 --format telegram -o data/test.json
```

## Roadmap

- [x] Phase 1 — streaming parser, CLI, tests
- [x] Phase 2 — FastAPI backend, SvelteKit dashboard, NetworkX graph, DuckDB store
- [x] Phase 3 — air-gapped NER (10 entity types, regex + optional spaCy)    
- [x] Phase 4 — tactical UI with cross-component selection, graph view, timeline brush
- [x] Phase 5 — SHA-256 message hash chain (Python + Rust verifier)
- [x] Phase 6 — anomaly detection, evidence export, relationship timeline
- [x] Phase 7 — profiling and optimizing processing pipeline
- [x] Phase 8 — end-to-end debugging, analytical modules (sentiment, intel, heatmap, response time)
- [x] Phase 9 — light/dark theme, graph UX polish, filtering performance, portable one-click installer bundle
- [] *Phase 10 — integrating ai-addon (BETA)
