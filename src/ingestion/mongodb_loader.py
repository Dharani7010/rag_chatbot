"""Load documents from a MongoDB collection."""
from __future__ import annotations

from typing import Iterable, List, Optional

from src.ingestion.base import RawDocument
from src.ingestion.json_loader import _flatten_text


class MongoDBLoader:
    def __init__(self, uri: str, database: str):
        self.uri = uri
        self.database = database

    def load(
        self,
        collection: str,
        text_fields: Optional[List[str]] = None,
        id_field: str = "_id",
        query_filter: Optional[dict] = None,
        limit: int = 0,
        **kwargs,
    ) -> Iterable[RawDocument]:
        try:
            from pymongo import MongoClient
        except ImportError as e:
            raise ImportError("pymongo is required for MongoDB ingestion. Install with `pip install pymongo`.") from e

        client = MongoClient(self.uri)
        try:
            coll = client[self.database][collection]
            cursor = coll.find(query_filter or {})
            if limit:
                cursor = cursor.limit(limit)
            for doc in cursor:
                text = _flatten_text(doc, text_fields or None)
                if not text.strip():
                    continue
                metadata = {"source_type": "mongodb", "collection": collection}
                source_id = str(doc.get(id_field, "")) if id_field in doc else ""
                yield RawDocument(text=text, metadata=metadata, source_id=source_id)
        finally:
            client.close()
