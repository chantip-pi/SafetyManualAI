"""Retrieval eval: hit@k = share of questions whose top-k chunks include an expected page.

Usage:  python -m eval.run_eval [k]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from app.retriever import get_retriever


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    k = int(sys.argv[1]) if len(sys.argv) > 1 else 5
    path = Path(__file__).with_name("questions.jsonl")
    rows = [json.loads(line) for line in path.open(encoding="utf-8")]
    r = get_retriever()
    hits = 0
    for row in rows:
        pages = [h["page"] for h in r.search(row["q"], k=k)]
        ok = bool(set(pages) & set(row["pages"]))
        hits += ok
        print(f"{'✓' if ok else '✗'} {row['q']}  expected {row['pages']} got {pages}")
    print(f"\nhit@{k}: {hits}/{len(rows)} = {hits / len(rows):.0%}")


if __name__ == "__main__":
    main()
