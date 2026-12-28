---
type: process
status: verified
description: Turn uploaded, pasted, sample, or web sources into stored vectors and a refreshed BM25 index.
consumes: [../objects/interface/fastapi-app.md, ../objects/ingestion/document-loaders.md, ../objects/ingestion/text-cleaning.md, ../objects/ingestion/chunking.md, ../objects/retrieval/embeddings.md, ../objects/retrieval/vector-store.md, ../objects/retrieval/bm25-index.md, ../objects/core/config.md]
produces: [../objects/retrieval/vector-store.md, ../objects/retrieval/bm25-index.md]
verified: 2026-12-22
revision: main @ 6271ec3 + working tree
---

# Ingest documents

This movement turns a source (file, pasted text, bundled sample, or web URL) into cleaned chunks, embeddings saved in the vector store, and an in-memory BM25 index refreshed from the store.

## Input → Movement → Output

**Input:** an uploaded CSV/JSON/PDF/TXT/MD file, pasted documents, the bundled sample FAQ, or a list of URLs arrive at a document route in `api/main.py`. **Movement:** a loader yields `RawDocument`s, `RAGPipeline.ingest_documents` cleans, metadata-merges, chunks, and embeds each document, then upserts vector records and rebuilds BM25 from all stored chunks. **Output:** persisted vectors/texts/metadata in the vector store, a rebuilt BM25 index, and an `IngestResponse` count summary.

## Why this shape

Loading is separated by source format, but everything converges on one `RawDocument` contract and one `ingest_documents` pipeline so chunking, ids, and metadata stay identical for every source. BM25 is rebuilt from `vectorstore.get_all_texts()` instead of being persisted separately, which keeps the sparse index in sync after ingest and delete at the cost of an in-memory-only index per process.

## Steps

1. A route receives the source: `POST /documents/upload` reads the file under the `server.max_upload_mb` cap, writes a temp file, chooses a loader by suffix, and overwrites `source_file` with the original filename (`api/main.py:111-146`); `POST /documents/ingest-text` wraps request documents as `RawDocument`s (`api/main.py:164-169`).
2. `POST /documents/ingest-sample` deletes existing chunks whose `source_file` is the bundled sample path before loading `data/sample/sample_faq.csv`, so repeated clicks replace rather than duplicate (`api/main.py:176-193`); `POST /documents/ingest-web` runs `WebLoader` and drops empty documents (`api/main.py:196-205`).
3. Each loader yields `RawDocument`s with source metadata (`src/ingestion/base.py:9-27`; CSV/JSON/PDF/Web/Postgres/Mongo loaders in `src/ingestion/*_loader.py`).
4. `RAGPipeline.ingest_documents` iterates raw documents, cleans text, skips empty results, merges loader metadata with basic stats, adds `parent_source_id`, and chunks the cleaned text (`src/pipeline.py:104-120`).
5. Chunk texts are embedded in one `embedder.embed(texts)` call per document (`src/pipeline.py:121-122`).
6. Each chunk gets a deterministic id from `source_id`, `chunk_index`, and a SHA-1 of the chunk text, then becomes a `VectorRecord` (`src/pipeline.py:124-127`).
7. All records are upserted into the configured vector store in one batch, then `_refresh_bm25_index` loads all stored chunks and rebuilds BM25 and corpus tokens (`src/pipeline.py:129-130`, `src/pipeline.py:139-148`).
8. The pipeline returns `source_documents`, `chunks_indexed`, and `total_chunks_in_store`, wrapped as `IngestResponse` (`src/pipeline.py:132-137`, `api/schemas.py:108-112`).

## If you change this

- **Hits:** adding a source type changes the loader contract, route suffix handling, and metadata keys used by listing/deletion; changing chunking or cleaning changes chunk ids and stored records, so existing documents must be re-ingested; changing embedding model/dimension requires clearing or recreating the vector collection.
- **Does not hit:** query-side retrieval weights, prompts, LLM clients, SQLite chat history, or feedback JSONL.

## Surfaces

| Surface | Role |
|---|---|
| Dashboard upload/sample buttons | trigger upload or sample ingest routes |
| API clients | call `/documents/upload`, `/documents/ingest-text`, `/documents/ingest-sample`, `/documents/ingest-web` |
| `scripts/ingest_sample_data.py`, `scripts/demo.py` | call `CSVLoader` + `pipeline.ingest_documents` directly |
| Vector store disk directory | holds the resulting chunks and embeddings |

## See

- Objects: [FastAPI app](../objects/interface/fastapi-app.md), [document loaders](../objects/ingestion/document-loaders.md), [text cleaning](../objects/ingestion/text-cleaning.md), [chunking](../objects/ingestion/chunking.md), [embeddings](../objects/retrieval/embeddings.md), [vector store](../objects/retrieval/vector-store.md), [BM25 index](../objects/retrieval/bm25-index.md), [RAGPipeline](../objects/core/rag-pipeline.md)
- Source: `src/pipeline.py`, `api/main.py`
