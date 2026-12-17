"""Load documents from a PDF file, one RawDocument per page."""
from __future__ import annotations

from pathlib import Path
from typing import Iterable

from src.ingestion.base import RawDocument


class PDFLoader:
    def load(self, path: str, **kwargs) -> Iterable[RawDocument]:
        try:
            from pypdf import PdfReader
        except ImportError as e:
            raise ImportError(
                "pypdf is required for PDF ingestion. Install with `pip install pypdf`."
            ) from e

        file_path = Path(path)
        if not file_path.exists():
            raise FileNotFoundError(f"PDF file not found: {path}")

        reader = PdfReader(str(file_path))
        doc_title = file_path.stem
        for page_num, page in enumerate(reader.pages, start=1):
            text = (page.extract_text() or "").strip()
            if not text:
                continue
            metadata = {
                "source_type": "pdf",
                "source_file": str(file_path),
                "document_title": doc_title,
                "page_number": page_num,
                "total_pages": len(reader.pages),
            }
            yield RawDocument(text=text, metadata=metadata)
