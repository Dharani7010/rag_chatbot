"""Builds the configured vector store backend from `vectorstore.*` config.

Chroma and Qdrant are implemented in full. Pinecone and Weaviate adapters
follow the exact same VectorRecord/ScoredChunk interface — swap in the
official `pinecone-client` / `weaviate-client` calls inside those methods
to activate them for a production deployment; they're stubbed with clear
TODOs here to keep the reference implementation runnable CPU-only without
requiring paid cloud accounts.
"""
from __future__ import annotations


def build_vectorstore(config, embedding_dimension: int = 384):
    provider = config.get("vectorstore.provider", "chroma")

    if provider == "chroma":
        from src.vectorstore.chroma_store import ChromaVectorStore

        return ChromaVectorStore(
            persist_directory=config.get("vectorstore.persist_directory", "./storage/chroma"),
            collection_name=config.get("vectorstore.collection_name", "rag_documents"),
            distance_metric=config.get("vectorstore.distance_metric", "cosine"),
        )

    elif provider == "qdrant":
        from src.vectorstore.qdrant_store import QdrantVectorStore

        return QdrantVectorStore(
            url=config.resolve_secret("vectorstore.qdrant.url_env") or "http://localhost:6333",
            collection_name=config.get("vectorstore.qdrant.collection_name", "rag_documents"),
            api_key=config.resolve_secret("vectorstore.qdrant.api_key_env"),
            dimension=embedding_dimension,
            distance_metric=config.get("vectorstore.distance_metric", "cosine"),
        )

    elif provider == "pinecone":
        raise NotImplementedError(
            "Pinecone adapter is stubbed in this reference implementation. "
            "Implement src/vectorstore/pinecone_store.py following the VectorStore "
            "protocol in src/vectorstore/base.py, then register it here."
        )

    elif provider == "weaviate":
        raise NotImplementedError(
            "Weaviate adapter is stubbed in this reference implementation. "
            "Implement src/vectorstore/weaviate_store.py following the VectorStore "
            "protocol in src/vectorstore/base.py, then register it here."
        )

    else:
        raise ValueError(f"Unknown vectorstore provider '{provider}'")
