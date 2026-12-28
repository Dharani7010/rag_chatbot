---
type: process
status: verified
description: List, open, delete, and clear stored chats in SQLite through the pipeline facade and API routes.
consumes: [../objects/interface/fastapi-app.md, ../objects/core/rag-pipeline.md, ../objects/storage/conversation-store.md, ../objects/interface/dashboard.md]
produces: [../objects/storage/conversation-store.md]
verified: 2026-12-22
revision: main @ 6271ec3 + working tree
---

# Manage chat history

This movement lists previous chats newest-first, opens one with its messages/sources/metrics, deletes a single chat, clears all chats, and lets the dashboard restore the last open session.

## Input → Movement → Output

**Input:** API requests to `/conversations*` and `DELETE /query/session/{session_id}`, or dashboard clicks in the sidebar/clear-all control. **Movement:** the FastAPI routes call thin `RAGPipeline` facade methods that delegate to `ConversationStore` SQLite operations, returning typed responses or 404 when a chat id is absent. **Output:** JSON summaries/details/deletion counts, updated SQLite tables `conversations` and `messages`, and dashboard sidebar updates.

## Why this shape

Chat persistence lives in `ConversationStore`, while routes and the pipeline facade only translate HTTP and ids. The store deletes both conversation rows and their message rows explicitly because SQLite foreign-key cascades are not relied upon, and a process lock serializes writes. The dashboard intentionally stores only the open chat id in `localStorage`, so conversations survive reloads through the server rather than browser storage.

## Steps

1. `GET /conversations` calls `pipeline.list_conversations()` and returns `ConversationListResponse`; the store lists summaries ordered by `updated_at DESC` with message counts (`api/main.py:273-276`, `src/pipeline.py:386-387`, `src/conversations/store.py:134-153`).
2. `GET /conversations/{session_id}` calls `pipeline.get_conversation()`; missing ids return 404, otherwise `ConversationDetail` carries messages with parsed `sources_json` and `metrics_json` (`api/main.py:279-285`, `src/pipeline.py:389-390`, `src/conversations/store.py:155-185`).
3. `DELETE /conversations/{session_id}` deletes the conversation and its messages via `delete_conversation`, returning 404 when no conversation row matched (`api/main.py:288-293`, `src/conversations/store.py:187-191`).
4. `DELETE /conversations` calls `delete_all_conversations` / `delete_all`, which counts conversations, clears both tables, and returns `ClearConversationsResponse` (`api/main.py:296-300`, `src/pipeline.py:395-396`, `src/conversations/store.py:193-198`).
5. `DELETE /query/session/{session_id}` calls `pipeline.clear_session`, which delegates to `delete_conversation` and returns a cleared status (`api/main.py:265-268`, `src/pipeline.py:416-417`).
6. Dashboard `app.js` refreshes the list from `/conversations`, opens chats via `GET /conversations/{id}`, deletes one or all, and restores the stored open id on load (`api/static/app.js:286-424`, `api/static/app.js:922-945`).

## If you change this

- **Hits:** conversation response fields affect `ConversationSummary`, `ConversationDetail`, `ChatMessage`, and dashboard rendering; deletion rules affect follow-up history in `ask` for the deleted session id; changing the storage path leaves old chats behind; changing id/title rules affects sidebar labels and `localStorage` open-chat restore.
- **Does not hit:** vector store, BM25 index, retrieval, LLM generation, feedback JSONL, or prompts.

## Surfaces

| Surface | Role |
|---|---|
| Dashboard sidebar / clear-all | lists, opens, deletes, clears chats via API |
| API clients | call `/conversations*` and `DELETE /query/session/{id}` |
| `RAGPipeline.ask` | reads history and writes turns to the same store |
| SQLite `storage/conversations.db` | persists conversations and messages |

## See

- Objects: [FastAPI app](../objects/interface/fastapi-app.md), [RAGPipeline](../objects/core/rag-pipeline.md), [conversation store](../objects/storage/conversation-store.md), [dashboard](../objects/interface/dashboard.md)
- Source: `src/conversations/store.py`, `src/pipeline.py`, `api/main.py`
