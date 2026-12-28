---
type: process
status: verified
description: Answer one chat turn with history-aware retrieval, an LLM call, saved history, and optional citations.
consumes: [../objects/interface/fastapi-app.md, ../objects/core/rag-pipeline.md, ../objects/retrieval/hybrid-retriever.md, ../objects/retrieval/query-expansion-and-relevance.md, ../objects/generation/prompts.md, ../objects/generation/llm-clients.md, ../objects/generation/evaluation.md, ../objects/storage/conversation-store.md, ../objects/core/config.md]
produces: [../objects/storage/conversation-store.md, ../objects/generation/prompts.md]
verified: 2026-12-22
revision: main @ 6271ec3 + working tree
---

# Ask a question

This movement takes one user message plus optional session id, resolves follow-up context, retrieves and optionally reranks passages, generates a cited answer with the configured LLM, appends the turn to SQLite, and returns the answer with sources and retrieval metadata.

## Input → Movement → Output

**Input:** a `POST /query/ask` body with question, optional `session_id`, `top_k`, `where`, evaluation flag, and retrieval toggles. **Movement:** the pipeline loads recent history, condenses a follow-up into a standalone search query, runs hybrid retrieval (optional query expansion and reranking), builds the numbered-context prompt, calls the LLM with system prompt and history, and optionally computes generation proxies. **Output:** an `AskResponse` with session id, answer, sources, retrieved chunk ids, matched terms, retrieval flags, optional metrics, plus the saved user/assistant turn in SQLite.

## Why this shape

`RAGPipeline.ask` is the only movement that combines retrieval, LLM generation, and persistence, so the API route stays thin and history saving cannot be skipped by one caller. Follow-up condensing exists because short messages like "explain more" would otherwise retrieve on pronouns alone; it is best-effort and falls back to the raw question. A missing LLM client raises before any work, so read-only preview routes still serve while ask fails clearly.

## Steps

1. `POST /query/ask` validates the body against `AskRequest` and calls `pipeline.ask` with all fields; `ValueError` becomes 400 and `RuntimeError` becomes 503 (`api/main.py:210-228`, `api/schemas.py:8-16`).
2. `ask` raises `RuntimeError` if no LLM client is configured and `ValueError` for an empty question; otherwise it reuses or creates a `session_id` (`src/pipeline.py:275-285`).
3. If `generation.memory.enabled` is true, recent turns (default max 6) are loaded from the conversation store; a new message with history is rewritten into a standalone search query through the LLM, falling back to the raw question on error (`src/pipeline.py:286-292`, `src/pipeline.py:355-382`).
4. The retriever runs on the search query with the requested toggles and `top_k` (default `retrieval.top_k`); then relevance helpers extract keywords and matched terms for the response and prompt (`src/pipeline.py:294-305`, `src/retrieval/hybrid_retriever.py:45-91`).
5. `build_rag_prompt` formats up to `generation.citation.max_sources_shown` passages and matched terms; `llm_client.complete` is called with that prompt, `SYSTEM_PROMPT`, and history (`src/pipeline.py:307-311`, `src/generation/prompts.py:31-48`, `src/generation/llm_client.py:12-14`).
6. Sources are built with `build_sources_payload` when `generation.citation.include_sources` is true; if `evaluate` is set, generation proxies are computed and attached (`src/pipeline.py:313-326`, `src/generation/prompts.py:51-64`, `src/evaluation/metrics.py:77-112`).
7. `conversation_store.add_turn` persists the user message and assistant answer, sources JSON, and metrics JSON under `session_id` (`src/pipeline.py:328-334`, `src/conversations/store.py:72-113`).
8. The pipeline returns the result dict including `retrieval` flags from `last_run` and optional `generation_metrics`; the route wraps it in `AskResponse` (`src/pipeline.py:336-353`, `api/schemas.py:27-36`).

## If you change this

- **Hits:** changing response keys breaks `AskResponse`, the dashboard's `sendMessage` handler, and stored source/metrics replay; changing the system prompt or source payload changes every answer and the saved assistant turns; changing history rules changes follow-up retrieval and SQLite reads.
- **Does not hit:** document ingestion, vector store contents, BM25 contents, feedback JSONL, or `POST /query/retrieve` unless the same retriever/prompt functions are edited.

## Surfaces

| Surface | Role |
|---|---|
| Dashboard chat composer | posts questions and renders answer, sources, metrics |
| API clients | call `POST /query/ask` |
| SQLite `storage/conversations.db` | stores each turn |
| LLM provider API | receives prompt, system rules, and history |

## See

- Objects: [FastAPI app](../objects/interface/fastapi-app.md), [RAGPipeline](../objects/core/rag-pipeline.md), [hybrid retriever](../objects/retrieval/hybrid-retriever.md), [query expansion and relevance](../objects/retrieval/query-expansion-and-relevance.md), [prompts](../objects/generation/prompts.md), [LLM clients](../objects/generation/llm-clients.md), [evaluation](../objects/generation/evaluation.md), [conversation store](../objects/storage/conversation-store.md)
- Source: `src/pipeline.py`, `api/main.py`
