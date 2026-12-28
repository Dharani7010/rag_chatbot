# RAG System — ICM System map

A walkable edit graph of the RAG repo: nouns are object cards, verbs are process
cards, and an effects index says what else moves when you change a card. The
subject tree (`api/`, `src/`, `config/`, ...) is the source of truth; cards cite it.

## Where things live

| Path | Holds |
|---|---|
| `map/CONTEXT.md` | how to walk, live/leftover/ghost universes, name collisions |
| `map/_meta/schema.md` | closed node types, frontmatter rules, status lifecycle |
| `map/_templates/` | blank `object.md` and `process.md` starters |
| `map/_tools/` | `index.py` (writes `_index.md`), `links.py` (validates links/inputs) |
| `map/objects/` | noun cards in six clusters: core, interface, ingestion, retrieval, generation, storage |
| `map/processes/` | four real movements: ingest, ask, retrieve preview, manage history |
| `map/effects/CONTEXT.md` | "I am changing X → open these cards" |

## Route by task

| If | Go to | Then stop at |
|---|---|---|
| what is this module/type and why? | [objects/CONTEXT.md](objects/CONTEXT.md) → a cluster `_index.md` | the card's `See` source |
| what happens during ingestion or asking? | [processes/CONTEXT.md](processes/CONTEXT.md) | the process steps |
| I am changing X — what else moves? | [effects/CONTEXT.md](effects/CONTEXT.md) | the card's `If you change this` |
| add or refresh a card | [schema](_meta/schema.md) + [object template](_templates/object.md) | regenerated `_index.md` + `links.py` passes |
| check the map is consistent | run `python -I map/_tools/links.py . --skip venv --skip storage` | 0 broken |

## One rule

Cards never replace source: `status: verified` requires a date, a revision
(`main @ commit + working tree`), and `path:line` citations. Names that are not
wired are labeled `ghost`; do not build against them.
