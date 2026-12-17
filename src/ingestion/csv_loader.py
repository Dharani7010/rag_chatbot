"""Load documents from a CSV file. Each row becomes one RawDocument."""
from __future__ import annotations

import csv
from pathlib import Path
from typing import Iterable, List, Optional

from src.ingestion.base import RawDocument


class CSVLoader:
    def __init__(self, text_columns: Optional[List[str]] = None):
        # If text_columns is empty/None, all columns are concatenated.
        self.text_columns = text_columns or []

    def load(self, path: str, **kwargs) -> Iterable[RawDocument]:
        file_path = Path(path)
        if not file_path.exists():
            raise FileNotFoundError(f"CSV file not found: {path}")

        with open(file_path, "r", encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            for i, row in enumerate(reader):
                # DictReader maps any ragged extra fields to the None key
                # (malformed/unquoted rows) — drop those rather than let
                # them corrupt metadata downstream.
                row = {k: v for k, v in row.items() if k is not None}

                cols = self.text_columns if self.text_columns else list(row.keys())
                # If none of the configured columns exist in this CSV, fall back
                # to all columns instead of dropping every row.
                if self.text_columns and not any(c in row for c in self.text_columns):
                    cols = list(row.keys())
                text_parts = [str(row[c]) for c in cols if c in row and row[c] not in (None, "")]
                text = "\n".join(text_parts).strip()
                if not text:
                    continue
                metadata = {k: v for k, v in row.items() if k not in cols}
                metadata.update({"source_type": "csv", "source_file": str(file_path), "row_index": i})
                yield RawDocument(text=text, metadata=metadata)
