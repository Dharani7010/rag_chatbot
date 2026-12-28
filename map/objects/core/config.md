---
type: object
cluster: core
universe: live
status: verified
entity: config/default.yaml
description: YAML tunables plus the Config loader that resolves dotted keys and env-var secrets.
verified: 2026-12-22
revision: main @ 6271ec3 + working tree
---

# Config (config/default.yaml + loader)

`config/default.yaml` is the single home for all tunables; `Config` in `config/config_loader.py` reads it, supports dotted get/set and env-var secret resolution, and is shared as a singleton.

## Why this shape

Model/provider/backend/chunking/retrieval/storage choices should change without
touching code. Secrets stay in environment variables: YAML holds an `*_env` field
name, and `resolve_secret` looks up the actual value at access time. A singleton
means the API, auth, and pipeline read the same object, and `PATCH /config` can
mutate a small tunable subset at runtime.

## Shape

- `load_dotenv` reads project-root `.env` at import; `Config.load` opens `CONFIG_PATH` or `config/default.yaml`; `get`/`set` walk dotted keys; `resolve_secret` maps an `*_env` field to `os.environ`; `as_dict` deep-copies. Citations: `config/config_loader.py:21-74`
- Process-wide singleton `get_config(reload=False)` under a lock. Citations: `config/config_loader.py:80-90`
- YAML sections: `app`, `ingestion` (chunking/preprocessing/sources), `embeddings`, `vectorstore`, `retrieval` (weights, reranker, expansion), `generation` (providers, memory, citation), `conversations`, `evaluation`, `feedback`, `server`. Citations: `config/default.yaml:7-144`
- Defaults currently active: sentence-transformers `all-MiniLM-L6-v2`; Chroma `./storage/chroma`; hybrid weights 0.6/0.4, pool 25, top 5; Gemini `gemini-3.5-flash-lite`; SQLite `./storage/conversations.db`; feedback `./storage/feedback.jsonl`. Citations: `config/default.yaml:51-128`
- `PATCH /config` updates only `retrieval.top_k`, dense/sparse weights (mutating live retriever), and LLM temperature when the provider has the attribute. Citations: `api/main.py:321-337`
- Ghost keys: `vectorstore.pinecone.*` and `vectorstore.weaviate.*` exist in config but no adapters exist; factory raises. Citations: `config/default.yaml:71-78`, `src/vectorstore/factory.py:36-48`

## Connected to

- **owns:** all tunable defaults and env-var name indirection.
- **owned-by:** repo root; edited by humans, read by runtime.
- **joins:** [RAGPipeline](rag-pipeline.md) (reads every section at init), [FastAPI app](../interface/fastapi-app.md) (singleton + `GET/PATCH /config`), auth (`src/auth.py`), scripts.
- **looks-like-but-is-not:** `.env` holds secret values only; [prompts.md](../generation/prompts.md) holds answer rules in code, not config; `ConfigUpdateRequest` only allows four runtime knobs.

## If you change this

- **Hits:** startup construction in `RAGPipeline`, provider/backend selection, storage paths, API `/config` output and patchable fields, auth behavior if `server.api_key_env` changes, Docker config mount (`docker/docker-compose.yml:15`).
- **Does not hit:** already-stored vectors, chats, or feedback already on disk; changing embedding model does not re-embed stored chunks automatically; missing keys fall back to code defaults in each factory, so a deleted key may silently use the factory default.

## Surfaces

| Surface | Role |
|---|---|
| Humans / operators | edit `config/default.yaml` and `.env` |
| `api/main.py` | reads singleton; `GET /config` (secrets redacted), `PATCH /config` |
| `RAGPipeline` and builders | read settings at init |
| `src/auth.py` | reads `server.api_key_env` per request |

## See

- Source: `config/default.yaml`
- Loader: `config/config_loader.py`
