from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1, description="The user's question")
    session_id: Optional[str] = Field(None, description="Session ID for multi-turn memory; omit for stateless queries")
    top_k: Optional[int] = Field(None, ge=1, le=50)
    where: Optional[Dict[str, Any]] = Field(None, description="Optional metadata filter, e.g. {'source_type': 'pdf'}")
    evaluate: bool = Field(False, description="If true, include lightweight generation-quality metrics in the response")


class SourceItem(BaseModel):
    index: int
    chunk_id: str
    score: float
    source: Optional[str] = None
    preview: str


class AskResponse(BaseModel):
    question: str
    answer: str
    sources: List[SourceItem]
    retrieved_chunk_ids: List[str]
    matched_terms: List[str] = []
    has_related_content: bool = True
    generation_metrics: Optional[Dict[str, float]] = None


class RetrieveRequest(BaseModel):
    question: str = Field(..., min_length=1, description="The query to retrieve passages for")
    top_k: Optional[int] = Field(None, ge=1, le=50)
    where: Optional[Dict[str, Any]] = Field(None, description="Optional metadata filter")


class RetrieveResponse(BaseModel):
    question: str
    sources: List[SourceItem]
    retrieved_chunk_ids: List[str]
    matched_terms: List[str] = []
    has_related_content: bool = True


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
