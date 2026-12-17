"""Shared types for the ingestion layer."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, Protocol


@dataclass
class RawDocument:
    """A single unit of content pulled from a source, before chunking."""

    text: str
    metadata: Dict[str, Any] = field(default_factory=dict)
    source_id: str = ""

    def __post_init__(self):
        if not self.source_id:
            digest = hashlib.sha1(self.text.encode("utf-8", errors="ignore")).hexdigest()[:16]
            self.source_id = digest


class DocumentLoader(Protocol):
    """Every loader (csv, json, pdf, web, postgres, mongodb, ...) implements this."""

    def load(self, **kwargs) -> Iterable[RawDocument]:
        ...
