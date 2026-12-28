---
type: object
cluster: core
universe: live
status: verified
entity: src/pipeline.py
description: End-to-end orchestrator for ingestion, retrieval, asking, chat history, and feedback.
verified: 2026-12-22
revision: main @ 6271ec3 + working tree
---

# RAGPipeline

`RAGPipeline` is the single orchestrator the API and scripts call for ingestion, retrieval, chat turns, conversation history, feedback, and stats.

## Why this shape

One object wires every swappable component once at startup, so a request does not
reload models or reopen stores. The API holds one process-wide instance and only
translates HTTP; scripts build the same object directly. It exposes two high-level
movements (`ingest_documents`, `ask`) plus retrieval-only, history, feedback, and
stats facades.

## Shape

- Constructor builds config-driven components: cleaner, chunker, embedder, vector store, BM25 index, optional reranker/query expander, LLM client (missing client is logged, not fatal), conversation store, feedback store; BM25 is rebuilt from the vector store. Citations: `src/pipeline.py:37-102`
- `ingest_documents` cleans each raw document, chunks it, embeds chunk texts, creates deterministic chunk ids `{source_id}-{chunk_index}-{sha1[:12]}`, upserts vectors, and refreshes BM25. Citations: `src/pipeline.py:104-137`
- `ask` loads history, condenses a follow-up into a standalone search query via the LLM, runs hybrid retrieval, builds the prompt, calls the LLM with system + history, saves the turn, and returns answer/sources/retrieval info. Citations: `src/pipeline.py:258-353`, `src/pipeline.py:359-382`
- Other surfaces: `retrieve` (no LLM/persistence), `check_question` (keyword probe), `list_documents` / `delete_document`, conversation facade methods, `submit_feedback`, `clear_session`, `stats`. Citations: `src/pipeline.py:150-256`, `src/pipeline.py:384-427`
- `delete_document` matches by basename of `source_file`, `url`, `source`, or `source_type` and deletes matching chunks, then refreshes BM25. Citations: `src/pipeline.py:183-206`

## Connected to

- **owns:** runtime agent instances (cleaner, chunker, embedder, vectorstore, BM25, retriever, LLM client, conversation/feedback stores) and the orchestration methods.
- **owned-by:** [FastAPI app](../interface/fastapi-app.md) (singleton created on startup), [scripts/entrypoints](entrypoints.md).
- **joins:** [Config](config.md), [document loaders](../ingestion/document-loaders.md), [text cleaning](../ingestion/text-cleaning.md), [chunking](../ingestion/chunking.md), [embeddings](../retrieval/embeddings.md), [vector store](../retrieval/vector-store.md), [BM25 index](../retrieval/bm25-index.md), [hybrid retriever](../retrieval/hybrid-retriever.md), [LLM clients](../generation/llm-clients.md), [prompts](../generation/prompts.md), [conversation store](../storage/conversation-store.md), [feedback store](../storage/feedback-store.md).
- **looks-like-but-is-not:** `retrieve` is the no-LLM/no-save path, not `ask`; `check_question` only measures keyword overlap and never answers.

## If you change this

- **Hits:** every endpoint in `api/main.py`, `scripts/demo.py`, `scripts/ingest_sample_data.py`, how history is loaded/saved, source payload and response keys, BM25 rebuild behavior, and how documents are grouped/deleted.
- **Does not hit:** FastAPI request validation (unless response keys change), static dashboard code directly (it speaks HTTP), retrieval ranking internals, chunker internals, or the SQLite schema itself.

## Surfaces

| Surface | Role |
|---|---|
| `api/main.py` | reads/writes via all routes (singleton created at startup) |
| `scripts/demo.py`, `scripts/ingest_sample_data.py` | calls ingest, ask, retrieve, feedback directly |
| Dashboard (`api/static/app.js`) | indirect: through the API only |

## See

- Source: `src/pipeline.py`
- As-built guide: [docs/architecture.md](../../../docs/architecture.md)
