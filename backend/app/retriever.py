"""Hybrid retriever: BM25 over Thai word tokens + dense bge-m3, fused with RRF.

CLI:  python -m app.retriever "ต้องสวมอุปกรณ์อะไรเมื่อทำงานกับเสียงดัง"
"""
from __future__ import annotations

import json
import re
import sys
from functools import lru_cache

import numpy as np
from pythainlp.tokenize import word_tokenize
from rank_bm25 import BM25Okapi

from app.config import EMBED_MODEL, INDEX_DIR, TOP_K
from ingest.chunk import embed_text

RRF_K = 60
CANDIDATES = 20
_SPACE_OR_PUNCT = re.compile(r"^[\s\W]+$")


def tokenize(text: str) -> list[str]:
    return [
        t.lower()
        for t in word_tokenize(text, engine="newmm", keep_whitespace=False)
        if not _SPACE_OR_PUNCT.match(t)
    ]


class Retriever:
    def __init__(self) -> None:
        from sentence_transformers import SentenceTransformer

        with (INDEX_DIR / "chunks.jsonl").open(encoding="utf-8") as f:
            self.chunks = [json.loads(line) for line in f]
        self.vectors = np.load(INDEX_DIR / "vectors.npy")
        self.bm25 = BM25Okapi([tokenize(embed_text(c)) for c in self.chunks])
        # Always CPU: on ZeroGPU Spaces torch reports CUDA as available, but touching
        # it outside a @spaces.GPU function raises "Low-level CUDA init reached".
        self.model = SentenceTransformer(EMBED_MODEL, device="cpu")

    def search(self, query: str, k: int = TOP_K) -> list[dict]:
        q = self.model.encode([query], normalize_embeddings=True)[0]
        dense = self.vectors @ q
        sparse = self.bm25.get_scores(tokenize(query))

        scores: dict[int, float] = {}
        for ranking in (np.argsort(-dense)[:CANDIDATES], np.argsort(-sparse)[:CANDIDATES]):
            for rank, idx in enumerate(ranking):
                scores[int(idx)] = scores.get(int(idx), 0.0) + 1.0 / (RRF_K + rank + 1)

        best = sorted(scores, key=scores.get, reverse=True)[:k]
        return [{**self.chunks[i], "score": round(scores[i], 4)} for i in best]


@lru_cache(maxsize=1)
def get_retriever() -> Retriever:
    return Retriever()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    query = " ".join(sys.argv[1:]) or "อุบัติเหตุจากการทำงานเกิดจากสาเหตุอะไร"
    for hit in get_retriever().search(query):
        print(f"--- p.{hit['page']} | {hit['section']} | {hit['score']}")
        print(hit["text"][:300])
