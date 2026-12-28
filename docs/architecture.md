# RAG System — Architecture Explained Simply

![RAG system architecture diagram](architecture-diagram.png)

> **In one sentence:** it is a chat app that reads your documents, finds the
> most relevant passages for each question, and lets an LLM (Gemini by default)
> write a natural-language answer with citations.

**Everyday analogy — think of a library:**

| Part of the system | Library analogy |
|---|---|
| Ingestion | A librarian receives your books, cleans them, cuts them into pages, and writes index cards |
| Embeddings + vector store | The index cards arranged by *meaning* (similar topics sit together) |
| BM25 index | A second index arranged by *exact words* |
| Hybrid retrieval + reranker | The librarian pulls the best candidate pages, then re-reads them and picks the top few |
| Generation | A research assistant reads those pages and writes the answer for you |
| Chat history | A notebook that remembers what you asked and answered before |

---

## 1. Bird's-eye view

```text
┌──────────────────────────── Browser dashboard ────────────────────────────┐
│  api/static/index.html  +  app.js  +  styles.css                          │
│  Chat bubbles · Upload file · Load sample FAQ · Chat history sidebar      │
└──────────────────────────────────┬────────────────────────────────────────┘
                                   │ HTTP / JSON  (optional X-API-Key)
                                   ▼
┌────────────────────────────── FastAPI layer ──────────────────────────────┐
│  api/main.py + api/schemas.py          src/auth.py checks the API key     │
│  /health   /documents/*   /query/*   /conversations/*   /config           │
└──────────────────────────────────┬────────────────────────────────────────┘
                                   ▼
┌──────────────────────────── RAGPipeline ──────────────────────────────────┐
│  src/pipeline.py — the orchestrator that wires everything together        │
│                                                                           │
│  INGEST path                            ASK path                          │
│  load → clean → chunk → embed           history → retrieve → rerank →     │
│  → store vectors + BM25 index           prompt → LLM → save chat turn     │
└──────┬───────────┬───────────┬──────────────┬──────────────┬─────────────┘
       ▼           ▼           ▼              ▼              ▼
  Embeddings   Vector store  BM25 index    LLM client     Storage
  sentence-    ChromaDB      rank_bm25     Gemini (default)  storage/chroma
  transformers (or Qdrant)   (in memory)   Anthropic /       storage/conversations.db
  all-MiniLM                                 OpenAI / Ollama  storage/feedback.jsonl
```

There are really **two separate paths**:

1. **Ingestion (write path)** — turn documents into searchable data.
2. **Chat (read path)** — answer a question using that data.

They only meet in the vector store and BM25 index.

---

## 2. Folder-by-folder map

| Layer | Where | Responsibility |
|---|---|---|
| **Dashboard** | `api/static/` | Chat UI, uploads, history sidebar, source cards, knowledge-base modal |
| **API** | `api/main.py`, `api/schemas.py` | HTTP endpoints, request/response validation, API-key auth |
| **Orchestrator** | `src/pipeline.py` | Runs ingestion and ask flows end to end |
| **Ingestion** | `src/ingestion/` | Loaders for CSV, JSON, PDF, TXT/MD, web URLs, PostgreSQL, MongoDB |
| **Processing** | `src/processing/` | Cleaning HTML/whitespace, splitting text into chunks, metadata extraction |
| **Embeddings** | `src/embeddings/` | Converts text to vectors (local `all-MiniLM-L6-v2` by default) |
| **Vector store** | `src/vectorstore/` | ChromaDB by default; Qdrant included; Pinecone/Weaviate stubs |
| **Retrieval** | `src/retrieval/` | BM25 keyword search, hybrid fusion, cross-encoder reranking, query expansion, keyword relevance |
| **Generation** | `src/generation/` | LLM clients, prompt templates, system prompt, in-memory helper |
| **Conversations** | `src/conversations/` | SQLite chat history store (list, load, delete chats) |
| **Evaluation** | `src/evaluation/` | Retrieval metrics, generation-quality proxies, fine-tuning script |
| **Feedback** | `src/feedback/` | Appends thumbs-up/down feedback to `feedback.jsonl` |
| **Config** | `config/` | YAML settings + `.env` secrets resolution |
| **Ops** | `docker/`, `run.py`, `scripts/` | Docker image/compose, local server launcher, demo scripts |

---

## 3. Path A — Ingestion (upload once, search forever)

```text
Upload / URL / DB
       │
       ▼
 Loader (CSV, JSON, PDF, web, ...)
       │  raw documents + metadata
       ▼
 TextCleaner        strip HTML, normalize whitespace
       │
       ▼
 Chunker            ~800-char chunks, 120-char overlap
       │
       ▼
 Embedder           each chunk → 384-number vector
       │
       ├──────────────► ChromaDB   (text + vector + metadata)
       │
       └──────────────► BM25 index (keyword index, rebuilt in memory)
```

Key ideas:

- **Chunking** exists because a whole PDF is too big to embed and too noisy to
  retrieve. Overlap keeps sentences that straddle a boundary readable.
- **Metadata** (source file, type, URL) travels with every chunk, which is how
  the UI can show "Sources" and how documents can be deleted later.
- **Two indexes** are built from the same chunks:
  - *dense vectors* capture meaning ("car" ≈ "automobile"),
  - *BM25* captures exact words, IDs, acronyms, and rare terms.
- Everything is local and free at this stage except the original document
  source.

---

## 4. Path B — Chat / question answering

```text
User message
     │
     ▼
Load last N turns from conversations.db (SQLite)
     │
     ▼
Follow-up?  ── yes ──► LLM rewrites it into a standalone search query
     │
     ▼
Hybrid retrieval
     ├─ dense vector search  (top 25 candidates, weight 0.6)
     └─ BM25 keyword search  (top 25 candidates, weight 0.4)
     │
     ▼
Merge + score → cross-encoder reranker → top 5 passages
     │
     ▼
Prompt = system rules + numbered passages + chat history + question
     │
     ▼
LLM generates answer with [1] [2] citations
     │
     ▼
Save user + assistant turn (answer, sources, metrics) to SQLite
     │
     ▼
Dashboard renders chat bubble; sources stay collapsed until clicked
```

Why each step exists:

- **History** makes it a real chatbot: "explain more about that" works.
- **Condensing follow-ups** fixes retrieval, because the raw phrase
  "explain more about that" contains nothing searchable.
- **Hybrid retrieval** covers both meaning-based and keyword-based questions.
- **Reranking** is slower but much more accurate than vector similarity alone,
  so it only runs on the top candidates.
- **Citations** keep the answer auditable: every claim points to a passage.
- **Persistence** means chats survive page reloads and server restarts.

---

## 5. What is stored where

| Data | Location | Technology | Deleted when |
|---|---|---|---|
| Chunk vectors + text + metadata | `storage/chroma/` | ChromaDB (embedded) | document is deleted |
| Chat history + sources + metrics | `storage/conversations.db` | SQLite | chat is deleted |
| Thumbs-up/down feedback | `storage/feedback.jsonl` | JSON Lines | manually |
| Settings | `config/default.yaml` | YAML | edited by you |
| Secrets | `.env` | env vars | edited by you |
| Temporary uploads | OS temp folder | files | immediately after ingestion |

---

## 6. API surface (what the frontend calls)

| Group | Endpoints | Purpose |
|---|---|---|
| Health | `GET /health` | server status + chunk count + LLM readiness |
| Documents | `POST /documents/upload` | upload CSV/JSON/PDF/TXT/MD |
| | `POST /documents/ingest-sample` | load bundled FAQ |
| | `POST /documents/ingest-web` | ingest URLs |
| | `GET /documents` | list indexed documents |
| | `DELETE /documents?source=` | remove one document |
| Query | `POST /query/ask` | chat message → model answer + sources |
| | `POST /query/retrieve` | retrieval preview, no LLM call |
| | `POST /query/check` | keyword coverage probe |
| | `POST /query/feedback` | record thumbs up/down |
| History | `GET /conversations` | sidebar list |
| | `GET /conversations/{id}` | load one chat |
| | `DELETE /conversations/{id}` | delete one chat |
| | `DELETE /conversations` | clear all chats |
| Config | `GET /config`, `PATCH /config` | inspect / tune runtime settings |

All endpoints except `/health` and the dashboard can require `X-API-Key`
(controlled by `RAG_API_KEY`).

---

## 7. Swappable building blocks

Everything important is chosen in `config/default.yaml`:

| Choice | Default | Alternatives |
|---|---|---|
| LLM | Gemini `gemini-3.5-flash-lite` | Anthropic, OpenAI, Ollama (fully local) |
| Embeddings | `all-MiniLM-L6-v2` (CPU, free) | OpenAI embeddings |
| Vector store | ChromaDB (embedded) | Qdrant (full impl), Pinecone/Weaviate stubs |
| Keyword search | BM25 (`rank_bm25`) | — |
| Reranker | `ms-marco-MiniLM-L-6-v2` | disable via `retrieval.use_reranker` |
| Chunking | recursive, 800 chars, 120 overlap | fixed-size, sentence-based |
| Chat storage | SQLite file | point `conversations.storage_path` elsewhere |

---

## 8. Deployment shape

**Local (default):**

```text
run.py  →  Uvicorn  →  FastAPI app  →  in-process pipeline
                                        ├─ Chroma on local disk
                                        ├─ BM25 in RAM
                                        └─ SQLite on local disk
```

One Python process, no external services required. Only the LLM call leaves
the machine (unless you switch to Ollama).

**Docker:**

```text
docker compose up --build
        │
        ├─ rag-api container (FastAPI + dashboard, storage volume)
        ├─ optional qdrant container   (if vectorstore.provider = qdrant)
        └─ optional ollama container   (if generation.provider = ollama)
```

**Scaling note:** the current design is single-instance (in-memory BM25,
local SQLite). For multiple workers/servers you would move BM25 to a shared
search service, chat history to Postgres/Redis, and the vector store to
Qdrant or similar.

---

## 9. "Where do I change X?" cheat sheet

| I want to... | Edit |
|---|---|
| Change the LLM / model name | `config/default.yaml` → `generation` |
| Change chunk size or overlap | `config/default.yaml` → `ingestion.chunking` |
| Change how many passages are used | `config/default.yaml` → `retrieval.top_k` |
| Change dense vs keyword weighting | `config/default.yaml` → `retrieval.dense_weight` / `sparse_weight` |
| Change answer style / rules | `src/generation/prompts.py` |
| Add a new document loader | `src/ingestion/` + wire it in `api/main.py` |
| Change the dashboard | `api/static/` |
| Change chat-history storage | `config/default.yaml` → `conversations.storage_path` |
| Add an API endpoint | `api/main.py` + `api/schemas.py` |
