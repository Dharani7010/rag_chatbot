#!/usr/bin/env python3
"""Ingest the bundled sample dataset directly into the vector store, without
going through the API. Useful for quick local testing.

Usage:
    python scripts/ingest_sample_data.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.config_loader import Config
from src.ingestion.csv_loader import CSVLoader
from src.pipeline import RAGPipeline


def main():
    config = Config.load()
    pipeline = RAGPipeline(config=config)

    sample_csv = Path(__file__).resolve().parent.parent / "data" / "sample" / "sample_faq.csv"
    loader = CSVLoader(text_columns=["question", "answer"])
    docs = list(loader.load(str(sample_csv)))

    print(f"Loaded {len(docs)} raw documents from {sample_csv.name}")
    result = pipeline.ingest_documents(docs)
    print(f"Ingestion result: {result}")


if __name__ == "__main__":
    main()
