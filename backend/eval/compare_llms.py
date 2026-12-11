"""Compare LLM providers on the same questions and the same retrieved context.

Every provider gets identical chunks, so differences come from the model alone.
Writes eval/results/compare-<time>.md (read the answers side by side) and .jsonl (raw).

Usage:
    python -m eval.compare_llms                         # every provider with a key set
    python -m eval.compare_llms -p gemini,ollama -n 5   # chosen providers, first 5 questions
    python -m eval.compare_llms --delay 6               # wait between calls (free-tier rate limits)

Automatic checks per answer (they flag problems; read the answers to judge quality):
    cites      answer has at least one [หน้า N]
    expected   it cites one of the pages the question is about
    valid      every cited page was actually in the retrieved context (no invented pages)
    refusal    on-topic: did NOT say "ไม่พบข้อมูล"; off-topic: DID say it
    thai       share of letters that are Thai (catches answers drifting into English)
"""
from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path

from app.config import PROVIDERS, env
from app.llm import NOT_FOUND, LLMError, Provider, answer, get_provider
from app.retriever import get_retriever

HERE = Path(__file__).resolve().parent

# Questions the manual can't answer: a good model refuses instead of inventing.
OFF_TOPIC = [
    {"q": "พรุ่งนี้ฝนจะตกที่กรุงเทพไหม", "pages": [], "off_topic": True},
    {"q": "สูตรทำต้มยำกุ้งให้อร่อย", "pages": [], "off_topic": True},
]

PAGE_RE = re.compile(r"หน้า\s*(\d+)")
THAI_RE = re.compile(r"[ก-ฮะ-ฺเ-๎]")
LETTER_RE = re.compile(r"[A-Za-zก-ฮะ-ฺเ-๎]")


def available_providers() -> list[str]:
    names = []
    for name, preset in PROVIDERS.items():
        if name == "ollama":
            if _ollama_up():
                names.append(name)
        elif env(preset.key_env):
            names.append(name)
    return names


def _ollama_up() -> bool:
    import urllib.request

    base = env("OLLAMA_BASE_URL", PROVIDERS["ollama"].base_url).removesuffix("/v1")
    try:
        urllib.request.urlopen(f"{base}/api/tags", timeout=2)
        return True
    except OSError:
        return False


def score(text: str, row: dict, retrieved_pages: set[int]) -> dict:
    cited = sorted({int(p) for p in PAGE_RE.findall(text)})
    refused = NOT_FOUND in text
    letters = LETTER_RE.findall(text)
    thai = len(THAI_RE.findall(text)) / len(letters) if letters else 0.0
    if row.get("off_topic"):
        return {"cited": cited, "refusal_ok": refused, "thai": thai}
    return {
        "cited": cited,
        "cites": bool(cited),
        "expected": bool(set(cited) & set(row["pages"])),
        "valid": set(cited) <= retrieved_pages,
        "refusal_ok": not refused,
        "thai": thai,
    }


async def run(providers: list[Provider], rows: list[dict], delay: float) -> list[dict]:
    retriever = get_retriever()
    results = []
    for i, row in enumerate(rows, 1):
        chunks = retriever.search(row["q"])
        pages = {c["page"] for c in chunks}
        print(f"\n[{i}/{len(rows)}] {row['q']}  (retrieved pages {sorted(pages)})")
        for p in providers:
            rec = {"q": row["q"], "provider": p.label, "expected_pages": row["pages"],
                   "off_topic": row.get("off_topic", False), "retrieved": sorted(pages)}
            try:
                text, secs = await answer(row["q"], chunks, p)
                rec |= {"answer": text, "seconds": round(secs, 1), **score(text, row, pages)}
                print(f"  {p.label:45s} {secs:5.1f}s  cited {rec['cited']}")
            except LLMError as err:
                rec |= {"error": str(err)}
                print(f"  {p.label:45s} ERROR {err}")
            results.append(rec)
            if delay:
                await asyncio.sleep(delay)
    return results


def summarize(results: list[dict], labels: list[str]) -> list[str]:
    def pct(vals: list[bool]) -> str:
        return f"{sum(vals)}/{len(vals)}" if vals else "-"

    lines = [
        "| Provider | Errors | Cites a page | Cites expected page | No invented pages | Answers on-topic | Refuses off-topic | Thai % | Avg s |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for label in labels:
        rs = [r for r in results if r["provider"] == label]
        ok = [r for r in rs if "error" not in r]
        on = [r for r in ok if not r["off_topic"]]
        off = [r for r in ok if r["off_topic"]]
        thai = sum(r["thai"] for r in ok) / len(ok) if ok else 0
        secs = sum(r["seconds"] for r in ok) / len(ok) if ok else 0
        lines.append(
            f"| {label} | {len(rs) - len(ok)} | {pct([r['cites'] for r in on])} "
            f"| {pct([r['expected'] for r in on])} | {pct([r['valid'] for r in on])} "
            f"| {pct([r['refusal_ok'] for r in on])} | {pct([r['refusal_ok'] for r in off])} "
            f"| {thai:.0%} | {secs:.1f} |"
        )
    return lines


def write_report(results: list[dict], labels: list[str]) -> Path:
    out_dir = HERE / "results"
    out_dir.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M")
    with (out_dir / f"compare-{stamp}.jsonl").open("w", encoding="utf-8") as f:
        for r in results:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    md = [f"# LLM comparison {stamp}", "", *summarize(results, labels), ""]
    for q in dict.fromkeys(r["q"] for r in results):
        rs = [r for r in results if r["q"] == q]
        tag = " (off-topic: should refuse)" if rs[0]["off_topic"] else f" (expected pages {rs[0]['expected_pages']})"
        md += [f"## {q}{tag}", f"Retrieved pages: {rs[0]['retrieved']}", ""]
        for r in rs:
            md.append(f"### {r['provider']}" + (f" · {r['seconds']}s" if "seconds" in r else ""))
            md += ["", r.get("answer") or f"**ERROR:** {r.get('error')}", ""]
    path = out_dir / f"compare-{stamp}.md"
    path.write_text("\n".join(md), encoding="utf-8")
    return path


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("-p", "--providers", help=f"comma list from: {', '.join(PROVIDERS)}")
    ap.add_argument("-n", "--limit", type=int, help="only the first N manual questions")
    ap.add_argument("--delay", type=float, default=4.0, help="seconds between calls (default 4)")
    ap.add_argument("--no-off-topic", action="store_true", help="skip the off-topic questions")
    args = ap.parse_args()

    names = args.providers.split(",") if args.providers else available_providers()
    providers = []
    for name in names:
        try:
            providers.append(get_provider(name.strip()))
        except LLMError as err:
            print(f"skip {name}: {err}")
    if not providers:
        sys.exit("No usable providers. Set an API key in backend/.env or start Ollama.")

    rows = [json.loads(line) for line in (HERE / "questions.jsonl").open(encoding="utf-8")]
    rows = rows[: args.limit] if args.limit else rows
    if not args.no_off_topic:
        rows += OFF_TOPIC

    print("Providers:", ", ".join(p.label for p in providers))
    start = time.perf_counter()
    results = asyncio.run(run(providers, rows, args.delay))
    labels = [p.label for p in providers]
    print("\n" + "\n".join(summarize(results, labels)))
    print(f"\nReport: {write_report(results, labels)}  ({time.perf_counter() - start:.0f}s)")


if __name__ == "__main__":
    main()
