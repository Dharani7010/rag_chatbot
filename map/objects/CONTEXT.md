# Objects — noun cards

One job: hold one card per durable noun in the RAG system, clustered by how an editor asks.

## Inputs

- Reference (every run): `map/_meta/schema.md`
- Reference (every run): `map/_templates/object.md`
- Source (cite against): `src/`, `api/`, `config/`, `scripts/`, `tests/`, `docker/`, `run.py`, `data/sample/sample_faq.csv`

Do NOT load: other clusters' cards unless a card links them; generated runtime data under `storage/`.

## Process

1. Copy `_templates/object.md` to the right cluster as `<slug>.md`.
2. Fill every section from source and cite `path:line`; label the universe (`live`, `leftover`, `ghost`).
3. Re-check the card against source; only then set `status: verified` with `verified:` date and `revision:`.
4. Regenerate the cluster index: `python -I map/_tools/index.py map/objects/<cluster>`.
5. If the card's waterfall changed, update `map/effects/CONTEXT.md`.

## Clusters

Open the cluster index, then one card:

| Cluster | Answers |
|---|---|
| [core/_index.md](core/_index.md) | pipeline orchestration, config, entrypoints |
| [interface/_index.md](interface/_index.md) | FastAPI routes, schemas, dashboard |
| [ingestion/_index.md](ingestion/_index.md) | loaders, cleaning, chunking |
| [retrieval/_index.md](retrieval/_index.md) | embeddings, vector store, BM25, hybrid retrieval, reranking, expansion |
| [generation/_index.md](generation/_index.md) | LLM clients, prompts, evaluation, leftover memory |
| [storage/_index.md](storage/_index.md) | SQLite conversations, feedback JSONL |

## Outputs

- One card per noun under `objects/<cluster>/`, plus a generated `_index.md` in each cluster.

## Check

Run `python -I map/_tools/links.py . --skip venv --skip storage`; every edited card cites
resolving source paths, and its cluster's `_index.md` lists it after regeneration.
