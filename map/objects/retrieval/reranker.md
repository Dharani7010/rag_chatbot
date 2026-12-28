---
type: object
cluster: retrieval
universe: live
status: verified
entity: src/retrieval/reranker.py
description: Cross-encoder reranker that rescores the fused candidate pool and returns the top passages.
verified: 2026-12-22
revision: main @ 6271ec3 + working tree
---

# Reranker (`CrossEncoderReranker`)

`CrossEncoderReranker` scores every (query, candidate passage) pair jointly with a small cross-encoder, min-max normalizes the scores, and returns the best `top_n`.

## Why this shape

A cross-encoder sees query and passage together, so it ranks relevant passages
more accurately than the bi-encoder embeddings used for initial retrieval. That
is too slow for the full corpus, so it is only applied to the fused candidate
pool (`candidate_pool_size`, default 25) before keeping `top_k` (default 5).
Scores are normalized to `[0, 1]` so downstream display stays consistent.

## Shape

- Loads `sentence_transformers.CrossEncoder` with model name (default `cross-encoder/ms-marco-MiniLM-L-6-v2`) and device. Citations: `src/retrieval/reranker.py:15-21`
- `rerank(query, candidates, top_n)`: builds `(query, chunk.text)` pairs, predicts raw scores, min-max normalizes with zero-span guard, sorts descending, slices `top_n`. Citations: `src/retrieval/reranker.py:23-36`
- Pipeline creates reranker only when `retrieval.use_reranker` is true, passing config model/device. Citations: `src/pipeline.py:63-68`, `config/default.yaml:86-90`
- HybridRetriever calls reranker when `use_reranker` is true, reranker exists, and candidates exist; `last_run["reranked"]` records whether it ran. Citations: `src/retrieval/hybrid_retriever.py:79-91`

## Connected to

- **owns:** final passage ordering/scores for reranked queries.
- **owned-by:** [RAGPipeline](../core/rag-pipeline.md) constructs it; [hybrid retriever](hybrid-retriever.md) invokes it.
- **joins:** [hybrid retriever](hybrid-retriever.md) (candidates in, reranked chunks out), [prompts](../generation/prompts.md) (top chunks become context + sources).
- **looks-like-but-is-not:** [embeddings](embeddings.md) bi-encoder (query/passage embedded separately); BM25 (lexical scoring only).

## If you change this

- **Hits:** model/device or normalization changes affect `POST /query/ask` and `/query/retrieve` result order, `sources` scores/previews, and the passages sent to the LLM; disabling `retrieval.use_reranker` skips reranking and leaves fused order; model load adds startup time/memory.
- **Does not hit:** stored vectors/BM25/chunks, SQLite history, ingestion, prompts (except which chunks they receive).

## Surfaces

| Surface | Role |
|---|---|
| `RAGPipeline` init | constructs if `retrieval.use_reranker` |
| `HybridRetriever` | invokes on fused candidates |
| API ask/retrieve | receives reranked chunks/sources |

## See

- Source: `src/retrieval/reranker.py`
