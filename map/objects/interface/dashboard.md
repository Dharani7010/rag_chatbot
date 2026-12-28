---
type: object
cluster: interface
universe: live
status: verified
entity: api/static/index.html
description: Static single-page chat dashboard (HTML, vanilla JS, CSS) calling the FastAPI API.
verified: 2026-12-22
revision: main @ 6271ec3 + working tree
---

# Dashboard (api/static)

`api/static/index.html` + `app.js` + `styles.css` form the single-page chat UI: sidebar history, chat bubbles with sources, upload/sample ingestion, knowledge-base modal, and settings.

## Why this shape

Plain static files need no build step or frontend framework; FastAPI serves them
directly. Conversation content lives on the server in SQLite, so the browser only
stores the currently open conversation id and UI preferences in `localStorage`.
Answers are rendered as safe markdown-ish HTML with collapsible source cards and
metrics.

## Shape

- Layout (`index.html`): sidebar new-chat/search/history/clear-all, topbar status/settings, upload + sample buttons, message list, composer with Metrics/Hybrid/Rerank/Query-expansion pills, knowledge-base and settings modals. Citations: `api/static/index.html:32-49`, `api/static/index.html:68-70`, `api/static/index.html:106-120`, `api/static/index.html:139-167`
- API helper and state (`app.js`): `fetch` wrapper adds optional `X-API-Key` from `localStorage`; UI toggles/preferences are read from `localStorage`. Citations: `api/static/app.js:17-22`, `api/static/app.js:31-42`
- History: refresh list from `/conversations`, open a chat via `/conversations/{id}`, delete one via `DELETE /conversations/{id}`, clear all via `DELETE /conversations`; remembers open id in `localStorage`. Citations: `api/static/app.js:286-424`, `api/static/app.js:708`
- Ask: `sendMessage` posts `/query/ask` with question, `session_id`, `top_k`, retrieval toggles, and `evaluate`, then renders the reply and saves the returned `session_id`. Citations: `api/static/app.js:650-708`
- Ingestion and knowledge base: sample button posts `/documents/ingest-sample`, upload posts `/documents/upload`; KB modal lists `/documents` and deletes via `/documents?source=...`. Citations: `api/static/app.js:253-284`, `api/static/app.js:737-810`
- Init: checks `/health`, loads conversations, restores last open conversation from `localStorage`. Citations: `api/static/app.js:922-945`
- Styling lives in `api/static/styles.css` (no build pipeline).

## Connected to

- **owns:** browser-side chat UI and `localStorage` UI state.
- **owned-by:** [FastAPI app](fastapi-app.md) serves these files from `api/static/`.
- **joins:** [api-schemas](api-schemas.md) (JSON field shapes), [conversation store](../storage/conversation-store.md) via API, [RAGPipeline](../core/rag-pipeline.md) via API.
- **looks-like-but-is-not:** chat persistence (the browser does not store messages; SQLite does); feedback capture (no feedback button is wired in `app.js` though `POST /query/feedback` exists).

## If you change this

- **Hits:** what users see and which API endpoints are called; renaming an API field or route in `api/main.py`/`api/schemas.py` requires matching edits here. Changing `localStorage` keys resets saved open-chat/UI prefs.
- **Does not hit:** Python pipeline behavior, retrieval, storage, or tests (there are no frontend tests).

## Surfaces

| Surface | Role |
|---|---|
| Browser user | reads/clicking UI; writes messages and uploads files |
| FastAPI server | serves static files; receives API calls |

## See

- Source: `api/static/index.html`
- Also: `api/static/app.js`, `api/static/styles.css`
