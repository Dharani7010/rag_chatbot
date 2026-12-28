---
type: object
cluster: retrieval
universe: live
status: verified
entity: src/vectorstore/base.py
description: VectorStore protocol with Chroma default and Qdrant adapters; Pinecone/Weaviate are ghosts.
verified: 2026-12-22
revision: main @ 6271ec3 + working tree
---

# Vector store (`VectorStore`)

`src/vectorstore/` defines the shared vector record types and protocol, the default embedded ChromaDB backend, an optional Qdrant backend, and a factory; Pinecone and Weaviate entries are config ghosts.

## Why this shape

The pipeline and retriever need only five operations (`upsert`, `query`, `delete`,
`count`, `get_all_texts`). Chroma runs embedded and persists to local disk for
default demo-scale use; Qdrant is available when configured. `get_all_texts()`
intentionally exists so the pipeline can rebuild the in-memory BM25 index from
the same source of truth. Pinecone and Weaviate are named in config/README but
not implemented, so the factory fails clearly rather than pretending.

## Shape

- Data types: `VectorRecord(id, text, embedding, metadata)`, `ScoredChunk(id, text, metadata, score)` (score higher is better), and `VectorStore` protocol with `upsert` / `query` / `delete` / `count` / `get_all_texts`. Citations: `src/vectorstore/base.py:8-39`
- `ChromaVectorStore`: `PersistentClient(path)`, `get_or_create_collection` with distance metric; upsert; query converts Chroma distance `d` to `max(0, 1 - d)`; delete; `get_all_texts`; metadata sanitized to str/int/float/bool. Citations: `src/vectorstore/chroma_store.py:14-83`
- `QdrantVectorStore`: creates collection with `embedding_dimension`; maps record ids to UUIDv5; stores `text` + `original_id` + metadata in payload; `query` does **not** apply the `where` filter (signature accepts it but ignores it). Citations: `src/vectorstore/qdrant_store.py:10-77`
- `build_vectorstore(config, embedding_dimension)`: `chroma` and `qdrant` implemented; `pinecone` and `weaviate` raise `NotImplementedError` (ghosts). Citations: `src/vectorstore/factory.py:13-51`
- Config: provider `chroma`, persist `./storage/chroma`, collection `rag_documents`, distance `cosine`; Qdrant and ghost sections exist. Citations: `config/default.yaml:62-78`
- Pipeline uses store for ingestion upserts, BM25 corpus loading, ask/retrieve querying (through retriever), document listing/deletion, and stats. Citations: `src/pipeline.py:56-61`, `src/pipeline.py:129-130`, `src/pipeline.py:139-148`, `src/pipeline.py:184-205`

## Connected to

- **owns:** persisted chunk vectors, texts, and metadata (Chroma disk directory).
- **owned-by:** [RAGPipeline](../core/rag-pipeline.md) builds it.
- **joins:** [embeddings](embeddings.md) (dimension + vectors), [hybrid retriever](hybrid-retriever.md) (dense query leg), [BM25 index](bm25-index.md) (rebuilt from `get_all_texts`), [ingest-documents process](../../processes/ingest-documents.md).
- **looks-like-but-is-not:** BM25 index (in-memory keyword leg); `ConversationStore` (SQLite chat history); the dashboard "knowledge base" modal (just groups `get_all_texts()`).

## If you change this

- **Hits:** protocol changes hit Chroma, Qdrant, factory, `RAGPipeline` (ingest/list/delete/BM25 refresh), and hybrid retriever; Chroma metadata sanitization affects document grouping/deletion/source labels; score normalization affects fusion and displayed source scores; switching backend or embedding dimension requires re-ingestion; Pinecone/Weaviate need new adapter files plus factory cases.
- **Does not hit:** SQLite conversation history, feedback JSONL, LLM prompts, chunker.

## Surfaces

| Surface | Role |
|---|---|
| `RAGPipeline` | builds store; upserts/deletes chunks; lists documents; refreshes BM25 |
| `HybridRetriever` | dense query leg |
| `api/main.py` | indirectly: document list/delete, ask/retrieve sources, stats |
| Disk `storage/chroma/` | Chroma persistence (live data) |

## See

- Source: `src/vectorstore/base.py`
- Also: `src/vectorstore/chroma_store.py`, `qdrant_store.py`, `factory.py`
