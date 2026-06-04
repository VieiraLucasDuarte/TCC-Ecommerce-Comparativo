from pathlib import Path
from threading import Lock
from typing import Iterable

import chromadb
from chromadb.api.models.Collection import Collection
from sentence_transformers import SentenceTransformer

BASE_DIR = Path(__file__).resolve().parents[2]
CHROMA_DIR = str(BASE_DIR / "chromadb_data")
EMBEDDING_MODEL_NAME = "all-MiniLM-L6-v2"

COLLECTION_PRODUTOS = "produtos"
COLLECTION_PESSOAS = "pessoas"
COLLECTION_PEDIDOS = "pedidos"

_client = None
_embedding_model = None
_collections: dict[str, Collection] = {}
_lock = Lock()


def get_client():
    global _client
    if _client is None:
        with _lock:
            if _client is None:
                _client = chromadb.PersistentClient(path=CHROMA_DIR)
    return _client


def get_embedding_model() -> SentenceTransformer:
    global _embedding_model
    if _embedding_model is None:
        with _lock:
            if _embedding_model is None:
                _embedding_model = SentenceTransformer(EMBEDDING_MODEL_NAME)
    return _embedding_model


def get_collection(name: str) -> Collection:
    if name not in _collections:
        with _lock:
            if name not in _collections:
                _collections[name] = get_client().get_or_create_collection(
                    name=name,
                    metadata={"hnsw:space": "cosine"},
                )
    return _collections[name]


def create_embedding(text: str) -> list[float]:
    model = get_embedding_model()
    return model.encode(text, convert_to_numpy=True).tolist()


def create_embeddings(texts: Iterable[str]) -> list[list[float]]:
    model = get_embedding_model()
    return model.encode(list(texts), convert_to_numpy=True, show_progress_bar=False).tolist()


def initialize_database() -> None:
    get_client()
    get_embedding_model()
    for name in (COLLECTION_PRODUTOS, COLLECTION_PESSOAS, COLLECTION_PEDIDOS):
        get_collection(name)


def reset_database() -> None:
    client = get_client()
    with _lock:
        _collections.clear()
        for name in (COLLECTION_PRODUTOS, COLLECTION_PESSOAS, COLLECTION_PEDIDOS):
            try:
                client.delete_collection(name)
            except Exception:
                pass
        for name in (COLLECTION_PRODUTOS, COLLECTION_PESSOAS, COLLECTION_PEDIDOS):
            _collections[name] = client.get_or_create_collection(
                name=name,
                metadata={"hnsw:space": "cosine"},
            )
