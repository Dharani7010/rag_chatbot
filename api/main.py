"""FastAPI server exposing the RAG pipeline.

Endpoints:
    GET  /health                 - liveness + basic stats (no auth required)
    GET  /documents              - list indexed documents and their chunk counts
    DELETE /documents?source=... - delete all chunks for one document
    POST /documents/upload       - upload a csv/json/pdf/txt file to ingest
    POST /documents/ingest-text  - ingest raw text documents (no file) as JSON
    POST /documents/ingest-web   - ingest a list of URLs
    POST /query/ask              - ask a question, get a model-generated chatbot reply
    POST /query/check            - fast check whether a question relates to indexed documents
    POST /query/retrieve         - retrieval-only preview (no LLM call)
    POST /query/feedback         - submit thumbs up/down feedback on an answer
    DELETE /query/session/{id}   - delete a conversation and its stored messages
    GET  /conversations          - list previous chats for the sidebar
    GET  /conversations/{id}     - load one chat with its messages and sources
    DELETE /conversations/{id}   - delete one chat from history
    DELETE /conversations        - delete all chat history
    GET  /config                 - view current (non-secret) runtime config
    PATCH /config                - update runtime-tunable retrieval/generation settings

Run with:
    uvicorn api.main:app --host 0.0.0.0 --port 8000
"""
from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from api.schemas import (
    AskRequest,
    AskResponse,
    CheckRequest,
    CheckResponse,
    ClearConversationsResponse,
    ConfigUpdateRequest,
    ConversationDetail,
    ConversationListResponse,
    DeleteResponse,
    FeedbackRequest,
    HealthResponse,
    DocumentsResponse,
    IngestResponse,
    IngestTextRequest,
    RetrieveRequest,
    RetrieveResponse,
)
from config.config_loader import get_config
from src.auth import verify_api_key
from src.ingestion.base import RawDocument
from src.ingestion.csv_loader import CSVLoader
from src.ingestion.json_loader import JSONLoader
from src.ingestion.pdf_loader import PDFLoader
from src.ingestion.web_loader import WebLoader
from src.pipeline import RAGPipeline

app = FastAPI(
    title="RAG System API",
    description="Retrieval-Augmented Generation service — ingest documents, ask grounded questions.",
    version="1.0.0",
)

_config = get_config()


def _csv_loader() -> CSVLoader:
    return CSVLoader(text_columns=_config.get("ingestion.sources.csv.text_columns") or None)


app.add_middleware(
    CORSMiddleware,
    allow_origins=_config.get("server.cors_origins", ["*"]),
    allow_methods=["*"],
    allow_headers=["*"],
)

_STATIC_DIR = Path(__file__).resolve().parent / "static"
app.mount("/static", StaticFiles(directory=str(_STATIC_DIR)), name="static")

_pipeline: RAGPipeline | None = None


@app.on_event("startup")
def _startup() -> None:
    global _pipeline
    _pipeline = RAGPipeline(config=_config)


def get_pipeline() -> RAGPipeline:
    if _pipeline is None:
        raise HTTPException(status_code=503, detail="Pipeline not initialized yet.")
    return _pipeline


# ---------------- Health ----------------

@app.get("/health", response_model=HealthResponse)
def health():
    stats = get_pipeline().stats() if _pipeline is not None else {}
    return HealthResponse(status="ok" if _pipeline is not None else "starting", stats=stats)


# ---------------- Document ingestion ----------------

@app.post("/documents/upload", response_model=IngestResponse, dependencies=[Depends(verify_api_key)])
async def upload_document(file: UploadFile = File(...)):
    pipeline = get_pipeline()
    suffix = Path(file.filename or "").suffix.lower()

    max_mb = _config.get("server.max_upload_mb", 25)
    contents = await file.read()
    if len(contents) > max_mb * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"File exceeds max upload size of {max_mb}MB.")

    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(contents)
        tmp_path = tmp.name

    try:
        if suffix == ".csv":
            docs = list(_csv_loader().load(tmp_path))
        elif suffix == ".json":
            docs = list(JSONLoader().load(tmp_path))
        elif suffix == ".pdf":
            docs = list(PDFLoader().load(tmp_path))
        elif suffix in (".txt", ".md"):
            text = contents.decode("utf-8", errors="ignore")
            docs = [RawDocument(text=text, metadata={"source_type": "text_file", "source_file": file.filename})]
        else:
            raise HTTPException(status_code=400, detail=f"Unsupported file type '{suffix}'. Use .csv, .json, .pdf, .txt, or .md.")

        # Loaders only see the temporary file path; store the original filename instead.
        for doc in docs:
            doc.metadata["source_file"] = file.filename
            doc.metadata.setdefault("source_type", suffix.lstrip("."))

        result = pipeline.ingest_documents(docs)
        return IngestResponse(**result)
    finally:
        Path(tmp_path).unlink(missing_ok=True)


@app.get("/documents", response_model=DocumentsResponse, dependencies=[Depends(verify_api_key)])
def list_documents():
    """List all indexed documents (grouped by source file) with chunk counts."""
    return DocumentsResponse(**get_pipeline().list_documents())


@app.delete("/documents", response_model=DeleteResponse, dependencies=[Depends(verify_api_key)])
def delete_document(source: str):
    """Delete all indexed chunks for the document named `source`."""
    result = get_pipeline().delete_document(source)
    if result["chunks_deleted"] == 0:
        raise HTTPException(status_code=404, detail=f"No indexed document matched '{source}'.")
    return DeleteResponse(**result)


@app.post("/documents/ingest-text", response_model=IngestResponse, dependencies=[Depends(verify_api_key)])
def ingest_text(request: IngestTextRequest):
    pipeline = get_pipeline()
    docs = [RawDocument(text=d.get("text", ""), metadata=d.get("metadata", {})) for d in request.documents]
    result = pipeline.ingest_documents(docs)
    return IngestResponse(**result)


_SAMPLE_CSV = Path(__file__).resolve().parent.parent / "data" / "sample" / "sample_faq.csv"
_DASHBOARD_HTML = Path(__file__).resolve().parent / "static" / "index.html"


@app.post("/documents/ingest-sample", response_model=IngestResponse, dependencies=[Depends(verify_api_key)])
def ingest_sample():
    """Ingest the bundled sample FAQ dataset (data/sample/sample_faq.csv).

    Safe to click repeatedly: existing chunks from the sample file are
    replaced instead of duplicated."""
    pipeline = get_pipeline()
    sample_path = str(_SAMPLE_CSV)
    old_ids = [
        chunk.id
        for chunk in pipeline.vectorstore.get_all_texts()
        if chunk.metadata.get("source_file") == sample_path
    ]
    if old_ids:
        pipeline.vectorstore.delete(old_ids)
    docs = list(_csv_loader().load(sample_path))
    result = pipeline.ingest_documents(docs)
    return IngestResponse(**result)


@app.post("/documents/ingest-web", response_model=IngestResponse, dependencies=[Depends(verify_api_key)])
def ingest_web(urls: list[str]):
    pipeline = get_pipeline()
    loader = WebLoader(
        timeout_seconds=_config.get("ingestion.sources.web.timeout_seconds", 15),
        user_agent=_config.get("ingestion.sources.web.user_agent", "rag-system/1.0"),
    )
    docs = [d for d in loader.load(urls) if d.text]
    result = pipeline.ingest_documents(docs)
    return IngestResponse(**result)


# ---------------- Query ----------------

@app.post("/query/ask", response_model=AskResponse, dependencies=[Depends(verify_api_key)])
def ask(request: AskRequest):
    pipeline = get_pipeline()
    try:
        result = pipeline.ask(
            question=request.question,
            session_id=request.session_id,
            top_k=request.top_k,
            where=request.where,
            evaluate=request.evaluate,
            use_hybrid=request.use_hybrid,
            use_reranker=request.use_reranker,
            use_query_expansion=request.use_query_expansion,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))
    return AskResponse(**result)


@app.post("/query/check", response_model=CheckResponse, dependencies=[Depends(verify_api_key)])
def check_question(request: CheckRequest):
    """Fast probe: is this question covered by the indexed files? No LLM call."""
    return CheckResponse(**get_pipeline().check_question(request.question))


@app.post("/query/retrieve", response_model=RetrieveResponse, dependencies=[Depends(verify_api_key)])
def retrieve(request: RetrieveRequest):
    """Retrieval-only preview: returns ranked passages without calling an LLM."""
    result = get_pipeline().retrieve(
        question=request.question,
        top_k=request.top_k,
        where=request.where,
        use_hybrid=request.use_hybrid,
        use_reranker=request.use_reranker,
        use_query_expansion=request.use_query_expansion,
    )
    return RetrieveResponse(**result)


@app.post("/query/feedback", dependencies=[Depends(verify_api_key)])
def submit_feedback(request: FeedbackRequest):
    pipeline = get_pipeline()
    pipeline.submit_feedback(
        query=request.query,
        answer=request.answer,
        retrieved_chunk_ids=request.retrieved_chunk_ids,
        rating=request.rating,
        relevant_chunk_ids=request.relevant_chunk_ids,
        session_id=request.session_id,
    )
    return {"status": "recorded"}


@app.delete("/query/session/{session_id}", dependencies=[Depends(verify_api_key)])
def clear_session(session_id: str):
    get_pipeline().clear_session(session_id)
    return {"status": "cleared", "session_id": session_id}


# ---------------- Chat history ----------------

@app.get("/conversations", response_model=ConversationListResponse, dependencies=[Depends(verify_api_key)])
def list_conversations():
    """List previous chats, most recently updated first."""
    return ConversationListResponse(conversations=get_pipeline().list_conversations())


@app.get("/conversations/{session_id}", response_model=ConversationDetail, dependencies=[Depends(verify_api_key)])
def get_conversation(session_id: str):
    """Load one stored chat with its messages, sources, and metrics."""
    conversation = get_pipeline().get_conversation(session_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail=f"Conversation '{session_id}' not found.")
    return ConversationDetail(**conversation)


@app.delete("/conversations/{session_id}", dependencies=[Depends(verify_api_key)])
def delete_conversation(session_id: str):
    """Delete one chat from history."""
    if not get_pipeline().delete_conversation(session_id):
        raise HTTPException(status_code=404, detail=f"Conversation '{session_id}' not found.")
    return {"status": "deleted", "session_id": session_id}


@app.delete("/conversations", response_model=ClearConversationsResponse, dependencies=[Depends(verify_api_key)])
def delete_all_conversations():
    """Delete every stored chat."""
    deleted = get_pipeline().delete_all_conversations()
    return ClearConversationsResponse(status="cleared", deleted=deleted)


# ---------------- Dashboard ----------------

@app.get("/", include_in_schema=False)
@app.get("/dashboard", include_in_schema=False)
def dashboard():
    return FileResponse(_DASHBOARD_HTML)


# ---------------- Configuration management ----------------

@app.get("/config", dependencies=[Depends(verify_api_key)])
def read_config():
    """Returns the active config with secret env-var values redacted."""
    data = _config.as_dict()
    _redact_secrets(data)
    return data


@app.patch("/config", dependencies=[Depends(verify_api_key)])
def update_config(update: ConfigUpdateRequest):
    """Update a small set of runtime-tunable settings without a restart.
    Structural settings (model/backend choice) require editing the YAML
    config and restarting the server."""
    pipeline = get_pipeline()
    if update.retrieval_top_k is not None:
        _config.set("retrieval.top_k", update.retrieval_top_k)
    if update.dense_weight is not None:
        _config.set("retrieval.dense_weight", update.dense_weight)
        pipeline.retriever.dense_weight = update.dense_weight
    if update.sparse_weight is not None:
        _config.set("retrieval.sparse_weight", update.sparse_weight)
        pipeline.retriever.sparse_weight = update.sparse_weight
    if update.generation_temperature is not None and hasattr(pipeline.llm_client, "temperature"):
        pipeline.llm_client.temperature = update.generation_temperature
    return {"status": "updated"}


def _redact_secrets(data: dict) -> None:
    for key, value in list(data.items()):
        if isinstance(value, dict):
            _redact_secrets(value)
        elif isinstance(key, str) and key.endswith("_env"):
            data[key] = f"<{value}> (value redacted)"
