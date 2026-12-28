---
type: object
cluster: interface
universe: live
status: verified
entity: api/schemas.py
description: Pydantic request/response models forming the API contract.
verified: 2026-12-22
revision: main @ 6271ec3 + working tree
---

# API schemas (api/schemas.py)

`api/schemas.py` defines every Pydantic request and response model used by FastAPI, from chat asks to conversation history and config updates.

## Why this shape

A single typed module is the HTTP contract: FastAPI validates incoming bodies
and serializes outgoing responses against it, while `api/main.py` stays free of
field-level code. The models mirror the exact keys the pipeline returns and the
dashboard consumes.

## Shape

- Ask: `AskRequest` (`question`, optional `session_id`, `top_k` 1–50, `where`, `evaluate`, retrieval toggles) and `AskResponse` (`session_id`, answer, sources, chunk ids, matched terms, related flag, retrieval dict, optional metrics). Citations: `api/schemas.py:8-36`
- Sources and chat: `SourceItem` (`index`, `chunk_id`, `score`, `source`, `preview`); `ChatMessage` carries role/content/sources/metrics/created_at. Citations: `api/schemas.py:19-24`, `api/schemas.py:39-44`
- Conversation history: `ConversationSummary`, `ConversationListResponse`, `ConversationDetail`, `ClearConversationsResponse`. Citations: `api/schemas.py:47-68`
- Retrieval preview and check: `RetrieveRequest`, `RetrieveResponse`, `CheckRequest`, `CheckResponse`. Citations: `api/schemas.py:72-99`
- Ingestion and documents: `IngestTextRequest`, `IngestResponse`, `DocumentItem`, `DocumentsResponse`, `DeleteResponse`. Citations: `api/schemas.py:102-129`
- Feedback, health, runtime config: `FeedbackRequest` (rating `up|down`), `HealthResponse`, `ConfigUpdateRequest` (four runtime-tunable fields only). Citations: `api/schemas.py:132-153`

## Connected to

- **owns:** request/response field shapes and validation bounds.
- **owned-by:** [FastAPI app](fastapi-app.md) (imports and declares `response_model=`).
- **joins:** [pipeline](../core/rag-pipeline.md) (returns matching keys), [dashboard](dashboard.md) (reads fields in `app.js`), [prompts](../generation/prompts.md) (`build_sources_payload` builds `SourceItem` shape), [conversation store](../storage/conversation-store.md) (message records).
- **looks-like-but-is-not:** the pipeline's internal dicts (schemas validate/serialize them, but are not the source of retrieval logic); the OpenAPI docs page is generated from these models.

## If you change this

- **Hits:** FastAPI validation errors and response serialization, `api/static/app.js` reads (`data.session_id`, `data.answer`, `data.sources`, conversation fields, metrics), README API examples, and the stored source/metrics payloads when their shape changes.
- **Does not hit:** pipeline behavior or retrieval results if only optional fields or descriptions change; database tables (sources/metrics are stored as JSON strings).

## Surfaces

| Surface | Role |
|---|---|
| FastAPI | validates requests, serializes responses |
| Dashboard JS | reads/writes fields in request and response JSON |
| External API clients | consume the same contract |

## See

- Source: `api/schemas.py`
