"""Evaluation metrics for retrieval accuracy and generation quality.

Retrieval metrics assume a labeled evaluation set of
(query, relevant_chunk_ids) pairs — see scripts/demo.py for an example.
Generation metrics here are lightweight lexical-overlap proxies that need
no external judge model, suitable for CPU-only smoke-testing; swap in an
LLM-as-judge call (via the configured LLMClient) for higher-fidelity
scoring in production.
"""
from __future__ import annotations

import math
import re
from typing import List, Sequence

_WORD_RE = re.compile(r"\b\w+\b")


def _tokenize(text: str) -> set:
    return set(w.lower() for w in _WORD_RE.findall(text))


# ---------------- Retrieval metrics ----------------

def precision_at_k(retrieved_ids: Sequence[str], relevant_ids: Sequence[str], k: int) -> float:
    top = retrieved_ids[:k]
    if not top:
        return 0.0
    hits = sum(1 for r in top if r in relevant_ids)
    return hits / len(top)


def recall_at_k(retrieved_ids: Sequence[str], relevant_ids: Sequence[str], k: int) -> float:
    if not relevant_ids:
        return 0.0
    top = retrieved_ids[:k]
    hits = sum(1 for r in top if r in relevant_ids)
    return hits / len(relevant_ids)


def mean_reciprocal_rank(retrieved_ids: Sequence[str], relevant_ids: Sequence[str]) -> float:
    for rank, doc_id in enumerate(retrieved_ids, start=1):
        if doc_id in relevant_ids:
            return 1.0 / rank
    return 0.0


def ndcg_at_k(retrieved_ids: Sequence[str], relevant_ids: Sequence[str], k: int) -> float:
    top = retrieved_ids[:k]
    dcg = sum((1.0 / math.log2(i + 2)) for i, doc_id in enumerate(top) if doc_id in relevant_ids)
    ideal_hits = min(len(relevant_ids), k)
    idcg = sum((1.0 / math.log2(i + 2)) for i in range(ideal_hits))
    return dcg / idcg if idcg > 0 else 0.0


RETRIEVAL_METRIC_FUNCS = {
    "precision_at_k": precision_at_k,
    "recall_at_k": recall_at_k,
    "mrr": lambda retrieved, relevant, k=None: mean_reciprocal_rank(retrieved, relevant),
    "ndcg": ndcg_at_k,
}


def evaluate_retrieval(retrieved_ids: Sequence[str], relevant_ids: Sequence[str], k: int = 5, metrics: List[str] | None = None) -> dict:
    metrics = metrics or list(RETRIEVAL_METRIC_FUNCS.keys())
    results = {}
    for name in metrics:
        func = RETRIEVAL_METRIC_FUNCS.get(name)
        if func is None:
            continue
        results[name] = func(retrieved_ids, relevant_ids, k)
    return results


# ---------------- Generation metrics (lexical-overlap proxies) ----------------

def faithfulness_proxy(answer: str, context_texts: Sequence[str]) -> float:
    """Fraction of the answer's content words that also appear somewhere in
    the retrieved context — a cheap, dependency-free proxy for whether the
    answer is grounded in the retrieved passages rather than hallucinated.
    """
    answer_tokens = _tokenize(answer)
    if not answer_tokens:
        return 0.0
    context_tokens = set()
    for t in context_texts:
        context_tokens |= _tokenize(t)
    if not context_tokens:
        return 0.0
    overlap = answer_tokens & context_tokens
    return len(overlap) / len(answer_tokens)


def answer_relevance_proxy(answer: str, question: str) -> float:
    """Token overlap between the answer and the question, as a cheap
    proxy for whether the answer actually engages with what was asked."""
    q_tokens = _tokenize(question)
    a_tokens = _tokenize(answer)
    if not q_tokens or not a_tokens:
        return 0.0
    overlap = q_tokens & a_tokens
    return len(overlap) / len(q_tokens)


def evaluate_generation(answer: str, question: str, context_texts: Sequence[str], metrics: List[str] | None = None) -> dict:
    metrics = metrics or ["faithfulness_proxy", "answer_relevance_proxy"]
    results = {}
    if "faithfulness_proxy" in metrics:
        results["faithfulness_proxy"] = faithfulness_proxy(answer, context_texts)
    if "answer_relevance_proxy" in metrics:
        results["answer_relevance_proxy"] = answer_relevance_proxy(answer, question)
    return results
