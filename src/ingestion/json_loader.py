"""Load documents from a JSON file (a list of objects, or a single object)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable, List, Optional

from src.ingestion.base import RawDocument


def _flatten_text(obj: Any, fields: Optional[List[str]] = None) -> str:
    """Concatenate string leaf values, optionally restricted to given field names."""
    parts: List[str] = []

    def walk(node: Any, key_path: str = ""):
        if isinstance(node, dict):
            for k, v in node.items():
                walk(v, k)
        elif isinstance(node, list):
            for item in node:
                walk(item, key_path)
        elif isinstance(node, (str, int, float)):
            if fields and key_path not in fields:
                return
            text = str(node).strip()
            if text:
                parts.append(text)

    walk(obj)
    return "\n".join(parts)


class JSONLoader:
    def __init__(self, text_fields: Optional[List[str]] = None):
        self.text_fields = text_fields or []

    def load(self, path: str, **kwargs) -> Iterable[RawDocument]:
        file_path = Path(path)
        if not file_path.exists():
            raise FileNotFoundError(f"JSON file not found: {path}")

        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        records = data if isinstance(data, list) else [data]
        for i, record in enumerate(records):
            text = _flatten_text(record, self.text_fields or None)
            if not text.strip():
                continue
            metadata = {"source_type": "json", "source_file": str(file_path), "record_index": i}
            if isinstance(record, dict) and "id" in record:
                metadata["original_id"] = record["id"]
            yield RawDocument(text=text, metadata=metadata)
