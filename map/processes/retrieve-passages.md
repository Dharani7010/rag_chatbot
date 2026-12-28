---
type: process
status: verified
description: Run retrieval-only preview and keyword coverage checks without generating an answer or saving history.
consumes: [../objects/interface/fastapi-app.md, ../objects/core/rag-pipeline.md, ../objects/retrieval/hybrid-retriever.md, ../objects/retrieval/query-expansion-and-relevance.md, ../objects/generation/prompts.md]
produces: [../objects/retrieval/hybrid-retriever.md]
verified: 2026-12-22
revision: main @ 6271ec3 + working tree
---

# Retrieve passages

This movement exposes retrieval and coverage diagnostics: `POST /query/retrieve` returns ranked passages with source payload and retrieval flags, while `POST /query/check` reports keyword coverage over the indexed corpus.

## Input → Movement → Output

**Input:** a `RetrieveRequest` for `/query/retrieve` or a `CheckRequest` for `/query/check`. **Movement:** `/query/retrieve` calls the hybrid retriever with the requested toggles, computes keyword matches, and formats sources; `/query/check` extracts keywords and checks them against the pipeline's cached corpus texts/tokens with no retriever or LLM call. **Output:** a `RetrieveResponse` with sources/retrieved ids/matched terms/retrieval flags, or a `CheckResponse` with keywords/matched terms/relatedness/has_related_content — neither route calls the LLM or persists anything.

## Why this shape

Before spending an LLM call, users and the dashboard need to see what retrieval found and whether the question overlaps the indexed corpus at all. Keeping these as separate pipeline methods keeps `ask` focused on generation and persistence, and lets the preview route accept the same retrieval toggles for testing. `/query/check` uses the corpus cache that `_refresh_bm25_index` maintains, so it answers instantly and does not load an embedding or LLM model.

## Steps

1. `POST /query/retrieve` validates `RetrieveRequest` and calls `pipeline.retrieve(question, top_k, where, use_hybrid, use_reranker, use_query_expansion)`, wrapping the result in `RetrieveResponse` (`api/main.py:237-248`, `api/schemas.py:72-88`).
2. `retrieve` defaults `top_k` from config, calls `retriever.retrieve`, then extracts keywords and computes `matched_terms` against the returned chunks and against the cached corpus (`src/pipeline.py:221-249`).
3. The response carries `sources` built by `build_sources_payload` with no source cap, retrieved chunk ids, and `retrieval` flags from the retriever's `last_run` (`src/pipeline.py:244-256`).
4. `POST /query/check` validates `CheckRequest` and returns `pipeline.check_question(question)` wrapped in `CheckResponse` without calling a retriever or LLM (`api/main.py:231-234`, `api/schemas.py:90-99`).
5. `check_question` extracts keywords from the question, matches them against `_corpus_texts` (populated by the BM25 refresh), and returns keywords, matched terms, `relatedness`, and `has_related_content` (`src/pipeline.py:210-219`, `src/retrieval/relevance.py:8-75`).

## If you change this

- **Hits:** changing retrieval toggles or `last_run` keys affects `/query/retrieve` responses and the dashboard preview; changing relevance helpers affects `matched_terms`, `relatedness`, and `has_related_content` on preview, check, and ask; changing the corpus cache in `_refresh_bm25_index` affects `/query/check`.
- **Does not hit:** stored vectors, BM25 index contents, prompts used by `ask`, SQLite conversations, or feedback JSONL; these routes never write state.

## Surfaces

| Surface | Role |
|---|---|
| Dashboard retrieval preview / query check UI | calls these routes through `api/static/app.js` |
| API clients | call `POST /query/retrieve` and `POST /query/check` |
| `scripts/demo.py` | calls `retriever.retrieve` directly for evaluation |

## See

- Objects: [FastAPI app](../objects/interface/fastapi-app.md), [RAGPipeline](../objects/core/rag-pipeline.md), [hybrid retriever](../objects/retrieval/hybrid-retriever.md), [query expansion and relevance](../objects/retrieval/query-expansion-and-relevance.md), [prompts](../objects/generation/prompts.md)
- Source: `src/pipeline.py`, `api/main.py`
