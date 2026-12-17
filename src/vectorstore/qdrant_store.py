"""Qdrant-backed vector store. Works against a local Docker instance or Qdrant Cloud."""
from __future__ import annotations

import uuid
from typing import Any, Dict, List, Optional

from src.vectorstore.base import ScoredChunk, VectorRecord


def _to_qdrant_id(record_id: str) -> str:
    """Qdrant point IDs must be UUIDs or unsigned ints; derive a stable UUID from our string id."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, record_id))


class QdrantVectorStore:
    def __init__(self, url: str, collection_name: str, api_key: Optional[str] = None, dimension: int = 384, distance_metric: str = "cosine"):
        try:
            from qdrant_client import QdrantClient
            from qdrant_client.http import models as qmodels
        except ImportError as e:
            raise ImportError("qdrant-client is required. Install with `pip install qdrant-client`.") from e

        self._qmodels = qmodels
        self._client = QdrantClient(url=url, api_key=api_key)
        self._collection_name = collection_name

        distance_map = {"cosine": qmodels.Distance.COSINE, "euclidean": qmodels.Distance.EUCLID, "dot": qmodels.Distance.DOT}
        existing = [c.name for c in self._client.get_collections().collections]
        if collection_name not in existing:
            self._client.create_collection(
                collection_name=collection_name,
                vectors_config=qmodels.VectorParams(size=dimension, distance=distance_map.get(distance_metric, qmodels.Distance.COSINE)),
            )

    def upsert(self, records: List[VectorRecord]) -> None:
        if not records:
            return
        points = [
            self._qmodels.PointStruct(
                id=_to_qdrant_id(r.id),
                vector=r.embedding,
                payload={"text": r.text, "original_id": r.id, **r.metadata},
            )
            for r in records
        ]
        self._client.upsert(collection_name=self._collection_name, points=points)

    def query(self, embedding: List[float], top_k: int, where: Optional[Dict[str, Any]] = None) -> List[ScoredChunk]:
        results = self._client.search(collection_name=self._collection_name, query_vector=embedding, limit=top_k)
        chunks = []
        for r in results:
            payload = dict(r.payload or {})
            text = payload.pop("text", "")
            original_id = payload.pop("original_id", str(r.id))
            chunks.append(ScoredChunk(id=original_id, text=text, metadata=payload, score=float(r.score)))
        return chunks

    def delete(self, ids: List[str]) -> None:
        if ids:
            self._client.delete(collection_name=self._collection_name, points_selector=[_to_qdrant_id(i) for i in ids])

    def count(self) -> int:
        return self._client.count(collection_name=self._collection_name).count

    def get_all_texts(self) -> List[ScoredChunk]:
        chunks: List[ScoredChunk] = []
        next_offset = None
        while True:
            points, next_offset = self._client.scroll(collection_name=self._collection_name, limit=256, offset=next_offset)
            for p in points:
                payload = dict(p.payload or {})
                text = payload.pop("text", "")
                original_id = payload.pop("original_id", str(p.id))
                chunks.append(ScoredChunk(id=original_id, text=text, metadata=payload, score=0.0))
            if next_offset is None:
                break
        return chunks
