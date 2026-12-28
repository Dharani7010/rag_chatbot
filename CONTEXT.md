# RAG System — workspace context

One job of this file: say where to go. The system's details live in source,
in [docs/architecture.md](docs/architecture.md), and in the map cards.

## Runtime paths

| Path | Trigger | Flow | Owner |
|---|---|---|---|
| Ingest (write) | `POST /documents/upload`, `/ingest-sample`, `/ingest-text`, `/ingest-web` | load → clean → chunk → embed → upsert vector store → rebuild BM25 | `src/pipeline.py` |
| Ask (read) | `POST /query/ask` | load history → condense follow-up → hybrid retrieve → rerank → prompt → LLM → save turn | `src/pipeline.py` |
| Retrieve preview | `POST /query/retrieve`, `/query/check` | retrieval or keyword probe, no LLM call, no persistence | `src/pipeline.py` |
| Chat history | `/conversations*`, `DELETE /query/session/{id}` | list / open / delete stored chats in SQLite | `src/conversations/store.py` |

## Where to go

- Agent entry: [AGENTS.md](AGENTS.md)
- Human setup and API guide: [README.md](README.md)
- Explained architecture + diagram: [docs/architecture.md](docs/architecture.md)
- Map entry: [map/AGENTS.md](map/AGENTS.md)
- Change impact: [map/effects/CONTEXT.md](map/effects/CONTEXT.md)
- Object cards (nouns): [map/objects/CONTEXT.md](map/objects/CONTEXT.md)
- Process cards (verbs): [map/processes/CONTEXT.md](map/processes/CONTEXT.md)

## Structure decision

Code folders (`api/`, `src/`, `config/`, ...) keep no per-folder `CONTEXT.md`.
Their contracts live in the system map object cards, which cite source directly.
This follows the ICM System map form: the map never becomes a second spec, and
the files being mapped are not scattered with map files. The map's own folder
contracts and schema are under `map/`.
