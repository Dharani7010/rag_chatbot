"""Configurable embedding backend.

Supports:
  - sentence_transformers: local, CPU-friendly, no API cost (default)
  - openai: hosted embeddings via the OpenAI API

Both implement the same `.embed(texts) -> List[List[float]]` interface so
the rest of the system (vector store, retrieval) never needs to know which
one is active.
"""
from __future__ import annotations

from typing import List, Protocol


class Embedder(Protocol):
    dimension: int

    def embed(self, texts: List[str]) -> List[List[float]]:
        ...

    def embed_query(self, text: str) -> List[float]:
        ...


class SentenceTransformersEmbedder:
    def __init__(self, model_name: str = "all-MiniLM-L6-v2", device: str = "cpu", normalize: bool = True, batch_size: int = 32):
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as e:
            raise ImportError(
                "sentence-transformers is required. Install with `pip install sentence-transformers`."
            ) from e
        self._model = SentenceTransformer(model_name, device=device)
        self.dimension = self._model.get_sentence_embedding_dimension()
        self.normalize = normalize
        self.batch_size = batch_size

    def embed(self, texts: List[str]) -> List[List[float]]:
        if not texts:
            return []
        vectors = self._model.encode(
            texts,
            batch_size=self.batch_size,
            normalize_embeddings=self.normalize,
            show_progress_bar=False,
            convert_to_numpy=True,
        )
        return vectors.tolist()

    def embed_query(self, text: str) -> List[float]:
        return self.embed([text])[0]


class OpenAIEmbedder:
    def __init__(self, model_name: str = "text-embedding-3-small", api_key: str | None = None):
        try:
            from openai import OpenAI
        except ImportError as e:
            raise ImportError("openai is required. Install with `pip install openai`.") from e
        if not api_key:
            raise ValueError("OpenAI API key not set. Set the OPENAI_API_KEY environment variable.")
        self._client = OpenAI(api_key=api_key)
        self.model_name = model_name
        # Known dims for common OpenAI embedding models.
        self.dimension = {"text-embedding-3-small": 1536, "text-embedding-3-large": 3072}.get(model_name, 1536)

    def embed(self, texts: List[str]) -> List[List[float]]:
        if not texts:
            return []
        resp = self._client.embeddings.create(model=self.model_name, input=texts)
        return [d.embedding for d in resp.data]

    def embed_query(self, text: str) -> List[float]:
        return self.embed([text])[0]


def build_embedder(config) -> Embedder:
    """Factory that reads the `embeddings.*` section of the Config object."""
    provider = config.get("embeddings.provider", "sentence_transformers")

    if provider == "sentence_transformers":
        return SentenceTransformersEmbedder(
            model_name=config.get("embeddings.model_name", "all-MiniLM-L6-v2"),
            device=config.get("embeddings.device", "cpu"),
            normalize=config.get("embeddings.normalize", True),
            batch_size=config.get("embeddings.batch_size", 32),
        )
    elif provider == "openai":
        return OpenAIEmbedder(
            model_name=config.get("embeddings.openai.model_name", "text-embedding-3-small"),
            api_key=config.resolve_secret("embeddings.openai.api_key_env"),
        )
    else:
        raise ValueError(f"Unknown embeddings provider '{provider}'")
