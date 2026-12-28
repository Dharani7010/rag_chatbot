"""Core orchestration: wires together ingestion, processing, embeddings,
vector store, retrieval, and generation into two high-level operations:

    pipeline.ingest_documents(raw_documents)
    pipeline.ask(question, session_id)

This is the single object the API layer (and the demo script) talks to.
"""
from __future__ import annotations

import hashlib
import logging
import re
from typing import Any, Dict, Iterable, List, Optional, Tuple

from config.config_loader import Config
from src.conversations.store import ConversationStore
from src.embeddings.embedder import build_embedder
from src.evaluation.metrics import evaluate_generation
from src.feedback.feedback_store import FeedbackStore
from src.generation.llm_client import build_llm_client
from src.generation.prompts import NO_CONTEXT_ANSWER, SYSTEM_PROMPT, build_rag_prompt, build_sources_payload
from src.ingestion.base import RawDocument
from src.processing.chunking import Chunk, get_chunker
from src.processing.cleaning import TextCleaner
from src.processing.metadata import extract_basic_metadata, merge_metadata
from src.retrieval.bm25_retriever import BM25Retriever
from src.retrieval.hybrid_retriever import HybridRetriever
from src.retrieval.query_expansion import QueryExpander
from src.retrieval.relevance import _WORD_RE, _stem, extract_keywords, match_terms, relatedness
from src.retrieval.reranker import CrossEncoderReranker
from src.vectorstore.base import ScoredChunk, VectorRecord
from src.vectorstore.factory import build_vectorstore

logger = logging.getLogger("rag_pipeline")

_FOLLOWUP_MARKERS_RE = re.compile(
    r"\b(?:"
    r"it|its|that|this|these|those|they|them|their|he|she|his|her|"
    r"such|same|more|again|also|then|"
    r"what about|how about|tell me more|explain more|go on|why not|and you"
    r")\b",
    re.IGNORECASE,
)


def _looks_standalone(question: str) -> bool:
    """Heuristic: True when the message reads as a complete question on its own
    and doesn't need the LLM rewrite step to resolve references from history."""
    if len(question.split()) < 4:
        return False
    return _FOLLOWUP_MARKERS_RE.search(question.lower()) is None


class RAGPipeline:
    def __init__(self, config: Optional[Config] = None):
        self.config = config or Config.load()

        logging.basicConfig(level=self.config.get("app.log_level", "INFO"))

        self.cleaner = TextCleaner(
            lowercase=self.config.get("ingestion.preprocessing.lowercase", False),
            strip_html=self.config.get("ingestion.preprocessing.strip_html", True),
            normalize_whitespace=self.config.get("ingestion.preprocessing.normalize_whitespace", True),
        )
        self.chunker = get_chunker(
            strategy=self.config.get("ingestion.chunking.strategy", "recursive"),
            chunk_size=self.config.get("ingestion.chunking.chunk_size", 800),
            chunk_overlap=self.config.get("ingestion.chunking.chunk_overlap", 120),
            min_chunk_chars=self.config.get("ingestion.preprocessing.min_chunk_chars", 20),
        )

        self.embedder = build_embedder(self.config)
        self.vectorstore = build_vectorstore(self.config, embedding_dimension=self.embedder.dimension)

        self.bm25 = BM25Retriever()
        self._corpus_texts: List[str] = []
        self._corpus_tokens: set = set()
        self._refresh_bm25_index()

        reranker = None
        if self.config.get("retrieval.use_reranker", True):
            reranker = CrossEncoderReranker(
                model_name=self.config.get("retrieval.reranker.model_name"),
                device=self.config.get("retrieval.reranker.device", "cpu"),
            )

        llm_client = None
        try:
            llm_client = build_llm_client(self.config)
        except Exception as e:  # noqa: BLE001
            logger.warning("LLM client not available (%s). Generation calls will fail until configured.", e)

        self.llm_client = llm_client

        query_expander = None
        if self.config.get("retrieval.query_expansion.enabled", True):
            query_expander = QueryExpander(
                strategy=self.config.get("retrieval.query_expansion.strategy", "none"),
                max_expansions=self.config.get("retrieval.query_expansion.max_expansions", 2),
                llm_client=llm_client,
            )

        self.retriever = HybridRetriever(
            vectorstore=self.vectorstore,
            embedder=self.embedder,
            bm25=self.bm25,
            reranker=reranker,
            query_expander=query_expander,
            dense_weight=self.config.get("retrieval.dense_weight", 0.6),
            sparse_weight=self.config.get("retrieval.sparse_weight", 0.4),
            candidate_pool_size=self.config.get("retrieval.candidate_pool_size", 25),
            rrf_k=self.config.get("retrieval.rrf_k", 60),
        )

        self.conversation_store = ConversationStore(
            self.config.get("conversations.storage_path", "./storage/conversations.db")
        )
        self.feedback_store = FeedbackStore(self.config.get("feedback.storage_path", "./storage/feedback.jsonl"))

    # ---------------- Ingestion ----------------

    def ingest_documents(self, raw_documents: Iterable[RawDocument]) -> Dict[str, Any]:
        records: List[VectorRecord] = []
        num_source_docs = 0
        duplicates_skipped = 0
        near_duplicates_skipped = 0
        seen_content_keys: set = set()
        # 5-word shingles kept so far, per parent document (source_id)
        seen_shingles_by_source: Dict[str, set] = {}

        for raw_doc in raw_documents:
            num_source_docs += 1
            cleaned = self.cleaner.clean(raw_doc.text)
            if not cleaned:
                continue

            base_meta = merge_metadata(raw_doc.metadata, extract_basic_metadata(cleaned))
            base_meta["parent_source_id"] = raw_doc.source_id

            chunks = self.chunker.chunk(cleaned, base_metadata=base_meta)
            if not chunks:
                continue

            parent_shingles = seen_shingles_by_source.setdefault(raw_doc.source_id, set())
            kept: List[Tuple[Chunk, str]] = []
            for chunk in chunks:
                normalized = " ".join(chunk.text.split())
                content_key = hashlib.sha1(normalized.encode("utf-8")).hexdigest()
                if content_key in seen_content_keys:
                    duplicates_skipped += 1
                    continue

                shingles = self._five_word_shingles(normalized)
                if shingles and len(shingles & parent_shingles) / len(shingles) >= 0.9:
                    near_duplicates_skipped += 1
                    continue

                seen_content_keys.add(content_key)
                parent_shingles.update(shingles)
                kept.append((chunk, content_key))

            if not kept:
                continue

            embeddings = self.embedder.embed([c.text for c, _ in kept])
            for (chunk, content_key), embedding in zip(kept, embeddings):
                chunk_id = f"chunk-{content_key[:16]}"
                records.append(VectorRecord(id=chunk_id, text=chunk.text, embedding=embedding, metadata=chunk.metadata))

        self.vectorstore.upsert(records)
        self._refresh_bm25_index()

        logger.info(
            "Ingested %d source documents into %d chunks (%d duplicates, %d near-duplicates skipped).",
            num_source_docs,
            len(records),
            duplicates_skipped,
            near_duplicates_skipped,
        )
        return {
            "source_documents": num_source_docs,
            "chunks_indexed": len(records),
            "total_chunks_in_store": self.vectorstore.count(),
            "duplicates_skipped": duplicates_skipped,
            "near_duplicates_skipped": near_duplicates_skipped,
        }

    @staticmethod
    def _five_word_shingles(normalized_text: str, size: int = 5) -> set:
        words = normalized_text.split()
        if len(words) < size:
            return set()
        return {tuple(words[i : i + size]) for i in range(len(words) - size + 1)}

    def _refresh_bm25_index(self) -> None:
        all_chunks = self.vectorstore.get_all_texts()
        self.bm25.build(all_chunks)
        self._corpus_texts = []
        self._corpus_tokens = set()
        for chunk in all_chunks:
            self._corpus_texts.append(chunk.text)
            for word in _WORD_RE.findall(chunk.text.lower()):
                self._corpus_tokens.add(word)
                self._corpus_tokens.add(_stem(word))

    def list_documents(self) -> Dict[str, Any]:
        """List indexed documents grouped by source file, with chunk counts."""
        chunks = self.vectorstore.get_all_texts()
        grouped: Dict[str, Dict[str, Any]] = {}
        for chunk in chunks:
            meta = chunk.metadata or {}
            raw_source = (
                meta.get("source_file")
                or meta.get("url")
                or meta.get("source")
                or meta.get("source_type")
                or "unknown"
            )
            name = str(raw_source).replace("\\", "/").rsplit("/", 1)[-1]
            entry = grouped.setdefault(
                name,
                {
                    "source": name,
                    "source_type": meta.get("source_type") or "",
                    "chunks": 0,
                    "preview": "",
                },
            )
            entry["chunks"] += 1
            if not entry["preview"]:
                entry["preview"] = chunk.text[:160]
        docs = sorted(grouped.values(), key=lambda d: d["chunks"], reverse=True)
        return {
            "total_chunks": len(chunks),
            "total_documents": len(docs),
            "documents": docs,
        }

    def delete_document(self, source: str) -> Dict[str, Any]:
        """Delete all indexed chunks for one document.

        Matches by basename of source_file, url, or source (same precedence
        as list_documents), so both bare filenames and full paths work.
        """
        target = str(source).replace("\\", "/").rsplit("/", 1)[-1]
        matching_ids: List[str] = []
        for chunk in self.vectorstore.get_all_texts():
            meta = chunk.metadata or {}
            raw_source = (
                meta.get("source_file")
                or meta.get("url")
                or meta.get("source")
                or meta.get("source_type")
                or "unknown"
            )
            name = str(raw_source).replace("\\", "/").rsplit("/", 1)[-1]
            if name == target:
                matching_ids.append(chunk.id)
        if matching_ids:
            self.vectorstore.delete(matching_ids)
            self._refresh_bm25_index()
        return {"source": source, "chunks_deleted": len(matching_ids)}

    # ---------------- Query ----------------

    def check_question(self, question: str) -> Dict[str, Any]:
        keywords = extract_keywords(question)
        corpus_matches = match_terms(keywords, self._corpus_texts)
        return {
            "question": question,
            "keywords": keywords,
            "matched_terms": corpus_matches,
            "relatedness": relatedness(keywords, self._corpus_texts),
            "has_related_content": bool(corpus_matches),
        }

    def _apply_min_score(self, chunks: List[ScoredChunk]) -> List[ScoredChunk]:
        """Drop chunks below the reranker threshold — only meaningful when the
        reranker actually ran (its sigmoid scores are absolute relevance)."""
        if not chunks or not self.retriever.last_run.get("reranked"):
            return chunks
        min_score = float(self.config.get("retrieval.reranker.min_score", 0.35))
        return [c for c in chunks if c.score >= min_score]

    def retrieve(
        self,
        question: str,
        top_k: Optional[int] = None,
        where: Optional[Dict[str, Any]] = None,
        use_hybrid: bool = True,
        use_reranker: bool = True,
        use_query_expansion: bool = True,
    ) -> Dict[str, Any]:
        """Retrieval only — returns ranked passages without calling an LLM."""
        top_k = top_k or self.config.get("retrieval.top_k", 5)
        chunks = self.retriever.retrieve(
            question,
            top_k=top_k,
            where=where,
            use_hybrid=use_hybrid,
            use_reranker=use_reranker,
            use_query_expansion=use_query_expansion,
        )
        chunks = self._apply_min_score(chunks)
        keywords = extract_keywords(question)
        matched = match_terms(keywords, [c.text for c in chunks])
        corpus_matches = match_terms(keywords, self._corpus_texts)
        run = self.retriever.last_run
        return {
            "question": question,
            "sources": build_sources_payload(chunks, max_sources=len(chunks)),
            "retrieved_chunk_ids": [c.id for c in chunks],
            "matched_terms": matched,
            "has_related_content": bool(self._corpus_tokens and corpus_matches),
            "retrieval": {
                "hybrid": bool(run.get("hybrid", False)),
                "reranked": bool(run.get("reranked", False)),
                "query_expansion": bool(run.get("query_expansion", False)),
                "candidates": int(run.get("fused_candidates", 0)),
            },
        }

    def ask(
        self,
        question: str,
        session_id: Optional[str] = None,
        top_k: Optional[int] = None,
        where: Optional[Dict[str, Any]] = None,
        evaluate: bool = False,
        use_hybrid: bool = True,
        use_reranker: bool = True,
        use_query_expansion: bool = True,
    ) -> Dict[str, Any]:
        """Answer a chat message with the LLM (grounded in retrieved passages when relevant).

        Every turn is persisted to the conversation store under `session_id` so
        the sidebar can reopen past chats and follow-up turns have history. A new
        session id is generated when none is supplied.
        """
        if self.llm_client is None:
            raise RuntimeError(
                "No LLM client is configured. Add your GEMINI_API_KEY to the .env file and restart the "
                "server (or configure generation.provider in config/default.yaml)."
            )

        question = (question or "").strip()
        if not question:
            raise ValueError("Question must not be empty.")

        session_id = session_id or self.conversation_store.new_id()
        memory_enabled = bool(self.config.get("generation.memory.enabled", True))
        history = self._get_history(session_id) if memory_enabled else []

        # Follow-up messages like "explain more about that" need the earlier
        # question to retrieve the right passages, so condense them into a
        # standalone search query before retrieval. Skip the extra LLM call
        # when the message already looks standalone.
        search_query = question
        if history:
            rewrite_strategy = self.config.get("generation.memory.rewrite_strategy", "auto")
            if rewrite_strategy == "always" or (
                rewrite_strategy == "auto" and not _looks_standalone(question)
            ):
                search_query = self._build_search_query(question, history)

        top_k = top_k or self.config.get("retrieval.top_k", 5)
        chunks = self.retriever.retrieve(
            search_query,
            top_k=top_k,
            where=where,
            use_hybrid=use_hybrid,
            use_reranker=use_reranker,
            use_query_expansion=use_query_expansion,
        )
        chunks = self._apply_min_score(chunks)
        keywords = extract_keywords(question)
        matched = match_terms(keywords, [c.text for c in chunks])
        run = self.retriever.last_run

        max_sources = self.config.get("generation.citation.max_sources_shown", 5)
        if not chunks:
            # No passage cleared the relevance threshold — don't ask the LLM
            # to answer an unsupported question with an empty context.
            answer = NO_CONTEXT_ANSWER
            sources = []
        else:
            prompt = build_rag_prompt(question, chunks, max_sources=max_sources, matched_terms=matched)
            answer = (self.llm_client.complete(prompt=prompt, system=SYSTEM_PROMPT, history=history) or "").strip()
            if not answer:
                answer = "I'm sorry, I couldn't generate a reply. Please try asking again."

            sources = (
                build_sources_payload(chunks, max_sources=max_sources)
                if self.config.get("generation.citation.include_sources", True)
                else []
            )

        generation_metrics = None
        if evaluate:
            generation_metrics = evaluate_generation(
                answer=answer,
                question=question,
                context_texts=[c.text for c in chunks],
                metrics=self.config.get("evaluation.generation_metrics"),
            )

        self.conversation_store.add_turn(
            session_id,
            question,
            answer,
            sources=sources,
            generation_metrics=generation_metrics,
        )

        result: Dict[str, Any] = {
            "session_id": session_id,
            "question": question,
            "answer": answer,
            "sources": sources,
            "retrieved_chunk_ids": [c.id for c in chunks],
            "matched_terms": matched,
            "has_related_content": bool(chunks),
            "retrieval": {
                "hybrid": bool(run.get("hybrid", False)),
                "reranked": bool(run.get("reranked", False)),
                "query_expansion": bool(run.get("query_expansion", False)),
                "candidates": int(run.get("fused_candidates", 0)),
            },
        }
        if generation_metrics is not None:
            result["generation_metrics"] = generation_metrics
        return result

    def _get_history(self, session_id: str) -> List[Tuple[str, str]]:
        max_turns = int(self.config.get("generation.memory.max_turns", 6))
        return self.conversation_store.get_history(session_id, max_turns=max_turns)

    def _build_search_query(self, question: str, history: List[Tuple[str, str]]) -> str:
        """Rewrite a follow-up message into a standalone search query using chat history."""
        if not history or self.llm_client is None:
            return question
        transcript = "\n".join(
            f"User: {user_turn}\nAssistant: {assistant_turn[:400]}"
            for user_turn, assistant_turn in history[-3:]
        )
        prompt = (
            "Rewrite the user's new message into a short standalone search query by resolving "
            "pronouns and filling in missing context from the conversation. Return ONLY the "
            "rewritten query with no preamble. If the new message is already standalone, "
            "return it unchanged.\n\n"
            f"Conversation:\n{transcript}\n\nNew user message: {question}\nStandalone query:"
        )
        try:
            rewritten = self.llm_client.complete(
                prompt=prompt,
                system="You rewrite chat messages into concise standalone search queries. Return only the query text.",
            )
        except Exception:  # noqa: BLE001 — best-effort; fall back to the raw question
            return question
        lines = [line.strip().strip('"') for line in (rewritten or "").splitlines() if line.strip()]
        return lines[0] if lines else question

    # ---------------- Conversations ----------------

    def list_conversations(self) -> List[Dict[str, Any]]:
        return self.conversation_store.list_conversations()

    def get_conversation(self, session_id: str) -> Optional[Dict[str, Any]]:
        return self.conversation_store.get_conversation(session_id)

    def delete_conversation(self, session_id: str) -> bool:
        return self.conversation_store.delete_conversation(session_id)

    def delete_all_conversations(self) -> int:
        return self.conversation_store.delete_all()

    def submit_feedback(
        self,
        query: str,
        answer: str,
        retrieved_chunk_ids: List[str],
        rating: Optional[str] = None,
        relevant_chunk_ids: Optional[List[str]] = None,
        session_id: Optional[str] = None,
    ) -> None:
        self.feedback_store.record(
            query=query,
            answer=answer,
            retrieved_chunk_ids=retrieved_chunk_ids,
            rating=rating,
            relevant_chunk_ids=relevant_chunk_ids,
            session_id=session_id,
        )

    def clear_session(self, session_id: str) -> None:
        self.conversation_store.delete_conversation(session_id)

    def stats(self) -> Dict[str, Any]:
        return {
            "total_chunks": self.vectorstore.count(),
            "bm25_ready": self.bm25.is_ready(),
            "embedding_provider": self.config.get("embeddings.provider"),
            "vectorstore_provider": self.config.get("vectorstore.provider"),
            "generation_provider": self.config.get("generation.provider"),
            "llm_configured": self.llm_client is not None,
        }
