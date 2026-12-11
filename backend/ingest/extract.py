"""Extract clean Thai text per page from every PDF in docs/.

Output: ingest/pages.jsonl  -> {"source", "page", "text"} per line.
Usage:  python -m ingest.extract
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[2]
DOCS_DIR = ROOT / "docs"
OUT = Path(__file__).resolve().parent / "pages.jsonl"

# Some decorative fonts (cover pages) map Thai marks to private-use or Latin glyphs.
CHAR_MAP = {
    "": "่",  # ่ mai ek (shifted)
    "": "้",  # ้ mai tho
    "": "๊",  # ๊ mai tri
    "": "๋",  # ๋ mai chattawa
    "": "์",  # ์ thanthakhat
    "": "้",  # ้ (another shifted form)
    "þ": "ิ",  # ิ
    "ý": "ิ",  # ิ
    "ÿ": "ี",  # ี
    "Č": "ื",  # ื
    # Ligature glyphs "tone mark + nikhahit"; followed by า they form ่ำ / ้ำ (ต่ำ, น้ำ).
    "": "่ํ",
    "": "้ํ",
}
_CHAR_RE = re.compile("|".join(map(re.escape, CHAR_MAP)))

# Running header printed on every content page.
HEADER = "ความปลอดภัย อาชีวอนามัยและสภาพแวดล้อมในการทำงานสำหรับลูกจ้างทั่วไปและลูกจ้างเข้าทำงานใหม่"


def clean(text: str) -> str:
    text = _CHAR_RE.sub(lambda m: CHAR_MAP[m.group()], text)
    text = text.replace("ํา", "ำ")  # ํ + า  -> ำ
    # Some glyphs lost the nikhahit and became "consonant + space + า" (การท างาน -> การทำงาน).
    # No Thai word starts with า, so this is safe.
    text = re.sub(r"(?<=[ก-ฮ่-๋]) า", "ำ", text)
    text = text.replace(HEADER, "")
    lines = [ln.strip() for ln in text.splitlines()]
    # Drop a leading printed page number line ("12").
    while lines and (not lines[0] or lines[0].isdigit()):
        lines.pop(0)
    text = "\n".join(lines)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def extract_pdf(path: Path) -> list[dict]:
    doc = pymupdf.open(path)
    pages = []
    for i, page in enumerate(doc):
        text = clean(page.get_text())
        if len(text) < 20:
            continue
        pages.append({"source": path.name, "page": i + 1, "text": text})
    return pages


def main() -> None:
    rows: list[dict] = []
    for pdf in sorted(DOCS_DIR.glob("*.pdf")):
        rows.extend(extract_pdf(pdf))
        print(f"{pdf.name}: {sum(r['source'] == pdf.name for r in rows)} pages")
    with OUT.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"wrote {len(rows)} pages -> {OUT}")


if __name__ == "__main__":
    main()
