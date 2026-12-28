from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1, description="The user's question")
    session_id: Optional[str] = Field(None, description="Conversation ID for chat history and multi-turn memory; generated if omitted")
    top_k: Optional[int] = Field(None, ge=1, le=50)
    where: Optional[Dict[str, Any]] = Field(None, description="Optional metadata filter, e.g. {'source_type': 'pdf'}")
    evaluate: bool = Field(False, description="If true, include lightweight generation-quality metrics in the response")
    use_hybrid: bool = Field(True, description="Use dense vector search together with BM25 keyword search")
    use_reranker: bool = Field(True, description="Use the cross-encoder reranker")
    use_query_expansion: bool = Field(True, description="Use query expansion before retrieval")


class SourceItem(BaseModel):
    index: int
    chunk_id: str
    score: float
    source: Optional[str] = None
    preview: str


class AskResponse(BaseModel):
    session_id: Optional[str] = None
    question: str
    answer: str
    sources: List[SourceItem]
    retrieved_chunk_ids: List[str]
    matched_terms: List[str] = []
    has_related_content: bool = True
    retrieval: Dict[str, Any] = {}
    generation_metrics: Optional[Dict[str, float]] = None


class ChatMessage(BaseModel):
    role: str
    content: str
    sources: List[SourceItem] = []
    generation_metrics: Optional[Dict[str, float]] = None
    created_at: float


class ConversationSummary(BaseModel):
    id: str
    title: str
    message_count: int
    created_at: float
    updated_at: float


class ConversationListResponse(BaseModel):
    conversations: List[ConversationSummary]


class ConversationDetail(BaseModel):
    id: str
    title: str
    created_at: float
    updated_at: float
    messages: List[ChatMessage]


class ClearConversationsResponse(BaseModel):
    status: str
    deleted: int


class RetrieveRequest(BaseModel):
    question: str = Field(..., min_length=1, description="The query to retrieve passages for")
    top_k: Optional[int] = Field(None, ge=1, le=50)
    where: Optional[Dict[str, Any]] = Field(None, description="Optional metadata filter")
    use_hybrid: bool = Field(True, description="Use dense vector search together with BM25 keyword search")
    use_reranker: bool = Field(True, description="Use the cross-encoder reranker")
    use_query_expansion: bool = Field(True, description="Use query expansion before retrieval")


class RetrieveResponse(BaseModel):
    question: str
    sources: List[SourceItem]
    retrieved_chunk_ids: List[str]
    matched_terms: List[str] = []
    has_related_content: bool = True
    retrieval: Dict[str, Any] = {}


class CheckRequest(BaseModel):
    question: str = Field(..., min_length=1, description="The question to check for related indexed content")


class CheckResponse(BaseModel):
    question: str
    keywords: List[str]
    matched_terms: List[str]
    relatedness: float
    has_related_content: bool


class IngestTextRequest(BaseModel):
    documents: List[Dict[str, Any]] = Field(
        ..., description="List of {text: str, metadata: dict} objects to ingest directly (no file upload)."
    )


class IngestResponse(BaseModel):
    source_documents: int
    chunks_indexed: int
    total_chunks_in_store: int
    duplicates_skipped: int = 0
    near_duplicates_skipped: int = 0


class DocumentItem(BaseModel):
    source: str
    source_type: Optional[str] = None
    chunks: int
    preview: str


class DocumentsResponse(BaseModel):
    total_chunks: int
    total_documents: int
    documents: List[DocumentItem]


class DeleteResponse(BaseModel):
    source: str
    chunks_deleted: int


class FeedbackRequest(BaseModel):
    query: str
    answer: str
    retrieved_chunk_ids: List[str]
    rating: Optional[str] = Field(None, pattern="^(up|down)$")
    relevant_chunk_ids: Optional[List[str]] = None
    session_id: Optional[str] = None


class HealthResponse(BaseModel):
    status: str
    stats: Dict[str, Any]


class ConfigUpdateRequest(BaseModel):
    """Runtime-tunable settings only — structural settings (embedding model,
    vector store backend, etc.) require a restart and should be changed in
    the YAML config, not via this endpoint."""
    retrieval_top_k: Optional[int] = Field(None, ge=1, le=50)
    dense_weight: Optional[float] = Field(None, ge=0.0, le=1.0)
    sparse_weight: Optional[float] = Field(None, ge=0.0, le=1.0)
    generation_temperature: Optional[float] = Field(None, ge=0.0, le=1.0)
