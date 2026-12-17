"""Lightweight metadata extraction for ingested documents/chunks."""
from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any, Dict

_WORD_RE = re.compile(r"\b\w+\b")


def extract_basic_metadata(text: str) -> Dict[str, Any]:
    """Cheap, dependency-free stats useful for filtering/ranking later."""
    words = _WORD_RE.findall(text)
    return {
        "char_count": len(text),
        "word_count": len(words),
        "ingested_at": datetime.now(timezone.utc).isoformat(),
    }


def merge_metadata(*dicts: Dict[str, Any]) -> Dict[str, Any]:
    merged: Dict[str, Any] = {}
    for d in dicts:
        if d:
            merged.update(d)
    return merged
