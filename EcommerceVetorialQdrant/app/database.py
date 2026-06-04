from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct
from sentence_transformers import SentenceTransformer
from typing import Optional
import logging
import time

logger = logging.getLogger(__name__)

QDRANT_URL = "http://localhost:6333"
VECTOR_SIZE = 384
EMBEDDING_MODEL_NAME = "all-MiniLM-L6-v2"

# Collection names
COLLECTION_PRODUTOS = "produtos"
COLLECTION_PESSOAS = "pessoas"
COLLECTION_PEDIDOS = "pedidos"

client: Optional[QdrantClient] = None
embedding_model: Optional[SentenceTransformer] = None


def get_client() -> QdrantClient:
    global client
    if client is None:
        client = QdrantClient(QDRANT_URL)
    return client


def get_embedding_model() -> SentenceTransformer:
    global embedding_model
    if embedding_model is None:
        embedding_model = SentenceTransformer(EMBEDDING_MODEL_NAME)
    return embedding_model


def create_embedding(text: str) -> list:
    normalized_text = " ".join(text.strip().split())
    if not normalized_text:
        raise ValueError("Texto para embedding nao pode ser vazio")

    model = get_embedding_model()
    embedding = model.encode(
        normalized_text,
        convert_to_tensor=False,
        normalize_embeddings=True,
    )
    return embedding.tolist()


def initialize_database():
    try:
        client = get_client()
        logger.info("Connected to Qdrant successfully")

        get_embedding_model()
        logger.info(f"Loaded embedding model {EMBEDDING_MODEL_NAME}")

        _create_collection_if_not_exists(client, COLLECTION_PRODUTOS)
        _create_collection_if_not_exists(client, COLLECTION_PESSOAS)
        _create_collection_if_not_exists(client, COLLECTION_PEDIDOS)

        logger.info("All collections initialized successfully")
    except Exception as e:
        logger.error(f"Error initializing database: {str(e)}")
        raise


def _create_collection_if_not_exists(client: QdrantClient, collection_name: str):
    try:
        collections = client.get_collections()
        collection_names = [col.name for col in collections.collections]

        if collection_name in collection_names:
            logger.info(f"Collection '{collection_name}' already exists")
            return

        client.create_collection(
            collection_name=collection_name,
            vectors_config=VectorParams(
                size=VECTOR_SIZE,
                distance=Distance.COSINE
            ),
        )
        logger.info(f"Collection '{collection_name}' created successfully")
    except Exception as e:
        logger.error(f"Error creating collection '{collection_name}': {str(e)}")
        raise


def delete_collection(collection_name: str):
    try:
        client = get_client()
        client.delete_collection(collection_name)
        logger.info(f"Collection '{collection_name}' deleted successfully")
    except Exception as e:
        logger.error(f"Error deleting collection '{collection_name}': {str(e)}")


def _collection_exists(client: QdrantClient, collection_name: str) -> bool:
    collections = client.get_collections()
    return collection_name in {col.name for col in collections.collections}


def _wait_collection_deleted(client: QdrantClient, collection_name: str, timeout_seconds: float = 10.0) -> None:
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        if not _collection_exists(client, collection_name):
            return
        time.sleep(0.2)

    raise RuntimeError(f"Collection '{collection_name}' ainda existe apos tentativa de limpeza")


def reset_database():
    try:
        client = get_client()
        collection_names = [COLLECTION_PRODUTOS, COLLECTION_PESSOAS, COLLECTION_PEDIDOS]

        for collection in collection_names:
            if not _collection_exists(client, collection):
                continue
            client.delete_collection(collection)
            _wait_collection_deleted(client, collection)
            logger.info(f"Collection '{collection}' deleted successfully")

        for collection in collection_names:
            if _collection_exists(client, collection):
                raise RuntimeError(f"Collection '{collection}' nao foi removida antes da recriacao")
            client.create_collection(
                collection_name=collection,
                vectors_config=VectorParams(
                    size=VECTOR_SIZE,
                    distance=Distance.COSINE
                ),
            )
            logger.info(f"Collection '{collection}' recreated successfully")

        logger.info("Database reset successfully")
    except Exception as e:
        logger.error(f"Error resetting database: {str(e)}")
        raise
