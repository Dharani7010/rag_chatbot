---
type: object
cluster: ingestion
universe: live
status: verified
entity: src/processing/chunking.py
description: Chunk model and fixed, sentence, and recursive chunking strategies selected by config.
verified: 2026-12-22
revision: main @ 6271ec3 + working tree
---

# Chunking

`src/processing/chunking.py` defines the `Chunk` dataclass, a `BaseChunker`, three splitting strategies (`fixed`, `sentence`, `recursive`), and a `get_chunker` factory.

## Why this shape

Whole documents are too large and noisy to embed or fit in prompt context, so
they are split into overlapping pieces. The strategy is swappable from config,
while the base class enforces shared invariants (overlap smaller than size,
minimum chunk length, index/character-count metadata) and unit tests pin the
behaviors.

## Shape

- `Chunk(text, chunk_index, metadata)`. Citations: `src/processing/chunking.py:20-24`
- `BaseChunker`: validates `chunk_overlap < chunk_size`; `chunk()` filters pieces shorter than `min_chunk_chars`, copies base metadata, adds `chunk_index` and `chunk_char_count`. Citations: `src/processing/chunking.py:27-45`
- `FixedSizeChunker`: sliding character window with step `chunk_size - chunk_overlap`. Citations: `src/processing/chunking.py:48-55`
- `SentenceChunker`: packs whole sentences up to `chunk_size`, carrying trailing sentences up to `chunk_overlap` into the next chunk. Citations: `src/processing/chunking.py:58-89`
- `RecursiveChunker`: splits paragraphs, then sentences, then words when a unit exceeds the budget, recombines to `chunk_size`, and starts the next chunk with a character tail overlap. Citations: `src/processing/chunking.py:92-143`
- `get_chunker(strategy, chunk_size, chunk_overlap, min_chunk_chars)`: maps `fixed`/`recursive`/`sentence`, raises `ValueError` otherwise. Citations: `src/processing/chunking.py:146-157`
- Pipeline builds the chunker from `ingestion.chunking.*` (default recursive, 800 chars, 120 overlap, min 20) and passes cleaned text plus base metadata. Citations: `src/pipeline.py:48-53`, `config/default.yaml:12-22`
- Tests: 6 tests cover size/overlap, sentence boundaries, recursive output, factory, unknown strategy, overlap validation. Citations: `tests/test_chunking.py:19-63`

## Connected to

- **owns:** text splitting boundaries and chunk metadata fields `chunk_index` / `chunk_char_count`.
- **owned-by:** [RAGPipeline](../core/rag-pipeline.md) constructs and calls it; tested by [entrypoints](../core/entrypoints.md).
- **joins:** [text cleaning](text-cleaning.md) (upstream), [embeddings](../retrieval/embeddings.md) (downstream), [vector store](../retrieval/vector-store.md) (stores chunk text/embedding/metadata), [ingest-documents process](../../processes/ingest-documents.md).
- **looks-like-but-is-not:** the pipeline's deterministic chunk id (hash logic lives in `RAGPipeline.ingest_documents`, not in the chunker); vector splitting.

## If you change this

- **Hits:** chunk boundaries/counts change embeddings, chunk ids (hash includes chunk index and text), stored documents, and BM25 contents; tests in `tests/test_chunking.py`; existing indexed documents keep old chunks until re-ingested.
- **Does not hit:** retrieval fusion weights, query-side logic, LLM prompts directly (only the passages retrieved), or chat history.

## Surfaces

| Surface | Role |
|---|---|
| `RAGPipeline.ingest_documents` | calls `chunk()` per cleaned document |
| `config/default.yaml` (`ingestion.chunking`) | chooses strategy and sizes |
| `tests/test_chunking.py` | verifies strategy invariants |

## See

- Source: `src/processing/chunking.py`
