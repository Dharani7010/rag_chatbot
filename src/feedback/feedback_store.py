"""Feedback loop: records user judgments (thumbs up/down, relevance flags)
on retrieved chunks and generated answers, appended as JSONL.

This is intentionally simple storage for a demo/small deployment. The
collected data has two uses:
  1. Manual/periodic analysis to spot systematically under-performing
     document sources or chunking parameters.
  2. Input for fine-tuning a re-ranker or embedding model later, e.g. via
     src/evaluation + a training script that treats "thumbs up" chunks
     as positives and co-retrieved "thumbs down" chunks as hard negatives.
"""
from __future__ import annotations

import json
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional


class FeedbackStore:
    def __init__(self, storage_path: str):
        self.storage_path = Path(storage_path)
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def record(
        self,
        query: str,
        answer: str,
        retrieved_chunk_ids: List[str],
        rating: Optional[str] = None,  # "up" | "down" | None
        relevant_chunk_ids: Optional[List[str]] = None,
        session_id: Optional[str] = None,
        extra: Optional[Dict[str, Any]] = None,
    ) -> None:
        record = {
            "timestamp": time.time(),
            "session_id": session_id,
            "query": query,
            "answer": answer,
            "retrieved_chunk_ids": retrieved_chunk_ids,
            "rating": rating,
            "relevant_chunk_ids": relevant_chunk_ids or [],
            "extra": extra or {},
        }
        with self._lock:
            with open(self.storage_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(record) + "\n")

    def read_all(self) -> List[Dict[str, Any]]:
        if not self.storage_path.exists():
            return []
        records = []
        with open(self.storage_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    records.append(json.loads(line))
        return records

    def negative_rate_by_source(self) -> Dict[str, float]:
        """Quick health check: which document sources tend to get thumbs-down,
        useful for deciding what to re-chunk, re-ingest, or exclude."""
        records = self.read_all()
        counts: Dict[str, List[int]] = {}
        for r in records:
            source = (r.get("extra") or {}).get("primary_source", "unknown")
            counts.setdefault(source, [0, 0])
            if r.get("rating") == "down":
                counts[source][0] += 1
            counts[source][1] += 1
        return {src: (down / total if total else 0.0) for src, (down, total) in counts.items()}
