---
type: object
cluster: retrieval
universe: live
status: verified
entity: src/retrieval/query_expansion.py
description: QueryExpander rewrites/expands queries; relevance.py provides dependency-free keyword coverage helpers.
verified: 2026-12-22
revision: main @ 6271ec3 + working tree
---

# Query expansion and relevance helpers

`QueryExpander` generates alternate phrasings before retrieval, while `src/retrieval/relevance.py` supplies dependency-free keyword/term overlap helpers used for coverage checks and prompt hints.

## Why this shape

Expansion improves recall when the user's wording differs from the documents;
it can use the configured LLM ("llm_rewrite") or a tiny built-in synonym table
("synonym"), and degrades to the original query if no client is configured or
the LLM call fails. Relevance helpers are separate because they need no index or
LLM and answer a different question: "do the user's keywords appear in this
text?" — used by `/query/check` and to expose matched terms without another LLM
call.

## Shape

- `QueryExpander(strategy="none", max_expansions=2, llm_client=None)`: strategies `none`, `synonym` (built-in table for buy/cheap/fix/error/cancel/start), `llm_rewrite`; `expand()` always returns original query plus up to `max_expansions` variants; LLM errors return `[query]`. Citations: `src/retrieval/query_expansion.py:14-67`
- Config: `retrieval.query_expansion.enabled=true`, `strategy="llm_rewrite"`, `max_expansions=2`; pipeline constructs expander when enabled with the LLM client. Citations: `config/default.yaml:91-94`, `src/pipeline.py:78-84`
- HybridRetriever calls `expander.expand(query)` and runs dense/sparse search for each variant. Citations: `src/retrieval/hybrid_retriever.py:54-71`
- Relevance: `extract_keywords` drops stopwords/numbers/short tokens, dedupes, caps at 12; `_stem` strips `ing`/`ed`/`es`/`s` when stem length ≥4; `match_terms` matches raw or stemmed tokens; `relatedness` is fraction of keywords matched. Citations: `src/retrieval/relevance.py:8-75`
- Usage: `RAGPipeline.check_question` returns keywords/matched/relatedness/has_related_content; `retrieve` and `ask` attach matched terms and `has_related_content`; `ask` passes matched terms into `build_rag_prompt`. Citations: `src/pipeline.py:210-219`, `src/pipeline.py:240-255`, `src/pipeline.py:303-308`, `src/pipeline.py:341-343`

## Connected to

- **owns:** query variants for retrieval and keyword-overlap signals for responses.
- **owned-by:** [RAGPipeline](../core/rag-pipeline.md) constructs QueryExpander and calls relevance helpers; [hybrid retriever](hybrid-retriever.md) calls expander.
- **joins:** [LLM clients](../generation/llm-clients.md) (llm_rewrite only), [prompts](../generation/prompts.md) (receives matched terms), [hybrid retriever](hybrid-retriever.md), [BM25 index](bm25-index.md) (contrast: ranked sparse search vs coverage helper).
- **looks-like-but-is-not:** the follow-up query rewrite in `src/pipeline.py:359-382` (uses chat history to condense a message; separate from QueryExpander); BM25 ranking; the keyword check is not a relevance guarantee.

## If you change this

- **Hits:** expansion strategy/max expansions add LLM calls, latency, and query variants in both ask and retrieve; changing keyword extraction/stemming changes `matched_terms`, `has_related_content`, `relatedness`, `/query/check`, and the "Terms..." line injected into the prompt.
- **Does not hit:** stored vectors/chunks, BM25 index contents, SQLite chat history, FastAPI request schemas (unless response keys change).

## Surfaces

| Surface | Role |
|---|---|
| `RAGPipeline` | builds expander; calls relevance helpers |
| `HybridRetriever` | runs expanded query variants |
| `/query/check`, `/query/retrieve`, `/query/ask` | return matched terms / related flags |

## See

- Source: `src/retrieval/query_expansion.py`
- Also: `src/retrieval/relevance.py`
