"""Split extracted pages into retrieval chunks that keep their section heading.

Chunks never cross a page, so every chunk cites exactly one page.
"""
from __future__ import annotations

import re

MAX_CHARS = 700  # Thai has no spaces; ~700 chars is about 250-400 tokens
OVERLAP_LINES = 2

HEADING_RE = re.compile(
    r"^(หัวข้อวิชาที่\s*\d+.*"  # หัวข้อวิชาที่ 1 : ...
    r"|[1-9]\.\s+[฀-๿].{0,60}"  # 2. กฎหมาย... (rule lists go past 9, headings don't)
    r"|\d+\.\d+(\.\d+)*\.?\s+[฀-๿].{0,60}"  # 3.2 กฎความปลอดภัย...
    r"|ตัวอย่างที่\s*\d+.*)$"
)
NUMBERED_ITEM_RE = re.compile(r"^\d+\)")  # "1) ..." list items are not headings


def is_heading(line: str) -> bool:
    return bool(HEADING_RE.match(line)) and not NUMBERED_ITEM_RE.match(line) and len(line) < 90


def chunk_pages(pages: list[dict]) -> list[dict]:
    chunks: list[dict] = []
    section = ""
    for page in pages:
        lines = [ln for ln in page["text"].split("\n") if ln.strip()]
        buf: list[str] = []
        buf_section = section

        def flush() -> None:
            text = "\n".join(buf).strip()
            if len(text) >= 30:
                chunks.append(
                    {
                        "id": f"{page['source']}#p{page['page']}-{len(chunks)}",
                        "source": page["source"],
                        "page": page["page"],
                        "section": buf_section,
                        "text": text,
                    }
                )

        for line in lines:
            if is_heading(line):
                # Start a new chunk at a heading if the current one has content.
                if sum(map(len, buf)) > 200:
                    flush()
                    buf = []
                section = line.strip()
                if not buf:
                    buf_section = section
            buf.append(line)
            if sum(map(len, buf)) >= MAX_CHARS:
                flush()
                buf = buf[-OVERLAP_LINES:]
                buf_section = section
        flush()
    return chunks


def embed_text(chunk: dict) -> str:
    """Text used for embeddings and BM25: heading + body."""
    if chunk["section"] and not chunk["text"].startswith(chunk["section"]):
        return f"{chunk['section']}\n{chunk['text']}"
    return chunk["text"]
