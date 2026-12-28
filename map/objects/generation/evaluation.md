---
type: object
cluster: generation
universe: live
status: verified
entity: src/evaluation/metrics.py
description: Retrieval metrics, lexical generation-quality proxies, and a fine-tuning CLI for reranker/embedder.
verified: 2026-12-22
revision: main @ 6271ec3 + working tree
---

# Evaluation and fine-tuning

`src/evaluation/` provides retrieval metrics, lightweight lexical proxies for answer grounding/relevance, and a manual fine-tuning CLI that can learn from labeled triples or feedback JSONL.

## Why this shape

Quality checks should not require an external judge service: retrieval metrics are
classic labeled-set functions, and generation scores are dependency-free token
overlap proxies useful for smoke tests. Fine-tuning is an offline manual step
(sentence-transformers) so it stays out of the request path and off the default
runtime; it can mine feedback records for training pairs.

## Shape

- Retrieval metrics: `precision_at_k`, `recall_at_k`, `mean_reciprocal_rank`, `ndcg_at_k`; registry and `evaluate_retrieval(retrieved_ids, relevant_ids, k=5, metrics=None)`. Citations: `src/evaluation/metrics.py:25-72`
- Generation proxies: `faithfulness_proxy` (share of answer tokens appearing in retrieved context) and `answer_relevance_proxy` (share of question tokens appearing in the answer); `evaluate_generation` returns requested proxies (defaults both). Citations: `src/evaluation/metrics.py:77-112`
- Pipeline integration: `ask(evaluate=True)` computes generation metrics and includes them in the response and the stored assistant message. Citations: `src/pipeline.py:319-326`, `src/pipeline.py:351-352`, `api/schemas.py:8-13`, `config/default.yaml:131-133`
- Fine-tuning data: `load_pairs_csv` reads `query,positive,negative`; `mine_pairs_from_feedback` reads FeedbackStore records where `rating up/down` and `extra.chunk_texts` supply positives/negatives; `finetune_reranker` and `finetune_embedder` use sentence-transformers + torch; CLI `python -m src.evaluation.finetune --mode ... [--pairs ... | --feedback ...] --out ...`. Citations: `src/evaluation/finetune.py:26-124`
- Caveat: `mine_pairs_from_feedback` requires `extra.chunk_texts`, but current `RAGPipeline.submit_feedback` calls `FeedbackStore.record` without `extra`, so feedback from the API alone will not yield mined pairs. Citations: `src/evaluation/finetune.py:49-59`, `src/pipeline.py:398-414`, `src/feedback/feedback_store.py:27-46`
- `scripts/demo.py` illustrates `evaluate_retrieval` with a stand-in relevant id. Citations: `scripts/demo.py:71-86`

## Connected to

- **owns:** offline/auxiliary scoring functions and model adaptation CLI.
- **owned-by:** [RAGPipeline](../core/rag-pipeline.md) imports `evaluate_generation`; scripts import metrics.
- **joins:** [feedback store](../storage/feedback-store.md) (training pairs from JSONL), [prompts](prompts.md) (metrics are computed over answer/context), [api schemas](../interface/api-schemas.md) (`generation_metrics` field).
- **looks-like-but-is-not:** the online retrieval/generation path (only runs when `evaluate=True` or when the CLI is run); `feedback_store` storage itself; reranker/embedder runtime classes (finetuning outputs saved separately, not auto-loaded by config).

## If you change this

- **Hits:** metric names/keys affect `evaluation.generation_metrics` config, `AskResponse.generation_metrics`, stored `metrics_json`, and the dashboard metrics block; finetune CLI/feedback field expectations hit feedback record shape; changing answer/context inputs affects proxy values.
- **Does not hit:** normal `ask` behavior when `evaluate=False`; retrieval ranking; chat persistence unless metrics keys change.

## Surfaces

| Surface | Role |
|---|---|
| `RAGPipeline.ask(evaluate=True)` | computes + returns/stores generation metrics |
| `scripts/demo.py` | calls retrieval metrics |
| CLI `python -m src.evaluation.finetune` | reads pairs CSV or feedback JSONL, writes model dirs |
| Dashboard | displays stored answer metrics when enabled |

## See

- Source: `src/evaluation/metrics.py`
- Also: `src/evaluation/finetune.py`
