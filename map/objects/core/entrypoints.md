---
type: object
cluster: core
universe: live
status: verified
entity: run.py
description: Server launchers, Docker setup, manual demo/ingest scripts, and unit tests.
verified: 2026-12-22
revision: main @ 6271ec3 + working tree
---

# Entrypoints (run.py, Docker, scripts, tests)

The repo is started and exercised through `run.py`, Docker files, two manual scripts, and two standalone test files; together they are the operational entry surface.

## Why this shape

The API server, container, demo scripts, and tests each need a stable way in
without mixing that wiring into runtime modules. They are grouped in one card
because each file is thin; splitting them into four cards would add shelves
without adding decisions.

## Shape

- `run.py` starts Uvicorn on `api.main:app` at `127.0.0.1:8000`. Citations: `run.py:14-17`
- Docker: `Dockerfile` installs requirements on `python:3.11-slim`, creates `/app/storage`, health-checks `/health`, and runs Uvicorn on `0.0.0.0:8000`; compose exposes `8000`, mounts `rag-storage` at `/app/storage` and host `../config` at `/app/config`, with optional Qdrant/Ollama services commented out. Citations: `docker/Dockerfile:12-27`, `docker/docker-compose.yml:4-39`
- `scripts/demo.py` builds a pipeline directly, ingests `data/sample/sample_faq.csv`, asks three questions, records feedback, and runs an illustrative retrieval evaluation. Citations: `scripts/demo.py:25-88`
- `scripts/ingest_sample_data.py` builds a pipeline and ingests only the sample CSV. Citations: `scripts/ingest_sample_data.py:20-30`
- Unit tests: `tests/test_chunking.py` has 6 chunker tests; `tests/test_conversations.py` has 4 SQLite conversation-store tests; both are plain `python tests/<file>.py` runners (no pytest dependency). Citations: `tests/test_chunking.py:19-75`, `tests/test_conversations.py:14-85`
- README documents local and Docker startup plus API examples. Citations: `README.md:24-40`, `README.md:108-150`

## Connected to

- **owns:** launch, containerization, manual verification scripts, unit checks.
- **owned-by:** repo root; run by developers.
- **joins:** [FastAPI app](../interface/fastapi-app.md) (`api.main:app`), [RAGPipeline](rag-pipeline.md), [Config](config.md), sample data `data/sample/sample_faq.csv`.
- **looks-like-but-is-not:** the demo script is a manual pipeline exercise, not an automated evaluation suite; the Docker compose service is the API, not a separate database stack.

## If you change this

- **Hits:** changing `api.main:app`, host/port, health path, or config path breaks `run.py`, Dockerfile, compose, and README commands; moving `data/sample/sample_faq.csv` breaks the `ingest-sample` route and both scripts; changing test imports hits `sys.path` setup at the top of each test file.
- **Does not hit:** runtime module behavior; endpoint logic itself; stored vectors/chats (unless a script re-ingests).

## Surfaces

| Surface | Role |
|---|---|
| Developer terminal | runs `run.py`, scripts, tests |
| Docker / Compose | builds image, runs API, mounts storage/config |
| `api/main.py` | imports `data/sample/sample_faq.csv` relative to itself; must stay in sync |

## See

- Source: `run.py`
- Also: `docker/`, `scripts/`, `tests/`
