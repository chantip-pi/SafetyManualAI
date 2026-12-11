"""Build the retrieval index from ingest/pages.jsonl.

Outputs (committed, loaded by the API):
  index/chunks.jsonl   chunk text + metadata
  index/vectors.npy    L2-normalised float32 embeddings (bge-m3, 1024-d)

Usage:  python -m ingest.extract && python -m ingest.build_index
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from app.config import EMBED_MODEL, INDEX_DIR
from ingest.chunk import chunk_pages, embed_text

PAGES = Path(__file__).resolve().parent / "pages.jsonl"


def main() -> None:
    from sentence_transformers import SentenceTransformer

    pages = [json.loads(line) for line in PAGES.open(encoding="utf-8")]
    chunks = chunk_pages(pages)
    print(f"{len(pages)} pages -> {len(chunks)} chunks")

    model = SentenceTransformer(EMBED_MODEL)
    vecs = model.encode(
        [embed_text(c) for c in chunks],
        batch_size=16,
        normalize_embeddings=True,
        show_progress_bar=True,
    ).astype(np.float32)

    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    with (INDEX_DIR / "chunks.jsonl").open("w", encoding="utf-8") as f:
        for c in chunks:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")
    np.save(INDEX_DIR / "vectors.npy", vecs)
    print(f"saved index to {INDEX_DIR} (vectors {vecs.shape})")


if __name__ == "__main__":
    main()
