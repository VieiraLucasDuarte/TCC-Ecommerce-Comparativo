from uuid import uuid4

from app.database.chroma import COLLECTION_PESSOAS, create_embedding, create_embeddings, get_collection
from app.services.common import chunks, document_from_pessoa

BATCH_SIZE = 500


class PessoaService:
    @staticmethod
    def criar(data: dict) -> dict:
        pessoa = {"id": str(uuid4()), **data}
        document = document_from_pessoa(pessoa)
        get_collection(COLLECTION_PESSOAS).upsert(
            ids=[pessoa["id"]],
            embeddings=[create_embedding(document)],
            documents=[document],
            metadatas=[pessoa],
        )
        return pessoa

    @staticmethod
    def listar(limit: int = 100) -> list[dict]:
        result = get_collection(COLLECTION_PESSOAS).get(limit=limit, include=["metadatas"])
        return result.get("metadatas") or []

    @staticmethod
    def obter(pessoa_id: str) -> dict | None:
        result = get_collection(COLLECTION_PESSOAS).get(ids=[pessoa_id], include=["metadatas"])
        metadatas = result.get("metadatas") or []
        return metadatas[0] if metadatas else None

    @staticmethod
    def criar_lote(pessoas: list[dict]) -> list[str]:
        ids_criados: list[str] = []
        collection = get_collection(COLLECTION_PESSOAS)
        for lote in chunks(pessoas, BATCH_SIZE):
            metadatas = [{"id": item.get("id") or str(uuid4()), **{k: v for k, v in item.items() if k != "id"}} for item in lote]
            documents = [document_from_pessoa(item) for item in metadatas]
            ids = [item["id"] for item in metadatas]
            collection.upsert(
                ids=ids,
                embeddings=create_embeddings(documents),
                documents=documents,
                metadatas=metadatas,
            )
            ids_criados.extend(ids)
        return ids_criados
