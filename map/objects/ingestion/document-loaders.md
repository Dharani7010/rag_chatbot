---
type: object
cluster: ingestion
universe: live
status: verified
entity: src/ingestion/base.py
description: RawDocument contract and source loaders for CSV, JSON, PDF, web, Postgres, and MongoDB.
verified: 2026-12-22
revision: main @ 6271ec3 + working tree
---

# Document loaders

`src/ingestion/` defines `RawDocument` / `DocumentLoader` and six loaders that turn files, URLs, or databases into raw documents with metadata for the pipeline.

## Why this shape

Source parsing is isolated from cleaning and chunking: each loader yields
`RawDocument(text, metadata, source_id)` and the pipeline treats every source the
same afterward. CSV/JSON/PDF/web loaders are wired into the API; Postgres and
MongoDB loaders are implemented for direct/script use but have no route and are
disabled by default. Metadata keys (`source_file`, `url`, `source_type`) are what
later let `list_documents`, `delete_document`, and the sources panel identify a
chunk's origin.

## Shape

- Contract: `RawDocument` dataclass (`text`, `metadata`, `source_id` defaulting to `sha1(text)[:16]`); `DocumentLoader` protocol requires `load(**kwargs) -> Iterable[RawDocument]`. Citations: `src/ingestion/base.py:9-27`
- `CSVLoader`: one document per row; `text_columns` joins selected columns (falls back to all columns if none exist); remaining columns become metadata plus `source_type=csv`, `source_file`, `row_index`. Citations: `src/ingestion/csv_loader.py:11-40`
- `JSONLoader`: accepts a list or single object; `_flatten_text` walks nested dict/list and can restrict fields; metadata includes `record_index` and `original_id`. Citations: `src/ingestion/json_loader.py:11-53`
- `PDFLoader`: one document per non-empty page via `pypdf`; metadata has `document_title`, `page_number`, `total_pages`, `source_file`. Citations: `src/ingestion/pdf_loader.py:10-36`
- `WebLoader`: fetches each URL; JSON responses kept raw, HTML extracted with BeautifulSoup (strips script/style/nav/footer/header, falls back to raw HTML); unreachable URL yields an empty document with error metadata instead of aborting. Citations: `src/ingestion/web_loader.py:9-52`
- `PostgresLoader`: `psycopg2` query with selected text/id columns (`source_type=postgres`). Citations: `src/ingestion/postgres_loader.py:9-45`
- `MongoDBLoader`: `pymongo` collection cursor with `_flatten_text` and optional id field (`source_type=mongodb`). Citations: `src/ingestion/mongodb_loader.py:10-43`
- API wiring: upload accepts `.csv/.json/.pdf/.txt/.md` (TXT/MD read directly into `RawDocument`, original filename overwrites `source_file` for all); upload/ingest-sample/ingest-web construct loaders; sample file is `data/sample/sample_faq.csv`. Citations: `api/main.py:72-73`, `api/main.py:125-143`, `api/main.py:164-205`

## Connected to

- **owns:** source-specific extraction and initial metadata.
- **owned-by:** [FastAPI app](../interface/fastapi-app.md) (constructs CSV/JSON/PDF/Web loaders), [RAGPipeline](../core/rag-pipeline.md) consumes `RawDocument`s.
- **joins:** [text-cleaning](text-cleaning.md), [chunking](chunking.md), [ingest-documents process](../../processes/ingest-documents.md), [config](../core/config.md) (`ingestion.sources.*`).
- **looks-like-but-is-not:** the processing layer (chunking/cleaning happens later in the pipeline); `PostgresLoader`/`MongoDBLoader` are not wired into the API yet even though config sections exist.

## If you change this

- **Hits:** adding/changing metadata keys (`source_file`, `url`, `source_type`, `source`) affects `list_documents`, `delete_document`, the sources payload, and `ingest-sample` duplicate cleanup; changing `RawDocument` fields changes every loader and pipeline ingestion.
- **Does not hit:** embeddings/retrieval/LLM unless metadata filters (`where`) depend on changed keys; chat history store.

## Surfaces

| Surface | Role |
|---|---|
| `api/main.py` upload / web / sample routes | invoke loaders |
| `scripts/demo.py`, `scripts/ingest_sample_data.py` | invoke `CSVLoader` directly |
| RAGPipeline | consumes yielded documents |

## See

- Source: `src/ingestion/base.py`
- Also: `src/ingestion/csv_loader.py`, `json_loader.py`, `pdf_loader.py`, `web_loader.py`, `postgres_loader.py`, `mongodb_loader.py`
