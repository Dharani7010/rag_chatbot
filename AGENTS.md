# RAG System — agent entry

A local-first RAG chatbot: a FastAPI server + chat dashboard that ingests
documents, retrieves passages with hybrid dense + BM25 search, reranks them,
and generates cited answers with a configurable LLM (Gemini by default).

## Where things live

| Folder / file | What it holds |
|---|---|
| `map/` | ICM system map: object cards (nouns), process cards (verbs), change-impact index |
| `docs/` | as-built architecture guide + diagram |
| `api/` | FastAPI app, request/response schemas, static dashboard |
| `src/` | runtime modules: ingestion, processing, embeddings, vectorstore, retrieval, generation, conversations, feedback, evaluation |
| `config/` | `default.yaml` (all tunables) + loader; secrets come from `.env` |
| `data/`, `scripts/`, `tests/`, `docker/` | sample FAQ, manual scripts, unit tests, container setup |
| `storage/` | runtime data (Chroma, SQLite, feedback JSONL) — gitignored |

## Route by task

| If you need to... | Go to | Stop at |
|---|---|---|
| run or set up the app | [README.md](README.md) | quick start |
| understand the system quickly | [docs/architecture.md](docs/architecture.md) | the two runtime paths |
| find a module, type, or config surface | [map/AGENTS.md](map/AGENTS.md) → objects | the card's `See` source |
| see what runs end to end | [map/processes/CONTEXT.md](map/processes/CONTEXT.md) | one process card |
| change something and know what else moves | [map/effects/CONTEXT.md](map/effects/CONTEXT.md) | the listed cards |
| tune models, chunking, retrieval, storage | [config/default.yaml](config/default.yaml) + [config card](map/objects/core/config.md) | the config section |
| run tests or scripts | [entrypoints card](map/objects/core/entrypoints.md) | the command in the card |
| rebuild indexes or check map links | [map/AGENTS.md](map/AGENTS.md) | `index.py` / `links.py` pass |

## Rules of the map

- The source tree is the source of truth; cards cite it with `path:line`.
- Do not treat `ghost` entries as implemented; see [map/CONTEXT.md](map/CONTEXT.md).
- After adding or changing a card, run `python -I map/_tools/index.py map/objects/<cluster>`.
- Check links with `python -I map/_tools/links.py . --skip venv --skip storage`.
