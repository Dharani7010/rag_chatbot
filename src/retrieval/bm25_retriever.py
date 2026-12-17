"""Sparse keyword retrieval using BM25 — complements dense vector search
for queries with rare terms, IDs, acronyms, or exact phrases that
embeddings can under-weight."""
from __future__ import annotations

import re
from typing import Dict, List

from src.vectorstore.base import ScoredChunk

_TOKEN_RE = re.compile(r"\b\w+\b")


def _tokenize(text: str) -> List[str]:
    return [t.lower() for t in _TOKEN_RE.findall(text)]


class BM25Retriever:
    """Wraps rank_bm25; index is built in-memory from the current vector store contents.

    For small/demo scale (<10k docs) rebuilding on ingest is cheap and keeps
    the sparse index perfectly in sync with the vector store without a
    separate persistence layer.
    """

    def __init__(self):
        self._bm25 = None
        self._corpus_ids: List[str] = []
        self._corpus_texts: List[str] = []
        self._corpus_meta: List[Dict] = []

    def build(self, chunks: List[ScoredChunk]) -> None:
        try:
            from rank_bm25 import BM25Okapi
        except ImportError as e:
            raise ImportError("rank_bm25 is required. Install with `pip install rank_bm25`.") from e

        self._corpus_ids = [c.id for c in chunks]
        self._corpus_texts = [c.text for c in chunks]
        self._corpus_meta = [c.metadata for c in chunks]
        tokenized = [_tokenize(t) for t in self._corpus_texts]
        self._bm25 = BM25Okapi(tokenized) if tokenized else None

    def is_ready(self) -> bool:
        return self._bm25 is not None

    def query(self, query_text: str, top_k: int) -> List[ScoredChunk]:
        if not self.is_ready():
            return []
        scores = self._bm25.get_scores(_tokenize(query_text))
        max_score = max(scores) if len(scores) and max(scores) > 0 else 1.0
        ranked = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:top_k]
        results = []
        for i in ranked:
            if scores[i] <= 0:
                continue
            normalized = float(scores[i]) / float(max_score)
            results.append(
                ScoredChunk(id=self._corpus_ids[i], text=self._corpus_texts[i], metadata=self._corpus_meta[i], score=normalized)
            )
        return results
