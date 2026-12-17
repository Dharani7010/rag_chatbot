"""Core orchestration: wires together ingestion, processing, embeddings,
vector store, retrieval, and generation into two high-level operations:

    pipeline.ingest_documents(raw_documents)
    pipeline.ask(question, session_id)

This is the single object the API layer (and the demo script) talks to.
"""
from __future__ import annotations

import hashlib
import logging
from typing import Any, Dict, Iterable, List, Optional

from config.config_loader import Config
from src.embeddings.embedder import build_embedder
from src.evaluation.metrics import evaluate_generation
from src.feedback.feedback_store import FeedbackStore
from src.generation.llm_client import build_llm_client
from src.generation.memory import ConversationMemory
from src.generation.prompts import NO_CONTEXT_ANSWER, SYSTEM_PROMPT, build_rag_prompt, build_sources_payload
from src.ingestion.base import RawDocument
from src.processing.chunking import get_chunker
from src.processing.cleaning import TextCleaner
from src.processing.metadata import extract_basic_metadata, merge_metadata
from src.retrieval.bm25_retriever import BM25Retriever
from src.retrieval.hybrid_retriever import HybridRetriever
from src.retrieval.query_expansion import QueryExpander
from src.retrieval.relevance import _WORD_RE, _stem, extract_keywords, match_terms, relatedness
from src.retrieval.reranker import CrossEncoderReranker
from src.vectorstore.base import VectorRecord
from src.vectorstore.factory import build_vectorstore

logger = logging.getLogger("rag_pipeline")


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
        )

        self.memory = ConversationMemory(max_turns=self.config.get("generation.memory.max_turns", 6))
        self.feedback_store = FeedbackStore(self.config.get("feedback.storage_path", "./storage/feedback.jsonl"))

    # ---------------- Ingestion ----------------

    def ingest_documents(self, raw_documents: Iterable[RawDocument]) -> Dict[str, Any]:
        records: List[VectorRecord] = []
        num_source_docs = 0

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

            texts = [c.text for c in chunks]
            embeddings = self.embedder.embed(texts)

            for chunk, embedding in zip(chunks, embeddings):
                digest = hashlib.sha1(f"{raw_doc.source_id}:{chunk.chunk_index}:{chunk.text}".encode("utf-8")).hexdigest()[:12]
                chunk_id = f"{raw_doc.source_id}-{chunk.chunk_index}-{digest}"
                records.append(VectorRecord(id=chunk_id, text=chunk.text, embedding=embedding, metadata=chunk.metadata))

        self.vectorstore.upsert(records)
        self._refresh_bm25_index()

        logger.info("Ingested %d source documents into %d chunks.", num_source_docs, len(records))
        return {
            "source_documents": num_source_docs,
            "chunks_indexed": len(records),
            "total_chunks_in_store": self.vectorstore.count(),
        }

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

    def retrieve(
        self,
        question: str,
        top_k: Optional[int] = None,
        where: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Retrieval only — returns ranked passages without calling the LLM."""
        top_k = top_k or self.config.get("retrieval.top_k", 5)
        chunks = self.retriever.retrieve(question, top_k=top_k, where=where)
        keywords = extract_keywords(question)
        matched = match_terms(keywords, [c.text for c in chunks])
        corpus_matches = match_terms(keywords, self._corpus_texts)
        return {
            "question": question,
            "sources": build_sources_payload(chunks, max_sources=len(chunks)),
            "retrieved_chunk_ids": [c.id for c in chunks],
            "matched_terms": matched,
            "has_related_content": bool(self._corpus_tokens and corpus_matches),
        }

    def ask(
        self,
        question: str,
        session_id: Optional[str] = None,
        top_k: Optional[int] = None,
        where: Optional[Dict[str, Any]] = None,
        evaluate: bool = False,
    ) -> Dict[str, Any]:
        if self.llm_client is None:
            raise RuntimeError(
                "No LLM client is configured. Add your GEMINI_API_KEY to the .env file and restart the "
                "server (or configure generation.provider in config/default.yaml)."
            )

        memory_enabled = bool(session_id and self.config.get("generation.memory.enabled", True))
        keywords = extract_keywords(question)
        corpus_matches = match_terms(keywords, self._corpus_texts)

        # Nothing in ANY uploaded file relates to this question: skip retrieval
        # (which may use the LLM for query expansion) and generation entirely.
        if not self._corpus_tokens or not corpus_matches:
            answer = NO_CONTEXT_ANSWER
            if memory_enabled:
                self.memory.add_turn(session_id, question, answer)
            result = {
                "question": question,
                "answer": answer,
                "sources": [],
                "retrieved_chunk_ids": [],
                "matched_terms": [],
                "has_related_content": False,
            }
            if evaluate:
                result["generation_metrics"] = evaluate_generation(
                    answer=answer,
                    question=question,
                    context_texts=[],
                    metrics=self.config.get("evaluation.generation_metrics"),
                )
            return result

        top_k = top_k or self.config.get("retrieval.top_k", 5)
        chunks = self.retriever.retrieve(question, top_k=top_k, where=where)
        matched = match_terms(keywords, [c.text for c in chunks])

        max_sources = self.config.get("generation.citation.max_sources_shown", 5)
        prompt = build_rag_prompt(question, chunks, max_sources=max_sources, matched_terms=matched)

        history = self.memory.get_history(session_id) if memory_enabled else []
        answer = self.llm_client.complete(prompt=prompt, system=SYSTEM_PROMPT, history=history)

        if memory_enabled:
            self.memory.add_turn(session_id, question, answer)

        sources = build_sources_payload(chunks, max_sources=max_sources) if self.config.get("generation.citation.include_sources", True) else []

        result = {
            "question": question,
            "answer": answer,
            "sources": sources,
            "retrieved_chunk_ids": [c.id for c in chunks],
            "matched_terms": matched,
            "has_related_content": True,
        }

        if evaluate:
            result["generation_metrics"] = evaluate_generation(
                answer=answer,
                question=question,
                context_texts=[c.text for c in chunks],
                metrics=self.config.get("evaluation.generation_metrics"),
            )

        return result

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
        self.memory.clear(session_id)

    def stats(self) -> Dict[str, Any]:
        return {
            "total_chunks": self.vectorstore.count(),
            "bm25_ready": self.bm25.is_ready(),
            "embedding_provider": self.config.get("embeddings.provider"),
            "vectorstore_provider": self.config.get("vectorstore.provider"),
            "generation_provider": self.config.get("generation.provider"),
            "llm_configured": self.llm_client is not None,
        }
