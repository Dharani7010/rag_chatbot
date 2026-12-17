"""Prompt templates for the RAG generation step."""
from __future__ import annotations

from typing import List, Optional

from src.vectorstore.base import ScoredChunk

SYSTEM_PROMPT = """Answer questions using ONLY the numbered context passages below. Follow these rules strictly:

1. Answer only from the numbered context passages. Never use outside knowledge.
2. Cite every factual claim with the passage number in brackets, e.g. [1]. Cite immediately after the claim, not at the end.
3. If the passages do not contain the answer, reply exactly: "I could not find this in your documents." Do not guess, do not apologize, do not add general advice.
4. If the passages only partially answer the question, answer the part that is supported and state plainly which part is missing.
5. If the question has several parts, answer each part in its own short paragraph.
6. Start with the answer. No preamble, no restating the question, no closing summary.
7. Keep the answer under 200 words unless the question asks for detail.
8. Quote exact figures, names and dates from the passages rather than paraphrasing them.
"""

NO_CONTEXT_ANSWER = "I could not find this in your documents. Try uploading a file that covers it, or rephrase the question."


def format_context(chunks: List[ScoredChunk], max_sources: int = 5) -> str:
    lines = []
    for i, chunk in enumerate(chunks[:max_sources], start=1):
        source = chunk.metadata.get("source_file") or chunk.metadata.get("url") or chunk.metadata.get("source_type", "unknown")
        lines.append(f"[{i}] (source: {source})\n{chunk.text}")
    return "\n\n".join(lines)


def build_rag_prompt(
    question: str,
    chunks: List[ScoredChunk],
    max_sources: int = 5,
    matched_terms: Optional[List[str]] = None,
) -> str:
    context = format_context(chunks, max_sources=max_sources)
    if not context.strip():
        context = "(no relevant context was found)"
    terms_line = ""
    if matched_terms:
        terms_line = f"Relevant terms found in your documents: {', '.join(matched_terms)}\n\n"
    return (
        f"Context passages:\n{context}\n\n"
        f"{terms_line}"
        f"Question: {question}\n\n"
        "Answer the question using only the context above, with bracketed citations."
    )


def build_sources_payload(chunks: List[ScoredChunk], max_sources: int = 5) -> List[dict]:
    """Structured source list returned alongside the answer for UI display / auditing."""
    payload = []
    for i, chunk in enumerate(chunks[:max_sources], start=1):
        payload.append(
            {
                "index": i,
                "chunk_id": chunk.id,
                "score": round(chunk.score, 4),
                "source": chunk.metadata.get("source_file") or chunk.metadata.get("url") or chunk.metadata.get("source_type"),
                "preview": chunk.text[:240] + ("..." if len(chunk.text) > 240 else ""),
            }
        )
    return payload
