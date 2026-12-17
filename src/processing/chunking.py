"""Document chunking strategies with configurable size and overlap.

Three strategies are supported:
  - "fixed":     naive fixed-width character windows with overlap
  - "recursive": splits on paragraph -> sentence -> word boundaries,
                 recombining into chunks close to `chunk_size` (like
                 LangChain's RecursiveCharacterTextSplitter, simplified)
  - "sentence":  groups whole sentences until the size budget is hit
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, List

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")
_PARAGRAPH_SPLIT_RE = re.compile(r"\n\s*\n")


@dataclass
class Chunk:
    text: str
    chunk_index: int
    metadata: Dict[str, Any] = field(default_factory=dict)


class BaseChunker:
    def __init__(self, chunk_size: int = 800, chunk_overlap: int = 120, min_chunk_chars: int = 20):
        if chunk_overlap >= chunk_size:
            raise ValueError("chunk_overlap must be smaller than chunk_size")
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.min_chunk_chars = min_chunk_chars

    def split(self, text: str) -> List[str]:
        raise NotImplementedError

    def chunk(self, text: str, base_metadata: Dict[str, Any] | None = None) -> List[Chunk]:
        pieces = [p for p in self.split(text) if len(p.strip()) >= self.min_chunk_chars]
        chunks = []
        for i, piece in enumerate(pieces):
            meta = dict(base_metadata or {})
            meta.update({"chunk_index": i, "chunk_char_count": len(piece)})
            chunks.append(Chunk(text=piece.strip(), chunk_index=i, metadata=meta))
        return chunks


class FixedSizeChunker(BaseChunker):
    """Simple sliding window over raw characters."""

    def split(self, text: str) -> List[str]:
        if not text:
            return []
        step = self.chunk_size - self.chunk_overlap
        return [text[i : i + self.chunk_size] for i in range(0, len(text), step) if text[i : i + self.chunk_size].strip()]


class SentenceChunker(BaseChunker):
    """Packs whole sentences into chunks up to chunk_size, with sentence-level overlap."""

    def split(self, text: str) -> List[str]:
        sentences = [s.strip() for s in _SENTENCE_SPLIT_RE.split(text) if s.strip()]
        if not sentences:
            return []

        chunks: List[str] = []
        current: List[str] = []
        current_len = 0

        for sentence in sentences:
            if current_len + len(sentence) + 1 > self.chunk_size and current:
                chunks.append(" ".join(current))
                # carry over trailing sentences as overlap
                overlap_sentences: List[str] = []
                overlap_len = 0
                for s in reversed(current):
                    if overlap_len + len(s) > self.chunk_overlap:
                        break
                    overlap_sentences.insert(0, s)
                    overlap_len += len(s)
                current = overlap_sentences
                current_len = overlap_len

            current.append(sentence)
            current_len += len(sentence) + 1

        if current:
            chunks.append(" ".join(current))
        return chunks


class RecursiveChunker(BaseChunker):
    """
    Tries to split on the largest structural boundary first (paragraphs),
    falling back to sentences, then words, recombining pieces into chunks
    close to `chunk_size` with `chunk_overlap` characters of context carried
    between consecutive chunks. This keeps semantically related text
    together far better than a naive fixed window.
    """

    def _atomic_units(self, text: str) -> List[str]:
        paragraphs = [p.strip() for p in _PARAGRAPH_SPLIT_RE.split(text) if p.strip()]
        units: List[str] = []
        for para in paragraphs:
            if len(para) <= self.chunk_size:
                units.append(para)
                continue
            sentences = [s.strip() for s in _SENTENCE_SPLIT_RE.split(para) if s.strip()]
            for sent in sentences:
                if len(sent) <= self.chunk_size:
                    units.append(sent)
                else:
                    words = sent.split(" ")
                    buf = ""
                    for w in words:
                        if len(buf) + len(w) + 1 > self.chunk_size:
                            units.append(buf)
                            buf = w
                        else:
                            buf = f"{buf} {w}".strip()
                    if buf:
                        units.append(buf)
        return units

    def split(self, text: str) -> List[str]:
        units = self._atomic_units(text)
        if not units:
            return []

        chunks: List[str] = []
        current = ""
        for unit in units:
            candidate = f"{current}\n\n{unit}".strip() if current else unit
            if len(candidate) > self.chunk_size and current:
                chunks.append(current)
                # start next chunk with overlap tail of the previous chunk
                tail = current[-self.chunk_overlap :] if self.chunk_overlap else ""
                current = f"{tail}\n\n{unit}".strip() if tail else unit
            else:
                current = candidate
        if current:
            chunks.append(current)
        return chunks


_STRATEGIES = {
    "fixed": FixedSizeChunker,
    "recursive": RecursiveChunker,
    "sentence": SentenceChunker,
}


def get_chunker(strategy: str, chunk_size: int, chunk_overlap: int, min_chunk_chars: int = 20) -> BaseChunker:
    cls = _STRATEGIES.get(strategy)
    if cls is None:
        raise ValueError(f"Unknown chunking strategy '{strategy}'. Options: {list(_STRATEGIES)}")
    return cls(chunk_size=chunk_size, chunk_overlap=chunk_overlap, min_chunk_chars=min_chunk_chars)
