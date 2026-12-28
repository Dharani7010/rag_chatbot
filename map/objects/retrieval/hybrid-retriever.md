---
type: object
cluster: retrieval
universe: live
status: verified
entity: src/retrieval/hybrid_retriever.py
description: Fuses dense vector and BM25 results per query variant, truncates to a candidate pool, and reranks.
verified: 2026-12-22
revision: main @ 6271ec3 + working tree
---

# Hybrid retriever (`HybridRetriever`)

`HybridRetriever` performs optional query expansion, fuses dense (vector) and sparse (BM25) results by weighted score per chunk id, keeps the top candidate pool, and optionally reranks it with a cross-encoder.

## Why this shape

Meaning-based vectors and exact-term BM25 fail on different queries, so running
both and summing weighted scores combines their recall. Query expansion runs
multiple phrasings through both legs. The cross-encoder reranker is accurate but
expensive, so only the top `candidate_pool_size` fused candidates reach it.
`last_run` records which features actually ran and candidate counts for API
reporting/debugging.

## Shape

- Constructor takes `vectorstore`, `embedder`, optional `bm25`, `reranker`, `query_expander`, weights (defaults 0.6/0.4), `candidate_pool_size` (25), and initializes `last_run`. Citations: `src/retrieval/hybrid_retriever.py:16-43`
- `retrieve(query, top_k, where, use_hybrid, use_reranker, use_query_expansion)`: expands query list; for each query variant runs dense search and optionally sparse search, accumulating `weight * score` per chunk id; sorts fused scores, takes candidate pool; updates `last_run`; reranks if enabled and candidates exist, else returns top_k. Citations: `src/retrieval/hybrid_retriever.py:45-91`
- `_dense_search` embeds the query and calls `vectorstore.query(query_embedding, top_k=candidate_pool_size, where=where)`; `_sparse_search` calls BM25 (ignores `where`). Citations: `src/retrieval/hybrid_retriever.py:93-100`
- `_accumulate` dedupes by chunk id and sums weighted scores across query variants/legs. Citations: `src/retrieval/hybrid_retriever.py:102-111`
- Config: top_k 5, weights 0.6/0.4, pool 25, reranker + expansion toggles. Citations: `config/default.yaml:81-94`
- Pipeline constructs it with configured components and calls it from `ask` (with condensed follow-up query) and `retrieve`; response `retrieval` summary reads `last_run`. Citations: `src/pipeline.py:86-95`, `src/pipeline.py:233-255`, `src/pipeline.py:294-305`, `src/pipeline.py:344-349`

## Connected to

- **owns:** fusion policy, candidate pool, per-call retrieval trace (`last_run`).
- **owned-by:** [RAGPipeline](../core/rag-pipeline.md) constructs and calls it.
- **joins:** [vector store](vector-store.md) + [embeddings](embeddings.md) (dense leg), [BM25 index](bm25-index.md) (sparse leg), [query expansion / relevance](query-expansion-and-relevance.md) (pre-step), [reranker](reranker.md) (post-step).
- **looks-like-but-is-not:** `vectorstore.query` alone (dense only); `RAGPipeline.retrieve` (just wraps this and builds a response); `ask` (adds LLM + persistence).

## If you change this

- **Hits:** weights, pool size, or fusion changes ranking for both `POST /query/ask` and `POST /query/retrieve`; changing `last_run` keys breaks `RAGPipeline`'s `retrieval` response fields and the metrics display; propagation of `where` currently filters dense Chroma only, never BM25 or Qdrant.
- **Does not hit:** stored vectors/BM25 contents, chunking, prompts, conversation store. No persistence/migration is needed for ranking tweaks.

## Surfaces

| Surface | Role |
|---|---|
| `RAGPipeline.ask` / `.retrieve` | calls `retrieve()`, reads `last_run` |
| `HybridRetriever.retrieve` (direct) | `scripts/demo.py` evaluation example calls it |
| Dashboard | indirect via response `sources` and `retrieval` |

## See

- Source: `src/retrieval/hybrid_retriever.py`
