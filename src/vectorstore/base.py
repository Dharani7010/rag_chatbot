"""Common interface every vector store backend implements."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Protocol


@dataclass
class VectorRecord:
    id: str
    text: str
    embedding: List[float]
    metadata: Dict[str, Any]


@dataclass
class ScoredChunk:
    id: str
    text: str
    metadata: Dict[str, Any]
    score: float  # higher is better, normalized to roughly [0, 1] where possible


class VectorStore(Protocol):
    def upsert(self, records: List[VectorRecord]) -> None:
        ...

    def query(self, embedding: List[float], top_k: int, where: Optional[Dict[str, Any]] = None) -> List[ScoredChunk]:
        ...

    def delete(self, ids: List[str]) -> None:
        ...

    def count(self) -> int:
        ...

    def get_all_texts(self) -> List[ScoredChunk]:
        """Return every stored chunk (used to (re)build the sparse/BM25 index)."""
        ...
