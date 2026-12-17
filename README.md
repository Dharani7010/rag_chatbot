# RAG System

A complete, modular Retrieval-Augmented Generation system: ingest documents
from multiple sources, index them with hybrid (dense + sparse) retrieval,
and answer questions through a REST API with source citations, conversation
memory, evaluation metrics, and a feedback loop for continuous improvement.

**Default stack** (chosen for CPU-only, small/demo-scale use — everything
below is swappable via `config/default.yaml`):

| Component     | Default                                  | Alternatives available |
|----------------|------------------------------------------|-------------------------|
| Embeddings     | `sentence-transformers` (`all-MiniLM-L6-v2`, local, CPU, free) | OpenAI embeddings |
| Vector store   | ChromaDB (embedded, persisted to disk)   | Qdrant (full impl included); Pinecone/Weaviate stubbed |
| Sparse search  | BM25 (`rank_bm25`)                       | — |
| Reranker       | Cross-encoder (`ms-marco-MiniLM-L-6-v2`) | — |
| Generation     | Google Gemini (`gemini-3.5-flash-lite`) | Anthropic Claude; OpenAI; Ollama (fully local, no API key) |

Only the generation step calls a paid API by default — embeddings, vector
search, and reranking all run locally on CPU at no cost.

---

## Quick start (beginner)

1. Open the `.env` file and paste your Gemini API key after `GEMINI_API_KEY=`:
   `GEMINI_API_KEY=your-key-here`
2. Open a terminal in the project folder and start the server:
   `venv\Scripts\python.exe run.py`
3. Open http://127.0.0.1:8000 in your browser.
4. Click **Load sample FAQ**, then type a question and click **Ask**.

Other ways to start the server:
- Activate the virtual environment first (`venv\Scripts\activate`) and run `python run.py`.
- Or run `venv\Scripts\python.exe -m uvicorn api.main:app --host 127.0.0.1 --port 8000`.

The dashboard header shows whether the LLM is ready. If it says
"LLM: not configured", your key is missing or the server needs a restart.

---

## 1. Project layout

```
rag-system/
├── run.py                    # start the server + dashboard
├── config/
│   ├── default.yaml          # all tunables: chunking, models, retrieval weights, etc.
│   └── config_loader.py      # YAML + env-var config resolution
├── src/
│   ├── ingestion/            # csv, json, pdf, web, postgres, mongodb loaders
│   ├── processing/           # cleaning, chunking strategies, metadata extraction
│   ├── embeddings/           # sentence-transformers / OpenAI embedding backends
│   ├── vectorstore/          # Chroma / Qdrant (+ Pinecone/Weaviate stubs)
│   ├── retrieval/            # BM25, hybrid fusion, reranker, query expansion
│   ├── generation/           # LLM clients (Anthropic/OpenAI/Ollama), prompts, memory
│   ├── evaluation/           # retrieval + generation metrics, fine-tuning script
│   ├── feedback/             # feedback JSONL store
│   ├── pipeline.py           # orchestrates everything end to end
│   └── auth.py               # API key verification
├── api/
│   ├── main.py                # FastAPI app + all endpoints
│   └── schemas.py             # request/response models
├── docker/
│   ├── Dockerfile
│   └── docker-compose.yml
├── scripts/
│   ├── demo.py                 # ingest sample data, ask questions, evaluate
│   └── ingest_sample_data.py   # quick ingestion-only script
├── data/sample/sample_faq.csv  # bundled sample dataset
├── tests/test_chunking.py      # unit tests (no external services needed)
├── requirements.txt
└── .env.example
```

---

## 2. Setup

### Option A — local Python environment

**Requirements:** Python 3.11+, pip.

```bash
cd rag-system
python3 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate

pip install -r requirements.txt

cp .env.example .env
# Edit .env and set at minimum:
#   GEMINI_API_KEY=your-key-here   (or switch generation.provider to anthropic/openai/ollama)
#   RAG_API_KEY=some-long-random-string
```

If you want PostgreSQL or MongoDB ingestion, or the Qdrant vector store,
uncomment the relevant lines in `requirements.txt` and reinstall.

If you'd rather run generation fully locally with no API key, install and
run [Ollama](https://ollama.com), pull a model, and set
`generation.provider: ollama` in `config/default.yaml`:

```bash
ollama pull llama3.1
```

### Option B — Docker

**Requirements:** Docker + Docker Compose.

```bash
cd rag-system
cp .env.example .env
# edit .env as above

cd docker
docker compose up --build
```

The API will be available at `http://localhost:8000`. The `storage/`
directory (vector index + feedback log) is a named Docker volume, so data
survives rebuilds. Edit `config/default.yaml` on the host and restart the
container to pick up changes — no rebuild needed, since `config/` is
mounted as a volume.

---

## 3. Quick start — run the demo script

The fastest way to see the whole pipeline work, without starting a server:

```bash
export GEMINI_API_KEY=your-key-here     # or configure another provider in config/default.yaml
python scripts/demo.py
```

This ingests the bundled `data/sample/sample_faq.csv`, asks a few
questions, prints answers with cited sources and lightweight generation
metrics, records sample feedback, and runs a tiny retrieval evaluation.

Or just ingest the sample data without asking questions:

```bash
python scripts/ingest_sample_data.py
```

---

## 4. Running the API server

```bash
uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload
```

Interactive API docs are auto-generated at `http://localhost:8000/docs`.
The beginner-friendly dashboard is served at `http://localhost:8000/`.

All endpoints except `/health` require an `X-API-Key` header matching
`RAG_API_KEY` from your `.env`. **If `RAG_API_KEY` is unset, the API runs
with no authentication — fine for local dev, not for anything
internet-facing.**

### Health check

```bash
curl http://localhost:8000/health
```

### Ingest a CSV/JSON/PDF/TXT file

```bash
curl -X POST http://localhost:8000/documents/upload \
  -H "X-API-Key: $RAG_API_KEY" \
  -F "file=@data/sample/sample_faq.csv"
```

### Ingest raw text directly (no file)

```bash
curl -X POST http://localhost:8000/documents/ingest-text \
  -H "X-API-Key: $RAG_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "documents": [
      {"text": "Our return policy allows returns within 30 days of purchase.", "metadata": {"source": "policy-doc"}}
    ]
  }'
```

### Ingest web pages

```bash
curl -X POST http://localhost:8000/documents/ingest-web \
  -H "X-API-Key: $RAG_API_KEY" \
  -H "Content-Type: application/json" \
  -d '["https://example.com/faq"]'
```

### Ask a question

```bash
curl -X POST http://localhost:8000/query/ask \
  -H "X-API-Key: $RAG_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "question": "Why use hybrid retrieval instead of just vector search?",
    "session_id": "user-123",
    "top_k": 5,
    "evaluate": true
  }'
```

Response:

```json
{
  "question": "Why use hybrid retrieval instead of just vector search?",
  "answer": "Hybrid retrieval combines dense vector search... [1] ...BM25 is strong on exact terms... [2]",
  "sources": [
    {"index": 1, "chunk_id": "...", "score": 0.83, "source": "data/sample/sample_faq.csv", "preview": "..."},
    {"index": 2, "chunk_id": "...", "score": 0.79, "source": "data/sample/sample_faq.csv", "preview": "..."}
  ],
  "retrieved_chunk_ids": ["...", "..."],
  "generation_metrics": {"faithfulness_proxy": 0.71, "answer_relevance_proxy": 0.55}
}
```

Send another request with the same `session_id` to continue the
conversation — the last few turns are automatically included as context.

### Submit feedback

```bash
curl -X POST http://localhost:8000/query/feedback \
  -H "X-API-Key: $RAG_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "Why use hybrid retrieval instead of just vector search?",
    "answer": "Hybrid retrieval combines...",
    "retrieved_chunk_ids": ["chunk-id-1", "chunk-id-2"],
    "rating": "up"
  }'
```

### Clear a conversation

```bash
curl -X DELETE http://localhost:8000/query/session/user-123 \
  -H "X-API-Key: $RAG_API_KEY"
```

### View / update runtime config

```bash
curl http://localhost:8000/config -H "X-API-Key: $RAG_API_KEY"

curl -X PATCH http://localhost:8000/config \
  -H "X-API-Key: $RAG_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"retrieval_top_k": 8, "dense_weight": 0.7, "sparse_weight": 0.3}'
```

Structural settings (embedding model, vector store backend, LLM provider)
require editing `config/default.yaml` and restarting the server — they
affect what's already indexed and aren't safe to hot-swap.

---

## 5. Switching databases, models, and deployment settings

Everything is controlled from `config/default.yaml` (or point at a
different file via `CONFIG_PATH=/path/to/other.yaml`). Examples:

**Switch to OpenAI for both embeddings and generation:**
```yaml
embeddings:
  provider: "openai"
generation:
  provider: "openai"
```
(then set `OPENAI_API_KEY` in `.env`)

**Switch to fully local generation via Ollama (no API key at all):**
```yaml
generation:
  provider: "ollama"
  ollama:
    model: "llama3.1"
    base_url: "http://localhost:11434"
```

**Switch the vector store to Qdrant:**
```yaml
vectorstore:
  provider: "qdrant"
```
(run `docker compose up qdrant` or point `QDRANT_URL` at a hosted instance;
uncomment `qdrant-client` in `requirements.txt`)

**Change chunking strategy/size:**
```yaml
ingestion:
  chunking:
    strategy: "sentence"    # fixed | recursive | sentence
    chunk_size: 500
    chunk_overlap: 80
```

**Enable a PostgreSQL or MongoDB source:** set `ingestion.sources.postgres.enabled: true`
(or `mongodb`), set the connection string in `.env`, then use the
corresponding loader in `src/ingestion/postgres_loader.py` /
`mongodb_loader.py` from a custom ingestion script (see
`scripts/ingest_sample_data.py` for the pattern — swap `CSVLoader` for
`PostgresLoader(dsn).load(query=...)`).

---

## 6. Evaluation & fine-tuning

Retrieval metrics (precision@k, recall@k, MRR, NDCG) and lightweight
generation-quality proxies (faithfulness, answer relevance) live in
`src/evaluation/metrics.py`. See `scripts/demo.py` for example usage —
in production you'd maintain a labeled set of
`(query, [relevant_chunk_ids])` pairs and run `evaluate_retrieval()`
against it after any change to chunking, embeddings, or retrieval weights.

To fine-tune the reranker or embedding model on your own domain data,
using either a labeled CSV or feedback mined from real usage:

```bash
# from labeled triples
python -m src.evaluation.finetune --mode reranker \
  --pairs data/pairs.csv --out storage/finetuned_reranker

# from accumulated feedback (thumbs up/down)
python -m src.evaluation.finetune --mode embedder \
  --feedback storage/feedback.jsonl --out storage/finetuned_embedder
```

Then point `embeddings.model_name` / `retrieval.reranker.model_name` at
the saved output directory. (Requires `torch` — uncomment it in
`requirements.txt`; fine-tuning is CPU-feasible for small pair counts but
noticeably slower than inference.)

---

## 7. Testing

```bash
python tests/test_chunking.py
```

Chunking is tested directly since it has no external dependencies. Other
modules (embeddings, vector store, LLM clients) require network access to
their respective services/model hubs and are best exercised via
`scripts/demo.py` against your configured providers.

---

## 8. Notes on production hardening

This reference implementation is tuned for local/demo use. Before
exposing it beyond localhost, consider:

- Replacing the `X-API-Key` check with OAuth2/JWT and per-client rate limits
- Moving `ConversationMemory` from in-process memory to Redis (needed as
  soon as you run more than one server worker)
- Adding request size/rate limiting in front of `/documents/upload`
- Running `chromadb`/`qdrant` as a managed or clustered service rather
  than embedded/single-node storage once you exceed demo scale
- Adding structured logging/tracing around each pipeline stage for
  latency and failure debugging
