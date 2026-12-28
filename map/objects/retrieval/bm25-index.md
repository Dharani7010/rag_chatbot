---
type: object
cluster: retrieval
universe: live
status: verified
entity: src/retrieval/bm25_retriever.py
description: In-memory BM25 keyword index rebuilt from stored chunks on startup and after ingest/delete.
verified: 2026-12-22
revision: main @ 6271ec3 + working tree
---

# BM25 index (`BM25Retriever`)

`BM25Retriever` wraps `rank_bm25.BM25Okapi` over the current stored chunk texts; the pipeline rebuilds it in memory at startup and whenever documents are ingested or deleted.

## Why this shape

BM25 catches exact terms, IDs, acronyms, and rare phrases that dense embeddings
can under-weight. At demo scale, rebuilding from the vector store on ingest is
cheap and keeps the sparse index perfectly in sync with the vector store without
a separate persistence layer. The tradeoff is that it is per-process memory: no
shared index across workers and no persistence across restarts (startup rebuild).

## Shape

- Tokenization: lowercase words via `\b\w+\b`. Citations: `src/retrieval/bm25_retriever.py:11-15`
- `BM25Retriever`: stores ids/texts/metadata; `build(chunks)` imports `BM25Okapi`, tokenizes corpus, stores index; `is_ready()`; `query(query_text, top_k)` normalizes scores by the max positive score, skips zero/negative scores, returns top_k `ScoredChunk`s. Citations: `src/retrieval/bm25_retriever.py:18-61`
- Pipeline ownership: creates `BM25Retriever`, keeps `_corpus_texts`/`_corpus_tokens` for relevance, calls `_refresh_bm25_index()` at init, after `ingest_documents`, and after `delete_document`. Citations: `src/pipeline.py:58-61`, `src/pipeline.py:129-148`, `src/pipeline.py:203-205`
- Hybrid leg: `HybridRetriever._sparse_search` calls `bm25.query(q, top_k=candidate_pool_size)` when `use_hybrid` and ready; sparse weight default 0.4 vs dense 0.6. Citations: `src/retrieval/hybrid_retriever.py:68-71`, `src/retrieval/hybrid_retriever.py:97-100`, `config/default.yaml:81-86`

## Connected to

- **owns:** in-memory sparse keyword index (not persisted to disk).
- **owned-by:** [RAGPipeline](../core/rag-pipeline.md) owns the instance and refreshes it.
- **joins:** [vector store](vector-store.md) (supplies texts via `get_all_texts`), [hybrid retriever](hybrid-retriever.md) (sparse leg), [query expansion / relevance](query-expansion-and-relevance.md) (separate keyword helper, not this index).
- **looks-like-but-is-not:** `relevance.py` keyword overlap (no ranking index); vector store (stores embeddings, not BM25).

## If you change this

- **Hits:** tokenization/normalization changes affect only keyword ranking (rebuilt each start/ingest); changing `build`/`query` signatures hits `RAGPipeline._refresh_bm25_index` and `HybridRetriever`; adding persistence or external index would replace the rebuild-on-write design and multi-worker caveat.
- **Does not hit:** Chroma vectors or stored docs, embeddings, prompts, SQLite chats. Existing index is rebuilt automatically on restart/ingest, so no data migration is needed for tokenizer tweaks.

## Surfaces

| Surface | Role |
|---|---|
| `RAGPipeline` | owns, builds, refreshes on ingest/delete |
| `HybridRetriever` | sparse query leg when hybrid enabled |
| `stats()` | reports `bm25_ready` |

## See

- Source: `src/retrieval/bm25_retriever.py`
