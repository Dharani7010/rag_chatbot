#!/usr/bin/env python3
"""End-to-end demo: ingest the sample FAQ dataset, ask questions, inspect
sources, run a tiny retrieval evaluation, and record feedback.

This talks to the pipeline directly (no running server needed) so it's the
fastest way to sanity-check a config end to end.

Usage:
    export ANTHROPIC_API_KEY=sk-ant-...     # or set generation.provider: ollama in config
    python scripts/demo.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.config_loader import Config
from src.evaluation.metrics import evaluate_retrieval
from src.ingestion.csv_loader import CSVLoader
from src.pipeline import RAGPipeline


def main():
    print("=" * 70)
    print("RAG SYSTEM DEMO")
    print("=" * 70)

    config = Config.load()
    print(f"\n[1/4] Building pipeline (embeddings={config.get('embeddings.provider')}, "
          f"vectorstore={config.get('vectorstore.provider')}, generation={config.get('generation.provider')})...")
    pipeline = RAGPipeline(config=config)

    # ---- Ingest ----
    print("\n[2/4] Ingesting sample FAQ dataset...")
    sample_csv = Path(__file__).resolve().parent.parent / "data" / "sample" / "sample_faq.csv"
    docs = list(CSVLoader(text_columns=["question", "answer"]).load(str(sample_csv)))
    ingest_result = pipeline.ingest_documents(docs)
    print(f"    -> {ingest_result}")

    # ---- Ask questions ----
    print("\n[3/4] Asking questions...")
    questions = [
        "Why would I use hybrid retrieval instead of just vector search?",
        "What's the point of splitting documents into chunks?",
        "How do I keep API endpoints secure?",
    ]

    session_id = "demo-session"
    for q in questions:
        print(f"\n  Q: {q}")
        try:
            result = pipeline.ask(q, session_id=session_id, evaluate=True)
        except RuntimeError as e:
            print(f"    [skipped — no LLM configured: {e}]")
            continue
        print(f"  A: {result['answer']}")
        print(f"  Sources: {[s['source'] for s in result['sources']]}")
        print(f"  Generation metrics: {result.get('generation_metrics')}")

        # Record a sample piece of feedback for the first question.
        pipeline.submit_feedback(
            query=q,
            answer=result["answer"],
            retrieved_chunk_ids=result["retrieved_chunk_ids"],
            rating="up",
            session_id=session_id,
        )

    # ---- Tiny retrieval evaluation ----
    print("\n[4/4] Running a small retrieval evaluation...")
    # In a real eval set you'd hand-label which chunk_ids are relevant per
    # query. Here we just check that retrieval returns *something* sensible
    # for a query whose answer we know is in the corpus, using the top
    # retrieved chunk itself as a stand-in "relevant" id to illustrate the
    # metric plumbing.
    eval_query = "What does top_k control?"
    chunks = pipeline.retriever.retrieve(eval_query, top_k=5)
    if chunks:
        retrieved_ids = [c.id for c in chunks]
        relevant_ids = [retrieved_ids[0]]  # stand-in ground truth
        metrics = evaluate_retrieval(retrieved_ids, relevant_ids, k=5)
        print(f"    Retrieval metrics (illustrative): {metrics}")
    else:
        print("    No chunks retrieved — check that ingestion succeeded.")

    print("\nDone. Vector store stats:", pipeline.stats())


if __name__ == "__main__":
    main()
