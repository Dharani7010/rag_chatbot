"""Query rewriting / expansion to improve recall before retrieval.

Strategies:
  - "llm_rewrite": ask the configured LLM to produce N alternate phrasings
    of the user's question (handles synonyms, spelling, implicit intent).
  - "synonym": lightweight, dependency-free synonym-based expansion using
    a small built-in synonym table — useful when no LLM call is desired.
  - "none": pass the query through unchanged.
"""
from __future__ import annotations

from typing import List

_BASIC_SYNONYMS = {
    "buy": ["purchase", "order"],
    "cheap": ["inexpensive", "low-cost"],
    "fix": ["repair", "resolve"],
    "error": ["issue", "bug", "problem"],
    "cancel": ["terminate", "stop"],
    "start": ["begin", "initiate"],
}


class QueryExpander:
    def __init__(self, strategy: str = "none", max_expansions: int = 2, llm_client=None):
        self.strategy = strategy
        self.max_expansions = max_expansions
        self.llm_client = llm_client

    def expand(self, query: str) -> List[str]:
        """Returns a list including the original query plus up to `max_expansions` variants."""
        if self.strategy == "none" or self.max_expansions <= 0:
            return [query]

        if self.strategy == "synonym":
            return [query] + self._synonym_variants(query)

        if self.strategy == "llm_rewrite":
            if self.llm_client is None:
                # Graceful degradation: no LLM configured, fall back to original query only.
                return [query]
            return [query] + self._llm_variants(query)

        return [query]

    def _synonym_variants(self, query: str) -> List[str]:
        variants = []
        words = query.split()
        for word, synonyms in _BASIC_SYNONYMS.items():
            if word in [w.lower().strip(".,?!") for w in words]:
                for syn in synonyms[: self.max_expansions]:
                    variants.append(query.lower().replace(word, syn))
        return variants[: self.max_expansions]

    def _llm_variants(self, query: str) -> List[str]:
        prompt = (
            f"Rewrite the following search query into {self.max_expansions} alternate phrasings "
            "that preserve the original meaning but use different wording, to improve document "
            "retrieval recall. Return ONLY the alternate queries, one per line, no numbering, "
            f"no extra commentary.\n\nQuery: {query}"
        )
        try:
            raw = self.llm_client.complete(prompt=prompt, system="You rewrite search queries concisely.")
        except Exception:  # noqa: BLE001 — expansion is best-effort, never block retrieval
            return []
        lines = [l.strip("-• ").strip() for l in raw.splitlines() if l.strip()]
        return lines[: self.max_expansions]
