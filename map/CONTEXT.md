# RAG System — how to walk the map

One job: tell a cold reader which way to walk the map and which words mean the same thing.

## Inputs

- Reference (every run): `map/_meta/schema.md`
- Reference (every run): `map/objects/CONTEXT.md`
- Source of truth: `src/`, `api/`, `config/`, `scripts/`, `tests/`, `docker/`, `run.py`, `README.md`

Do NOT load: every object card at once, `venv/`, `storage/`, or generated runtime logs.

## Process

1. Read [AGENTS.md](AGENTS.md) for routing; open the index of the cluster you need, then one card.
2. If you are about to change code, open [effects/CONTEXT.md](effects/CONTEXT.md) first and follow only the rows that match your change.
3. Read the card's `See` source before editing; if a card and source disagree, source wins and the card is updated.
4. After adding a card or changing a waterfall, regenerate that cluster's index:
   `python -I map/_tools/index.py map/objects/<cluster>`.
5. Check the map with `python -I map/_tools/links.py . --skip venv --skip storage`.

## Outputs

- `map/objects/<cluster>/*.md` plus generated `_index.md` files; process cards; effects index.

## Check

`links.py` reports 0 broken links/inputs and generated indexes list every card; a
cold reader reaches a card's cited source in two hops from [AGENTS.md](AGENTS.md).

## Universes

| Universe | Meaning | In this repo |
|---|---|---|
| live | in force; implement and cite against it | runtime code, config, scripts, tests, docs |
| leftover | still present, no longer the main path; touch only if that path is in scope | `src/generation/memory.py` (`ConversationMemory`; no importers; SQLite `ConversationStore` owns chat history) |
| ghost | named or filed, not wired; do not implement against it | Pinecone and Weaviate vector stores: config keys exist but `build_vectorstore` raises `NotImplementedError` and no adapter files exist |

## Name collisions (product word = code home)

| Product word | Code home | Not to be confused with |
|---|---|---|
| chat history / memory | SQLite `ConversationStore` in `src/conversations/store.py` | `ConversationMemory` in `src/generation/memory.py` (leftover) |
| knowledge base / index | ChromaDB collection `rag_documents` under `storage/chroma/` | the `data/` folder (only sample CSV) or the in-memory BM25 index |
| retrieval | `HybridRetriever` (dense + BM25 + rerank + optional expansion) | `vectorstore.query` alone (only the dense leg) |
| answer generation | `RAGPipeline.ask` → `LLMClient.complete` (Gemini default) | query expansion and follow-up rewrite LLM calls |
| conversation / session | `session_id` (also conversation id), UUID hex, stored in `storage/conversations.db` | browser `localStorage` (only remembers the open id and UI prefs) |

## External consumers

None known as of 2026-12-22 (owner approved the audit and reported none). If an
outside script, scheduled job, or agent config later points into this repo, record
it on the object card it lands on and in [effects/CONTEXT.md](effects/CONTEXT.md).
