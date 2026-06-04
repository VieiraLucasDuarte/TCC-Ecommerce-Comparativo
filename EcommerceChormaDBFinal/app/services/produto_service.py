from uuid import uuid4

from app.database.chroma import COLLECTION_PRODUTOS, create_embedding, create_embeddings, get_collection
from app.services.common import chunks, document_from_produto

BATCH_SIZE = 500


class ProdutoService:
    @staticmethod
    def criar(data: dict) -> dict:
        produto = {"id": str(uuid4()), **data}
        document = document_from_produto(produto)
        get_collection(COLLECTION_PRODUTOS).upsert(
            ids=[produto["id"]],
            embeddings=[create_embedding(document)],
            documents=[document],
            metadatas=[produto],
        )
        return produto

    @staticmethod
    def atualizar(produto_id: str, data: dict) -> dict | None:
        atual = ProdutoService.obter(produto_id)
        if atual is None:
            return None
        atualizado = {**atual, **{key: value for key, value in data.items() if value is not None}}
        document = document_from_produto(atualizado)
        get_collection(COLLECTION_PRODUTOS).upsert(
            ids=[produto_id],
            embeddings=[create_embedding(document)],
            documents=[document],
            metadatas=[atualizado],
        )
        return atualizado

    @staticmethod
    def listar(limit: int = 100) -> list[dict]:
        result = get_collection(COLLECTION_PRODUTOS).get(limit=limit, include=["metadatas"])
        return result.get("metadatas") or []

    @staticmethod
    def obter(produto_id: str) -> dict | None:
        result = get_collection(COLLECTION_PRODUTOS).get(ids=[produto_id], include=["metadatas"])
        metadatas = result.get("metadatas") or []
        return metadatas[0] if metadatas else None

    @staticmethod
    def buscar(termo: str, n_results: int = 10) -> list[dict]:
        result = get_collection(COLLECTION_PRODUTOS).query(
            query_embeddings=[create_embedding(termo)],
            n_results=min(n_results, 50),
            include=["metadatas", "distances"],
        )
        metadatas = result.get("metadatas", [[]])[0]
        distances = result.get("distances", [[]])[0]
        return [
            {**metadata, "score": max(0.0, 1.0 - float(distance))}
            for metadata, distance in zip(metadatas, distances)
        ]

    @staticmethod
    def criar_lote(produtos: list[dict]) -> list[str]:
        ids_criados: list[str] = []
        collection = get_collection(COLLECTION_PRODUTOS)
        for lote in chunks(produtos, BATCH_SIZE):
            metadatas = [{"id": item.get("id") or str(uuid4()), **{k: v for k, v in item.items() if k != "id"}} for item in lote]
            documents = [document_from_produto(item) for item in metadatas]
            ids = [item["id"] for item in metadatas]
            collection.upsert(
                ids=ids,
                embeddings=create_embeddings(documents),
                documents=documents,
                metadatas=metadatas,
            )
            ids_criados.extend(ids)
        return ids_criados
