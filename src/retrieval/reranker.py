"""Cross-encoder re-ranking of retrieved candidates.

A small cross-encoder scores (query, chunk) pairs jointly, which is far
more accurate than the bi-encoder similarity used for the initial dense
search — at the cost of being too slow to run over the whole corpus, so
it's only applied to the fused top candidate_pool_size candidates.
"""
from __future__ import annotations

from typing import List

from src.vectorstore.base import ScoredChunk


class CrossEncoderReranker:
    def __init__(self, model_name: str = "cross-encoder/ms-marco-MiniLM-L-6-v2", device: str = "cpu"):
        try:
            from sentence_transformers import CrossEncoder
        except ImportError as e:
            raise ImportError("sentence-transformers is required for reranking.") from e
        self._model = CrossEncoder(model_name, device=device)

    def rerank(self, query: str, candidates: List[ScoredChunk], top_n: int) -> List[ScoredChunk]:
        if not candidates:
            return []
        pairs = [(query, c.text) for c in candidates]
        raw_scores = self._model.predict(pairs)
        # Min-max normalize into [0, 1] for consistent downstream display.
        lo, hi = float(min(raw_scores)), float(max(raw_scores))
        span = (hi - lo) or 1.0
        rescored = []
        for c, s in zip(candidates, raw_scores):
            normalized = (float(s) - lo) / span
            rescored.append(ScoredChunk(id=c.id, text=c.text, metadata=c.metadata, score=normalized))
        rescored.sort(key=lambda c: c.score, reverse=True)
        return rescored[:top_n]
