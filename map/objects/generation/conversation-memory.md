---
type: object
cluster: generation
universe: leftover
status: verified
entity: src/generation/memory.py
description: Leftover in-memory ConversationMemory with no importers; superseded by SQLite ConversationStore.
verified: 2026-12-22
revision: main @ 6271ec3 + working tree
---

# ConversationMemory (leftover)

`src/generation/memory.py` defines `ConversationMemory`, a process-memory per-session turn store that no current code imports or uses.

## Why this shape

It was a simple single-instance chat-memory helper (dict of bounded deques
guarded by a lock) for early demo runs. Chat history is now persisted by the
SQLite [ConversationStore](../storage/conversation-store.md); a repo-wide search
finds no importers of this class (`src/pipeline.py` only uses config keys named
`generation.memory.*` for turn limits). It is kept in place and marked
`leftover`; touch it only if that path is explicitly in scope.

## Shape

- `ConversationMemory(max_turns=6)`: per-session `deque` of `(user, assistant)` pairs under a `threading.Lock`; `get_history`, `add_turn`, `clear`. Citations: `src/generation/memory.py:14-30`
- Not constructed anywhere in `src/`, `api/`, `scripts/`, or `tests/`; the real history store is `ConversationStore`. Citations: `src/pipeline.py:97-99`, `src/conversations/store.py:27-32`
- Config `generation.memory.enabled` / `generation.memory.max_turns` are used by the pipeline's SQLite history path, not by this class. Citations: `src/pipeline.py:286-287`, `src/pipeline.py:355-357`, `config/default.yaml:119-121`

## Connected to

- **owns:** nothing in the live request path.
- **owned-by:** none (no importer).
- **joins:** none.
- **looks-like-but-is-not:** [conversation store](../storage/conversation-store.md) (the real persisted chat history).

## If you change this

- **Hits:** nothing in this repo; external scripts unknown (none known, see `map/CONTEXT.md`). Removing it would only matter if an outside consumer imports `src.generation.memory`.
- **Does not hit:** chat history, API endpoints, BM25, prompts, or storage files.

## Surfaces

| Surface | Role |
|---|---|
| none | no readers/writers in repo |

## See

- Source: `src/generation/memory.py`
