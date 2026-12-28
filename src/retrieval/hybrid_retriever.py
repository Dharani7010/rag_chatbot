"""Hybrid retrieval: fuses dense (vector) and sparse (BM25) search results,
optionally re-ranks the fused candidates with a cross-encoder, and supports
query expansion up front.
"""
from __future__ import annotations

from typing import Dict, List, Optional

from src.embeddings.embedder import Embedder
from src.retrieval.bm25_retriever import BM25Retriever
from src.retrieval.query_expansion import QueryExpander
from src.retrieval.reranker import CrossEncoderReranker
from src.vectorstore.base import ScoredChunk, VectorStore


class HybridRetriever:
    def __init__(
        self,
        vectorstore: VectorStore,
        embedder: Embedder,
        bm25: Optional[BM25Retriever] = None,
        reranker: Optional[CrossEncoderReranker] = None,
        query_expander: Optional[QueryExpander] = None,
        dense_weight: float = 0.6,
        sparse_weight: float = 0.4,
        candidate_pool_size: int = 25,
        rrf_k: int = 60,
    ):
        self.vectorstore = vectorstore
        self.embedder = embedder
        self.bm25 = bm25
        self.reranker = reranker
        self.query_expander = query_expander
        self.dense_weight = dense_weight
        self.sparse_weight = sparse_weight
        self.candidate_pool_size = candidate_pool_size
        self.rrf_k = rrf_k
        self.last_run: Dict[str, object] = {
            "hybrid": False,
            "reranked": False,
            "query_expansion": False,
            "dense_candidates": 0,
            "sparse_candidates": 0,
            "fused_candidates": 0,
        }

    def retrieve(
        self,
        query: str,
        top_k: int = 5,
        where: Optional[Dict] = None,
        use_hybrid: bool = True,
        use_reranker: bool = True,
        use_query_expansion: bool = True,
    ) -> List[ScoredChunk]:
        queries = [query]
        if use_query_expansion and self.query_expander is not None:
            queries = self.query_expander.expand(query)

        fused: Dict[str, ScoredChunk] = {}
        fused_scores: Dict[str, float] = {}
        dense_count = 0
        sparse_count = 0

        for q in queries:
            dense_results = self._dense_search(q, where)
            dense_count += len(dense_results)
            self._accumulate(fused, fused_scores, dense_results, self.dense_weight, self.rrf_k)

            if use_hybrid:
                sparse_results = self._sparse_search(q)
                sparse_count += len(sparse_results)
                self._accumulate(fused, fused_scores, sparse_results, self.sparse_weight, self.rrf_k)

        candidates = sorted(
            (ScoredChunk(id=cid, text=c.text, metadata=c.metadata, score=fused_scores[cid]) for cid, c in fused.items()),
            key=lambda c: c.score,
            reverse=True,
        )[: self.candidate_pool_size]

        rerank = bool(use_reranker and self.reranker is not None and candidates)
        if not rerank and candidates:
            max_score = candidates[0].score
            if max_score > 0:
                candidates = [
                    ScoredChunk(id=c.id, text=c.text, metadata=c.metadata, score=c.score / max_score)
                    for c in candidates
                ]

        self.last_run = {
            "hybrid": bool(use_hybrid and self.bm25 is not None and self.bm25.is_ready()),
            "reranked": rerank,
            "query_expansion": bool(use_query_expansion and len(queries) > 1),
            "dense_candidates": dense_count,
            "sparse_candidates": sparse_count,
            "fused_candidates": len(candidates),
        }

        if rerank:
            return self.reranker.rerank(query, candidates, top_n=top_k)

        return candidates[:top_k]

    def _dense_search(self, query: str, where: Optional[Dict]) -> List[ScoredChunk]:
        query_embedding = self.embedder.embed_query(query)
        return self.vectorstore.query(query_embedding, top_k=self.candidate_pool_size, where=where)

    def _sparse_search(self, query: str) -> List[ScoredChunk]:
        if self.bm25 is None or not self.bm25.is_ready():
            return []
        return self.bm25.query(query, top_k=self.candidate_pool_size)

    @staticmethod
    def _accumulate(
        fused: Dict[str, ScoredChunk],
        fused_scores: Dict[str, float],
        results: List[ScoredChunk],
        weight: float,
        rrf_k: int = 60,
    ) -> None:
        ranked = sorted(results, key=lambda c: c.score, reverse=True)
        for rank, chunk in enumerate(ranked, start=1):
            if chunk.score <= 0:
                continue
            fused.setdefault(chunk.id, chunk)
            fused_scores[chunk.id] = fused_scores.get(chunk.id, 0.0) + weight / (rrf_k + rank)
