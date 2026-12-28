---
type: object
cluster: interface
universe: live
status: verified
entity: api/main.py
description: FastAPI app exposing document, query, conversation, config, and dashboard routes.
verified: 2026-12-22
revision: main @ 6271ec3 + working tree
---

# FastAPI app (api/main.py)

`api/main.py` is the HTTP transport layer: it validates bodies with Pydantic schemas, checks the optional API key, calls one startup-created `RAGPipeline`, and serves the static dashboard.

## Why this shape

Routes stay thin and delegate every operation to the pipeline singleton. Startup
creates the pipeline once (loading models and stores); per-request work is
validation, parameter mapping, and HTTP error codes. The dashboard HTML and
assets are mounted as static files from the same folder, so no separate web
server is needed.

## Shape

- App setup: title/version, shared `Config` singleton, CSV loader helper, CORS middleware, `/static` mount, startup-created `_pipeline`, `get_pipeline()` 503 guard. Citations: `api/main.py:63-98`
- Documents: `POST /documents/upload` (`.csv/.json/.pdf/.txt/.md`, size cap, temp file, original filename stored as `source_file`), `GET/DELETE /documents`, `POST /documents/ingest-text`, `POST /documents/ingest-sample` (replaces prior sample chunks), `POST /documents/ingest-web`. Citations: `api/main.py:111-205`
- Query: `POST /query/ask` (maps `ValueError`→400, `RuntimeError`→503), `/query/check`, `/query/retrieve`, `/query/feedback`, `DELETE /query/session/{id}`. Citations: `api/main.py:210-268`
- Conversations: `GET /conversations`, `GET /conversations/{id}`, `DELETE /conversations/{id}`, `DELETE /conversations`. Citations: `api/main.py:273-300`
- Dashboard and config: `GET /` and `/dashboard` return static `index.html`; `GET /config` redacts `*_env` values; `PATCH /config` updates four runtime-tunable fields. Citations: `api/main.py:305-345`
- Auth: all endpoints except `/health`, `/`, `/dashboard` (and FastAPI docs) depend on `verify_api_key`, which enforces `X-API-Key` only when the configured env var is set. Citations: `src/auth.py:15-28`, `api/main.py:103-106`

## Connected to

- **owns:** HTTP route contract and pipeline singleton lifecycle.
- **owned-by:** `run.py`, Dockerfile, dashboard (clients).
- **joins:** [api-schemas](api-schemas.md), [dashboard](dashboard.md), [RAGPipeline](../core/rag-pipeline.md), [config](../core/config.md), [document loaders](../ingestion/document-loaders.md) (CSV/JSON/PDF/Web), [conversation store](../storage/conversation-store.md), [feedback store](../storage/feedback-store.md).
- **looks-like-but-is-not:** the pipeline itself (routes do not implement RAG logic); `/dashboard` is the custom static UI, not FastAPI's `/docs`.

## If you change this

- **Hits:** dashboard fetch calls in `api/static/app.js` when paths or bodies change; README API examples; the pipeline methods called by routes; allowed upload types and sample-CSV path (`data/sample/sample_faq.csv`).
- **Does not hit:** retrieval, prompting, or storage internals unless the route starts passing different parameters; `api/static` asset contents (except `_DASHBOARD_HTML`/static mount paths).

## Surfaces

| Surface | Role |
|---|---|
| Dashboard (`api/static/app.js`) | calls nearly every route via `fetch` |
| External HTTP clients / curl | call API endpoints |
| FastAPI `/docs` | generated schema UI |
| `run.py` / Docker | launch `api.main:app` |

## See

- Source: `api/main.py`
