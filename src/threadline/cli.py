from __future__ import annotations
import argparse
import json
import subprocess
import sys
import webbrowser
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from .crypto import build_chain, hash_file
from .parser import DATE_ORDERS, ParseReport, parse_file, detect_format

_ROOT = Path(__file__).resolve().parent.parent.parent
_WEB_DIR = _ROOT / "web"


def _build_frontend() -> bool:
    build_dir = _WEB_DIR / "build"
    if build_dir.is_dir():
        return True
    if not (_WEB_DIR / "package.json").exists():
        print("error: web/ directory not found", file=sys.stderr)
        return False
    print("building frontend...", file=sys.stderr)
    npm = "npm.cmd" if sys.platform == "win32" else "npm"
    r = subprocess.run([npm, "run", "build"], cwd=str(_WEB_DIR))
    return r.returncode == 0


def main() -> None:
    ap = argparse.ArgumentParser(prog="threadline")
    sub = ap.add_subparsers(dest="cmd")

    p = sub.add_parser("parse", help="parse a chat export file")
    p.add_argument("input", help="path to chat export (.txt, .json, .csv)")
    p.add_argument("-o", "--output", help="write JSONL to this path (default: stdout)")
    p.add_argument("--stats", action="store_true", help="print summary stats to stderr")

    p.add_argument("--date-order", choices=DATE_ORDERS, default="auto",
                   help="how to read dates like 01/12/2026 (default: work it out from the file)")
    p.add_argument("--chain", action="store_true", help="add the hash chain to each message")
    p.add_argument("--report", help="write source hash, warnings and excluded items to this JSON file")

    s = sub.add_parser("serve", help="launch the full app (backend + UI)")
    s.add_argument("-p", "--port", type=int, default=8000, help="port (default 8000)")
    s.add_argument("--no-browser", action="store_true", help="don't auto-open browser")

    args = ap.parse_args()
    if args.cmd is None:
        ap.print_help()
        sys.exit(1)

    if args.cmd == "serve":
        _run_serve(args)
        return

    path = args.input
    if not Path(path).exists():
        print(f"error: file not found: {path}", file=sys.stderr)
        sys.exit(1)

    fmt = detect_format(path)
    source = {
        "filename": Path(path).name,
        **hash_file(path),
        "hashed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    report = ParseReport()
    messages = parse_file(path, args.date_order, report)
    if args.chain:
        messages = build_chain([m.to_dict() for m in messages])
    out = open(args.output, "w", encoding="utf-8") if args.output else sys.stdout

    count = 0
    sender_counts: Counter[str] = Counter()
    try:
        for msg in messages:
            row = msg if isinstance(msg, dict) else msg.to_dict()
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
            sender_counts[row["sender"]] += 1
            count += 1
    finally:
        if args.output:
            out.close()

    if args.report:
        with open(args.report, "w", encoding="utf-8") as fh:
            json.dump({"source": source, "parse_report": report.to_dict()}, fh, ensure_ascii=False, indent=2)

    for w in report.warnings():
        print(f"warning: {w}", file=sys.stderr)

    if args.stats:
        print(f"sha256:   {source['sha256']}", file=sys.stderr)
        print(f"format:   {fmt}", file=sys.stderr)
        if report.date_order:
            print(f"dates:    {report.date_order} ({report.date_order_basis})", file=sys.stderr)
        print(f"messages: {count:,}", file=sys.stderr)
        print(f"senders:  {len(sender_counts)}", file=sys.stderr)
        for name, n in sender_counts.most_common(10):
            print(f"  {name}: {n:,}", file=sys.stderr)

    if count == 0:
        print("error: no messages found in this file", file=sys.stderr)
        sys.exit(2)


def _run_serve(args) -> None:
    if not _build_frontend():
        print("error: frontend build failed", file=sys.stderr)
        sys.exit(1)

    import uvicorn

    url = f"http://127.0.0.1:{args.port}"
    print(f"threadline running at {url}", file=sys.stderr)

    if not args.no_browser:
        import threading
        threading.Timer(1.0, webbrowser.open, args=[url]).start()

    uvicorn.run("threadline.api:app", host="127.0.0.1", port=args.port)
