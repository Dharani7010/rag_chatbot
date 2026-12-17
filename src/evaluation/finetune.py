"""Fine-tune the embedding model (bi-encoder) or the reranker (cross-encoder)
on domain-specific data, using either:
  - an explicit labeled CSV of (query, positive_text, negative_text) triples, or
  - positive/negative pairs mined from the feedback store (thumbs-up chunks as
    positives, co-retrieved thumbs-down chunks as negatives for the same query).

This is intentionally CPU-friendly: small batch sizes, a couple of epochs,
and it works with the same `all-MiniLM-L6-v2` / cross-encoder models used
at inference time. It's meant for small/demo-scale domain adaptation, not
large-scale training.

Usage:
    python -m src.evaluation.finetune --mode reranker --pairs data/pairs.csv --out storage/finetuned_reranker
    python -m src.evaluation.finetune --mode embedder --pairs data/pairs.csv --out storage/finetuned_embedder
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path
from typing import List, Tuple

from src.feedback.feedback_store import FeedbackStore


def load_pairs_csv(path: str) -> List[Tuple[str, str, str]]:
    """CSV with columns: query,positive,negative"""
    pairs = []
    with open(path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            pairs.append((row["query"], row["positive"], row["negative"]))
    return pairs


def mine_pairs_from_feedback(feedback_path: str) -> List[Tuple[str, str, str]]:
    """Builds (query, positive, negative) triples from feedback records.

    A record with rating="up" contributes its top retrieved chunk as a
    positive; any chunk retrieved for the same query in a rating="down"
    record becomes a hard negative.
    """
    store = FeedbackStore(feedback_path)
    records = store.read_all()

    positives_by_query, negatives_by_query = {}, {}
    for r in records:
        query = r["query"]
        chunk_texts = (r.get("extra") or {}).get("chunk_texts", [])
        if r.get("rating") == "up" and chunk_texts:
            positives_by_query.setdefault(query, chunk_texts[0])
        elif r.get("rating") == "down" and chunk_texts:
            negatives_by_query.setdefault(query, chunk_texts[0])

    triples = []
    for query, pos in positives_by_query.items():
        neg = negatives_by_query.get(query)
        if neg:
            triples.append((query, pos, neg))
    return triples


def finetune_reranker(pairs: List[Tuple[str, str, str]], base_model: str, output_dir: str, epochs: int = 1, batch_size: int = 8) -> None:
    from sentence_transformers import CrossEncoder, InputExample
    from torch.utils.data import DataLoader

    examples = []
    for query, pos, neg in pairs:
        examples.append(InputExample(texts=[query, pos], label=1.0))
        examples.append(InputExample(texts=[query, neg], label=0.0))

    model = CrossEncoder(base_model, num_labels=1)
    dataloader = DataLoader(examples, shuffle=True, batch_size=batch_size)
    model.fit(train_dataloader=dataloader, epochs=epochs, warmup_steps=max(1, len(examples) // 10))
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    model.save(output_dir)
    print(f"Saved fine-tuned reranker to {output_dir}")


def finetune_embedder(pairs: List[Tuple[str, str, str]], base_model: str, output_dir: str, epochs: int = 1, batch_size: int = 8) -> None:
    from sentence_transformers import SentenceTransformer, InputExample, losses
    from torch.utils.data import DataLoader

    examples = [InputExample(texts=[query, pos]) for query, pos, _ in pairs]
    model = SentenceTransformer(base_model)
    dataloader = DataLoader(examples, shuffle=True, batch_size=batch_size)
    loss = losses.MultipleNegativesRankingLoss(model)
    model.fit(train_objectives=[(dataloader, loss)], epochs=epochs, warmup_steps=max(1, len(examples) // 10))
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    model.save(output_dir)
    print(f"Saved fine-tuned embedder to {output_dir}")


def main():
    parser = argparse.ArgumentParser(description="Fine-tune embedding or reranker models on domain data.")
    parser.add_argument("--mode", choices=["reranker", "embedder"], required=True)
    parser.add_argument("--pairs", help="CSV of query,positive,negative triples")
    parser.add_argument("--feedback", help="Path to feedback.jsonl to mine pairs from, as an alternative to --pairs")
    parser.add_argument("--base-model", default=None)
    parser.add_argument("--out", required=True)
    parser.add_argument("--epochs", type=int, default=1)
    parser.add_argument("--batch-size", type=int, default=8)
    args = parser.parse_args()

    if args.pairs:
        pairs = load_pairs_csv(args.pairs)
    elif args.feedback:
        pairs = mine_pairs_from_feedback(args.feedback)
    else:
        raise SystemExit("Provide either --pairs (CSV) or --feedback (feedback.jsonl)")

    if not pairs:
        raise SystemExit("No training pairs found — need labeled data or enough feedback signal.")

    if args.mode == "reranker":
        base_model = args.base_model or "cross-encoder/ms-marco-MiniLM-L-6-v2"
        finetune_reranker(pairs, base_model, args.out, epochs=args.epochs, batch_size=args.batch_size)
    else:
        base_model = args.base_model or "all-MiniLM-L6-v2"
        finetune_embedder(pairs, base_model, args.out, epochs=args.epochs, batch_size=args.batch_size)


if __name__ == "__main__":
    main()
