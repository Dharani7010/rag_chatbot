---
type: object
cluster: retrieval
universe: live
status: verified
entity: src/embeddings/embedder.py
description: Embedder protocol with local sentence-transformers and OpenAI backends selected by config.
verified: 2026-12-22
revision: main @ 6271ec3 + working tree
---

# Embeddings (`Embedder`)

`src/embeddings/embedder.py` defines the `Embedder` protocol, a default local `SentenceTransformersEmbedder`, an `OpenAIEmbedder`, and the `build_embedder` factory.

## Why this shape

The vector store and retriever should not care which provider turns text into
vectors. Both backends share `.embed(texts)` / `.embed_query(text)` and expose
`dimension`, which the pipeline passes to the vector store when creating its
collection. The default is local CPU (`all-MiniLM-L6-v2`, 384 dims) so only
generation leaves the machine.

## Shape

- Protocol: `dimension`, `embed(texts) -> List[List[float]]`, `embed_query(text) -> List[float]`. Citations: `src/embeddings/embedder.py:16-23`
- `SentenceTransformersEmbedder`: loads `SentenceTransformer(model_name, device)`, reads dimension, encodes batches with optional L2 normalize, `embed_query` wraps `embed`. Citations: `src/embeddings/embedder.py:26-52`
- `OpenAIEmbedder`: requires `api_key`; uses `embeddings.create`; known dimensions `text-embedding-3-small` 1536 and `text-embedding-3-large` 3072. Citations: `src/embeddings/embedder.py:55-75`
- `build_embedder(config)`: reads `embeddings.provider`; `sentence_transformers` uses model/device/normalize/batch_size from config, `openai` uses api_key env resolution; unknown provider raises. Citations: `src/embeddings/embedder.py:78-95`
- Docs/config: local default config, OpenAI alternative. Citations: `config/default.yaml:51-59`
- Pipeline constructs once and gives `embedder.dimension` to the vector store. Citations: `src/pipeline.py:55-56`

## Connected to

- **owns:** text-to-vector conversion for both documents and queries.
- **owned-by:** none; constructed by [RAGPipeline](../core/rag-pipeline.md) and passed to [hybrid retriever](hybrid-retriever.md) and [vector store](vector-store.md).
- **joins:** [vector store](vector-store.md) (dimension + read path), [BM25 index](bm25-index.md) (separate keyword leg, no embeddings), [ingest-documents process](../../processes/ingest-documents.md), [ask-question process](../../processes/ask-question.md).
- **looks-like-but-is-not:** [LLM clients](../generation/llm-clients.md) (generate text; OpenAI embedder is a separate client), [reranker](reranker.md) (scores pairs, not embeddings).

## If you change this

- **Hits:** provider/model change changes vector dimension/semantics; the vector store collection is created with the embedder dimension, so switching models requires a matching collection and **re-ingesting** every document; query-time `_dense_search` changes too (it calls `embed_query`); startup time/memory.
- **Does not hit:** BM25 keyword index (text-based), existing Chroma vectors until re-ingested, prompts, chat SQLite store.

## Surfaces

| Surface | Role |
|---|---|
| RAGPipeline init | builds embedder and passes dimension to vector store |
| RAGPipeline ingest | embeds chunk texts |
| HybridRetriever `_dense_search` | embeds queries |
| `config/default.yaml` (`embeddings.*`) | chooses provider/model |

## See

- Source: `src/embeddings/embedder.py`
