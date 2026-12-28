---
type: object
cluster: ingestion
universe: live
status: verified
entity: src/processing/cleaning.py
description: TextCleaner normalization plus lightweight metadata extraction and merge.
verified: 2026-12-22
revision: main @ 6271ec3 + working tree
---

# Text cleaning and metadata

`TextCleaner` normalizes raw text before chunking, while `metadata.py` adds cheap word/character/timestamp stats and merges metadata dictionaries.

## Why this shape

Cleaning before chunking removes HTML tags, control characters, and extra
whitespace so chunk size budgets reflect real content. Stats are dependency-free
and travel with every chunk as metadata, while loader metadata is merged ahead
of text-derived stats so document identity fields survive. Options are flags in
config instead of hard-coded behavior.

## Shape

- `TextCleaner(lowercase=False, strip_html=True, normalize_whitespace=True)`: NFKC normalization, control-char removal, tag replacement with spaces, space collapsing, 3+ newlines replaced by 2, per-line trim, optional lowercase; returns trimmed text. Citations: `src/processing/cleaning.py:13-42`
- `extract_basic_metadata`: returns `char_count`, `word_count`, and UTC ISO `ingested_at` using a simple `\b\w+\b` token count. Citations: `src/processing/metadata.py:11-18`
- `merge_metadata`: later dicts override earlier ones. Citations: `src/processing/metadata.py:21-26`
- Pipeline order: clean raw text; skip if empty; merge loader metadata with basic metadata; add `parent_source_id`; pass base metadata to chunker. Citations: `src/pipeline.py:110-117`
- Config flags live under `ingestion.preprocessing` (lowercase false, strip_html true, normalize_whitespace true, min_chunk_chars 20). Citations: `config/default.yaml:18-22`

## Connected to

- **owns:** text normalization before chunking and basic metadata stats.
- **owned-by:** [RAGPipeline](../core/rag-pipeline.md) constructs and calls both during ingestion.
- **joins:** [document loaders](document-loaders.md) (provide raw text + metadata), [chunking](chunking.md) (receives cleaned text + merged base metadata), [ingest-documents process](../../processes/ingest-documents.md).
- **looks-like-but-is-not:** `WebLoader` also strips HTML for web sources, but `TextCleaner` runs for every source and controls final text normalization.

## If you change this

- **Hits:** chunk text and therefore chunk ids (`sha1(source_id:chunk_index:text)` in `src/pipeline.py:125`), embeddings, stored Chroma documents, and BM25 corpus; already-indexed documents must be deleted/re-ingested to pick changes up. Renaming/removing metadata keys affects chunk metadata and any filter or display that reads them.
- **Does not hit:** existing stored chunks until re-ingested; query-side text handling; SQLite chat history.

## Surfaces

| Surface | Role |
|---|---|
| RAGPipeline `ingest_documents` | calls cleaner + metadata helpers on every ingested doc |
| `config/default.yaml` | selects cleaner flags |

## See

- Source: `src/processing/cleaning.py`
- Also: `src/processing/metadata.py`
