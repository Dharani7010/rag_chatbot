# Processes — verb cards

One job: describe only the movements that actually run in this repo, each as Input → Movement → Output.

## Inputs

- Reference (every run): `map/_meta/schema.md`
- Reference (every run): `map/_templates/process.md`
- Working cards: `map/objects/` (nouns each process consumes or produces)

Do NOT load: all object cards at once; open only the nouns a process links.

## Process

1. Copy `_templates/process.md` to `processes/<verb-slug>.md`.
2. List the numbered steps from the real call path, each cited `path:line`.
3. Set `consumes:` and `produces:` to relative links to object cards; write Hits / Does not hit first-order only.
4. Re-check against source, then set `status: verified` with date and revision.

## Outputs

- Process cards, one per real movement:

| Card | Job |
|---|---|
| [ingest-documents.md](ingest-documents.md) | turn uploaded / ingested sources into vectors + BM25 index |
| [ask-question.md](ask-question.md) | answer one chat turn with retrieval + LLM + saved history |
| [retrieve-passages.md](retrieve-passages.md) | retrieval-only preview and keyword coverage check |
| [manage-chat-history.md](manage-chat-history.md) | list, open, delete, and clear stored chats |

## Check

`python -I map/_tools/links.py . --skip venv --skip storage` passes, and every
step in an edited process card names a source `path:line` that exists.
