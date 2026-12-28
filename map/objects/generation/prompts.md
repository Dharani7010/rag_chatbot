---
type: object
cluster: generation
universe: live
status: verified
entity: src/generation/prompts.py
description: Chat system prompt, numbered-context RAG prompt builder, and source payload builder for the UI.
verified: 2026-12-22
revision: main @ 6271ec3 + working tree
---

# Prompts (`prompts.py`)

`src/generation/prompts.py` owns the conversational system instructions, the numbered context formatter, the RAG user prompt builder, and the structured source payload returned with answers.

## Why this shape

Answer style and grounding rules are prompt content, so they live in one module
separately from provider transport. Numbering each passage `[1]`, `[2]`, ... lets
the model cite claims inline and lets the UI map citation numbers back to
sources. The source payload is built separately from the prompt context so the
UI gets short previews/scores without bloating the LLM context.

## Shape

- `SYSTEM_PROMPT`: 7 rules — cite claims with `[n]` when passages are relevant; use history for follow-ups without treating earlier replies as facts; say when document content is missing; behave like a natural chatbot and label general knowledge as not from documents; cover multi-part questions; clean markdown; concise under ~200 words unless asked. Citations: `src/generation/prompts.py:8-18`
- `NO_CONTEXT_ANSWER` constant is defined at line 20 but not referenced by the pipeline; no-match behavior is controlled by system rule 3 and the empty-context marker. Citations: `src/generation/prompts.py:20`, `src/generation/prompts.py:38-39`
- `format_context(chunks, max_sources=5)`: numbered `[i] (source: ...)` blocks from chunk metadata (`source_file` / `url` / `source_type`). Citations: `src/generation/prompts.py:23-28`
- `build_rag_prompt(question, chunks, max_sources=5, matched_terms=None)`: context block (or "(no matching passages...)" marker), optional matched-terms line, user message, response instruction. Citations: `src/generation/prompts.py:31-48`
- `build_sources_payload(chunks, max_sources=5)`: list of `index`, `chunk_id`, rounded `score`, `source`, and `preview` (first 240 chars + `...`). Citations: `src/generation/prompts.py:51-64`
- Pipeline: takes `max_sources` and `include_sources` from config (`generation.citation.max_sources_shown: 5`, `include_sources: true`), builds prompt, passes `SYSTEM_PROMPT` + history to the LLM, saves sources with the assistant turn. Citations: `src/pipeline.py:307-317`, `src/pipeline.py:328-334`, `config/default.yaml:122-124`

## Connected to

- **owns:** answer behavior rules, citation format, source-payload shape.
- **owned-by:** [RAGPipeline](../core/rag-pipeline.md) imports and calls these functions.
- **joins:** [LLM clients](llm-clients.md) (receives system + prompt + history), [api schemas](../interface/api-schemas.md) (`SourceItem` mirrors source payload), [dashboard](../interface/dashboard.md) (renders source cards), [conversation store](../storage/conversation-store.md) (stores sources JSON).
- **looks-like-but-is-not:** follow-up search-query rewrite prompt (`src/pipeline.py:367-378`) and query-expansion rewrite prompt (`src/retrieval/query_expansion.py:56-61`) are inline in their modules, not here; `NO_CONTEXT_ANSWER` is not wired into the pipeline.

## If you change this

- **Hits:** system rules change every `ask` answer's tone, citation, not-found, and general-knowledge behavior; changing source payload fields affects `SourceItem` validation, dashboard source cards, stored assistant messages in SQLite, and API clients; changing max_sources affects how many sources display and are stored.
- **Does not hit:** retrieval ranking, vector store/BM25 data, `/query/retrieve`, `/query/check`, or `/documents/*` endpoints; changing stored source shape does not migrate old conversation rows.

## Surfaces

| Surface | Role |
|---|---|
| `RAGPipeline.ask` | builds prompt + system + sources |
| LLM provider | receives system instructions and prompt text |
| Dashboard / API | receives `sources` payload (and conversation history replays stored sources) |

## See

- Source: `src/generation/prompts.py`
