"""ChromaDB-backed vector store — embedded, persisted to local disk.

This is the default backend for small/demo deployments: no separate
server process is required, and the index survives restarts because
Chroma persists to `persist_directory`.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from src.vectorstore.base import ScoredChunk, VectorRecord


class ChromaVectorStore:
    def __init__(self, persist_directory: str, collection_name: str, distance_metric: str = "cosine"):
        try:
            import chromadb
        except ImportError as e:
            raise ImportError("chromadb is required. Install with `pip install chromadb`.") from e

        self._client = chromadb.PersistentClient(path=persist_directory)
        self._collection = self._client.get_or_create_collection(
            name=collection_name,
            metadata={"hnsw:space": distance_metric},
        )

    def upsert(self, records: List[VectorRecord]) -> None:
        if not records:
            return
        self._collection.upsert(
            ids=[r.id for r in records],
            embeddings=[r.embedding for r in records],
            documents=[r.text for r in records],
            metadatas=[self._sanitize_metadata(r.metadata) for r in records],
        )

    def query(self, embedding: List[float], top_k: int, where: Optional[Dict[str, Any]] = None) -> List[ScoredChunk]:
        if self.count() == 0:
            return []
        result = self._collection.query(
            query_embeddings=[embedding],
            n_results=min(top_k, max(self.count(), 1)),
            where=where or None,
            include=["documents", "metadatas", "distances"],
        )
        chunks: List[ScoredChunk] = []
        ids = result.get("ids", [[]])[0]
        docs = result.get("documents", [[]])[0]
        metas = result.get("metadatas", [[]])[0]
        dists = result.get("distances", [[]])[0]
        for id_, doc, meta, dist in zip(ids, docs, metas, dists):
            # Chroma returns a distance (lower = closer); convert to a
            # similarity-style score in [0, 1] for cosine space.
            score = max(0.0, 1.0 - float(dist))
            chunks.append(ScoredChunk(id=id_, text=doc, metadata=meta or {}, score=score))
        return chunks

    def delete(self, ids: List[str]) -> None:
        if ids:
            self._collection.delete(ids=ids)

    def count(self) -> int:
        return self._collection.count()

    def get_all_texts(self) -> List[ScoredChunk]:
        if self.count() == 0:
            return []
        result = self._collection.get(include=["documents", "metadatas"])
        chunks = []
        for id_, doc, meta in zip(result["ids"], result["documents"], result["metadatas"]):
            chunks.append(ScoredChunk(id=id_, text=doc, metadata=meta or {}, score=0.0))
        return chunks

    @staticmethod
    def _sanitize_metadata(metadata: Dict[str, Any]) -> Dict[str, Any]:
        """Chroma only accepts str/int/float/bool metadata values."""
        clean: Dict[str, Any] = {}
        for k, v in metadata.items():
            if isinstance(v, (str, int, float, bool)) or v is None:
                clean[k] = v if v is not None else ""
            else:
                clean[k] = str(v)
        return clean
