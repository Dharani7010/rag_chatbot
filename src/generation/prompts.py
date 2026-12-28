"""Prompt templates for the RAG generation step."""
from __future__ import annotations

from typing import List, Optional

from src.vectorstore.base import ScoredChunk

SYSTEM_PROMPT = """You are a friendly, helpful AI assistant chatting with the user about their uploaded documents.

Follow these rules:
1. When the numbered context passages contain information relevant to the user's message, answer from them and cite each factual claim with the passage number in brackets, e.g. [1]. Place the citation right after the claim, not at the end.
2. Use the conversation history to resolve follow-ups and references (for example "it", "that", "explain more"). Treat earlier assistant replies as context, not as new facts.
3. If the user asks about their documents and the context passages do not contain the answer, say plainly that you could not find it in their documents. Do not invent document facts.
4. Behave like a natural chatbot: greetings, thanks, small talk, and follow-up questions should get a normal conversational reply. If the user asks a general question that the passages do not cover, you may answer briefly from general knowledge, but say that it is not from their documents.
5. If the question has several parts, answer each part in its own short paragraph. If the passages only partially answer the question, answer the part that is supported and note what is missing.
6. Write in clean, readable markdown: short paragraphs, bullet or numbered lists when helpful, **bold** for key terms, and `inline code` for code or identifiers. Do not restate the question, add filler, or close with a summary unless asked.
7. Keep answers concise (under 200 words) unless the user asks for detail.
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
        context = "(no matching passages were found in the uploaded documents)"
    terms_line = ""
    if matched_terms:
        terms_line = f"Terms from the user's message found in those passages: {', '.join(matched_terms)}\n\n"
    return (
        f"Context passages from the user's uploaded documents:\n{context}\n\n"
        f"{terms_line}"
        f"User message: {question}\n\n"
        "Respond to the user's message following your instructions."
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
