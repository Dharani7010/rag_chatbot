# Effects — what a change hits

One job: route a planned change to the cards to open before editing. This index
does not copy waterfalls; it points at the cards that own them.

## Inputs

- Working cards: `map/objects/` and `map/processes/` (source of truth for each waterfall)
- Reference (every run): `map/_meta/schema.md`

Do NOT load: every card; open only the cards in the matching row, then their `See` source.

## Process

1. Find the row matching what you are changing.
2. Open the listed object and process cards; read their `If you change this` and `Steps`.
3. Read the cited source files before editing.
4. If a change adds, removes, or rewires a waterfall, update the affected card first, then this row.

## Outputs

- A short list of cards and process steps to read before editing.

## Check

Every card and process named below exists and its `If you change this` covers the
named change; `python -I map/_tools/links.py . --skip venv --skip storage` passes.

## Change routes

| If you are changing... | Open these cards | Then also check |
|---|---|---|
| LLM provider, model, key, temperature | [config](../objects/core/config.md), [llm-clients](../objects/generation/llm-clients.md), [prompts](../objects/generation/prompts.md) | [ask-question](../processes/ask-question.md), `config/default.yaml` `generation.*`, `.env` key named by `*_api_key_env` |
| Embedding provider or model | [embeddings](../objects/retrieval/embeddings.md), [vector-store](../objects/retrieval/vector-store.md), [rag-pipeline](../objects/core/rag-pipeline.md) | re-ingest every document: stored vectors and collection dimension depend on the embedder; [ingest-documents](../processes/ingest-documents.md) |
| Chunking or text cleaning | [chunking](../objects/ingestion/chunking.md), [text-cleaning](../objects/ingestion/text-cleaning.md), [rag-pipeline](../objects/core/rag-pipeline.md) | [ingest-documents](../processes/ingest-documents.md); old chunks are not rewritten in place, so re-ingest the source files |
| Dense/sparse weights, candidate pool, top-k | [hybrid-retriever](../objects/retrieval/hybrid-retriever.md), [bm25-index](../objects/retrieval/bm25-index.md), [config](../objects/core/config.md) | [ask-question](../processes/ask-question.md), [retrieve-passages](../processes/retrieve-passages.md) |
| Reranker or query expansion | [reranker](../objects/retrieval/reranker.md), [query-expansion-and-relevance](../objects/retrieval/query-expansion-and-relevance.md), [hybrid-retriever](../objects/retrieval/hybrid-retriever.md) | [ask-question](../processes/ask-question.md), `retrieval.use_reranker`, `retrieval.query_expansion.*` |
| API routes, request/response schemas, auth | [fastapi-app](../objects/interface/fastapi-app.md), [api-schemas](../objects/interface/api-schemas.md), [dashboard](../objects/interface/dashboard.md) | `api/static/app.js` fetch paths, `api/main.py` route handlers, `src/auth.py` |
| Dashboard HTML/CSS/JS | [dashboard](../objects/interface/dashboard.md), [fastapi-app](../objects/interface/fastapi-app.md) | `api/static/*`; API contract stays in `api/schemas.py` |
| Chat history, session ids, delete behavior | [conversation-store](../objects/storage/conversation-store.md), [rag-pipeline](../objects/core/rag-pipeline.md), [fastapi-app](../objects/interface/fastapi-app.md), [dashboard](../objects/interface/dashboard.md) | [ask-question](../processes/ask-question.md), [manage-chat-history](../processes/manage-chat-history.md); `storage/conversations.db` |
| Feedback logging or labels | [feedback-store](../objects/storage/feedback-store.md), [fastapi-app](../objects/interface/fastapi-app.md), [evaluation](../objects/generation/evaluation.md) | `storage/feedback.jsonl`; `POST /query/feedback`; finetune `--feedback` |
| Document sources / loaders | [document-loaders](../objects/ingestion/document-loaders.md), [fastapi-app](../objects/interface/fastapi-app.md) | [ingest-documents](../processes/ingest-documents.md); uploader suffix handling in `api/main.py`; `ingestion.sources.*` |
| Vector store backend or persistence | [vector-store](../objects/retrieval/vector-store.md), [rag-pipeline](../objects/core/rag-pipeline.md), [config](../objects/core/config.md) | `vectorstore.provider`; Pinecone/Weaviate are ghosts, not stubs; re-ingest on backend swap |
| Storage paths or runtime data | [config](../objects/core/config.md), [vector-store](../objects/retrieval/vector-store.md), [conversation-store](../objects/storage/conversation-store.md), [feedback-store](../objects/storage/feedback-store.md) | `docker/docker-compose.yml` mounts `rag-storage` at `/app/storage` |
| Tests, demo scripts, Docker launch | [entrypoints](../objects/core/entrypoints.md) | `tests/`, `scripts/`, `docker/`, `run.py` |

## Outside the tree

No external scripts, scheduled jobs, or agent configs pointing into this repo are
known as of 2026-12-22. If one appears, record it on the card it lands on and add
it here; this map only sees referrers inside the repo.
