"""Dependency-free keyword relevance helpers for checking whether a question
relates to the indexed corpus before spending an LLM call."""
from __future__ import annotations

import re
from typing import List, Sequence

_STOPWORDS = {
    "a", "about", "above", "after", "again", "against", "all", "am", "an", "and",
    "any", "are", "as", "at", "be", "because", "been", "before", "being", "below",
    "between", "both", "but", "by", "can", "could", "did", "do", "does", "doing",
    "down", "during", "each", "few", "for", "from", "further", "had", "has", "have",
    "having", "he", "her", "here", "hers", "herself", "him", "himself", "his", "how",
    "i", "if", "in", "into", "is", "it", "its", "itself", "just", "me", "more",
    "most", "my", "myself", "no", "nor", "not", "now", "of", "off", "on", "once",
    "only", "or", "other", "our", "ours", "ourselves", "out", "over", "own", "same",
    "she", "should", "so", "some", "such", "than", "that", "the", "their", "theirs",
    "them", "themselves", "then", "there", "these", "they", "this", "those", "through",
    "to", "too", "under", "until", "up", "very", "was", "we", "were", "what", "when",
    "where", "which", "while", "who", "whom", "why", "will", "with", "would", "you",
    "your", "yours", "yourself", "yourselves",
}

_WORD_RE = re.compile(r"\b\w+\b")


def extract_keywords(text: str, min_len: int = 3, max_terms: int = 12) -> List[str]:
    """Lowercase word tokens minus stopwords/numbers, deduped and capped."""
    keywords: List[str] = []
    seen = set()
    for token in _WORD_RE.findall(text.lower()):
        if token in _STOPWORDS or len(token) < min_len or token.isdigit():
            continue
        if token in seen:
            continue
        seen.add(token)
        keywords.append(token)
        if len(keywords) >= max_terms:
            break
    return keywords


def _stem(word: str) -> str:
    """Crude suffix strip: ing, ed, es, s (only if remainder is >= 4 chars)."""
    for suffix in ("ing", "ed", "es", "s"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 4:
            return word[: -len(suffix)]
    return word


def _tokens_from_texts(texts: Sequence[str]) -> set:
    tokens = set()
    for text in texts:
        for word in _WORD_RE.findall(str(text).lower()):
            tokens.add(word)
            tokens.add(_stem(word))
    return tokens


def match_terms(keywords: List[str], texts: Sequence[str]) -> List[str]:
    """Return keywords that appear in texts (raw or stemmed), preserving order."""
    tokens = _tokens_from_texts(texts)
    matched: List[str] = []
    for keyword in keywords:
        kw = str(keyword).lower()
        if kw in tokens or _stem(kw) in tokens:
            matched.append(keyword)
    return matched


def relatedness(keywords: List[str], texts: Sequence[str]) -> float:
    """Fraction of keywords matched in texts, 0.0 to 1.0."""
    if not keywords:
        return 0.0
    return len(match_terms(keywords, texts)) / len(keywords)
