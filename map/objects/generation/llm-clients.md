---
type: object
cluster: generation
universe: live
status: verified
entity: src/generation/llm_client.py
description: LLMClient protocol plus Gemini (default), Anthropic, OpenAI, and Ollama implementations.
verified: 2026-12-22
revision: main @ 6271ec3 + working tree
---

# LLM clients

`src/generation/llm_client.py` defines the one-method `LLMClient` protocol and provider clients for Gemini (REST, default config), Anthropic, OpenAI, and local Ollama, chosen by `build_llm_client(config)`.

## Why this shape

Generation is the only part that may leave the machine, so the provider is a
config swap rather than a code change. Every client maps the same
`complete(prompt, system, history)` call into its own chat format. Gemini is the
configured default (`gemini-3.5-flash-lite`); Anthropic/OpenAI/Llama via Ollama
are alternatives. The pipeline constructs the client defensively: a missing key
logs a warning and leaves `llm_client=None`, so the server still starts, ingest
and retrieve work, and `ask` raises a clear runtime error.

## Shape

- `LLMClient` protocol: `complete(prompt, system="", history=None) -> str`. Citations: `src/generation/llm_client.py:12-14`
- `AnthropicClient`: `messages.create` with system/history/user prompt. Citations: `src/generation/llm_client.py:17-48`
- `OpenAIClient`: `chat.completions.create` with system + history. Citations: `src/generation/llm_client.py:51-79`
- `GeminiClient`: REST `generateContent`, maps history to `user`/`model` contents, `system_instruction`, API key as query param, wraps HTTP/network failures in `RuntimeError`. Citations: `src/generation/llm_client.py:82-130`
- `OllamaClient`: POSTs `/api/chat` to local Ollama (no key). Citations: `src/generation/llm_client.py:133-167`
- `build_llm_client(config)` selects `generation.provider` (`gemini`, `anthropic`, `openai`, `ollama`), falling back to `"anthropic"` when the key is absent; reads model/key/tokens/temperature per provider. Citations: `src/generation/llm_client.py:170-202`
- Default config: `provider: gemini`, `model: gemini-3.5-flash-lite`, key env `GEMINI_API_KEY`; alternative provider blocks exist. Citations: `config/default.yaml:97-124`
- Pipeline: builds in try/except with warning; `ask` raises if missing; client used for follow-up rewrite, answer completion with `SYSTEM_PROMPT` + history, and (shared) query expansion. Citations: `src/pipeline.py:70-84`, `src/pipeline.py:275-279`, `src/pipeline.py:309`, `src/pipeline.py:359-382`, `src/retrieval/query_expansion.py:55-67`

## Connected to

- **owns:** outbound provider API calls and provider-message formatting.
- **owned-by:** [RAGPipeline](../core/rag-pipeline.md) constructs and holds it.
- **joins:** [prompts](prompts.md) (system + prompt text), [ask-question process](../../processes/ask-question.md), [query expansion / relevance](../retrieval/query-expansion-and-relevance.md) (optional llm_rewrite), [config](../core/config.md).
- **looks-like-but-is-not:** `OpenAIEmbedder` (`src/embeddings/embedder.py`, separate embeddings client); [reranker](../retrieval/reranker.md) (local model, no LLM API).

## If you change this

- **Hits:** changing `complete` signature/return behavior affects `ask`, follow-up rewrite, and query expansion; changing provider/model/key config requires the matching env var; API `/query/ask` turns client failures into 503 via `RuntimeError`; `GET /config` exposes configured provider/model (keys redacted).
- **Does not hit:** stored vectors, BM25, chunking, SQLite schema. Query expansion catches its own client exceptions and falls back, so provider errors there do not fail the request.

## Surfaces

| Surface | Role |
|---|---|
| `RAGPipeline` | calls `complete` for asks, rewrites, and shares with expander |
| `GET /health` stats | reports `generation_provider` and `llm_configured` |
| `.env` / config | supplies API key env var name + value |

## See

- Source: `src/generation/llm_client.py`
