import json
from datetime import datetime
from uuid import uuid4

from app.database.chroma import COLLECTION_PEDIDOS, create_embedding, create_embeddings, get_collection
from app.services.common import chunks, document_from_pedido, metadata_to_pedido
from app.services.pessoa_service import PessoaService
from app.services.produto_service import ProdutoService

BATCH_SIZE = 500


class PedidoService:
    @staticmethod
    def _calcular_total(itens: list[dict]) -> float:
        total = 0.0
        for item in itens:
            produto = ProdutoService.obter(item["produto_id"])
            if produto is None:
                raise ValueError(f"Produto {item['produto_id']} não encontrado")
            total += float(produto["preco"]) * int(item["quantidade"])
        return round(total, 2)

    @staticmethod
    def _metadata(data: dict) -> dict:
        return {
            "id": data["id"],
            "pessoa_id": data["pessoa_id"],
            "itens": json.dumps(data["itens"], ensure_ascii=False),
            "produto_ids": ",".join(item["produto_id"] for item in data["itens"]),
            "valor_total": float(data["valor_total"]),
            "data_criacao": data["data_criacao"],
        }

    @staticmethod
    def criar(data: dict) -> dict:
        if PessoaService.obter(data["pessoa_id"]) is None:
            raise ValueError(f"Pessoa {data['pessoa_id']} não encontrada")
        itens = data["itens"]
        pedido = {
            "id": str(uuid4()),
            "pessoa_id": data["pessoa_id"],
            "itens": itens,
            "valor_total": PedidoService._calcular_total(itens),
            "data_criacao": datetime.now().isoformat(),
        }
        document = document_from_pedido(pedido)
        get_collection(COLLECTION_PEDIDOS).upsert(
            ids=[pedido["id"]],
            embeddings=[create_embedding(document)],
            documents=[document],
            metadatas=[PedidoService._metadata(pedido)],
        )
        return pedido

    @staticmethod
    def atualizar(pedido_id: str, data: dict) -> dict | None:
        atual = PedidoService.obter(pedido_id)
        if atual is None:
            return None
        atualizado = {**atual, **{key: value for key, value in data.items() if value is not None}}
        if PessoaService.obter(atualizado["pessoa_id"]) is None:
            raise ValueError(f"Pessoa {atualizado['pessoa_id']} não encontrada")
        atualizado["valor_total"] = PedidoService._calcular_total(atualizado["itens"])
        document = document_from_pedido(atualizado)
        get_collection(COLLECTION_PEDIDOS).upsert(
            ids=[pedido_id],
            embeddings=[create_embedding(document)],
            documents=[document],
            metadatas=[PedidoService._metadata(atualizado)],
        )
        return atualizado

    @staticmethod
    def listar(limit: int = 100) -> list[dict]:
        result = get_collection(COLLECTION_PEDIDOS).get(limit=limit, include=["metadatas"])
        return [metadata_to_pedido(item) for item in result.get("metadatas") or []]

    @staticmethod
    def obter(pedido_id: str) -> dict | None:
        result = get_collection(COLLECTION_PEDIDOS).get(ids=[pedido_id], include=["metadatas"])
        metadatas = result.get("metadatas") or []
        return metadata_to_pedido(metadatas[0]) if metadatas else None

    @staticmethod
    def criar_lote(pedidos: list[dict]) -> list[str]:
        ids_criados: list[str] = []
        collection = get_collection(COLLECTION_PEDIDOS)
        for lote in chunks(pedidos, BATCH_SIZE):
            pedidos_completos = []
            for item in lote:
                pedido = {
                    "id": item.get("id") or str(uuid4()),
                    "pessoa_id": item["pessoa_id"],
                    "itens": item["itens"],
                    "valor_total": float(item["valor_total"]),
                    "data_criacao": item.get("data_criacao") or datetime.now().isoformat(),
                }
                pedidos_completos.append(pedido)
            documents = [document_from_pedido(item) for item in pedidos_completos]
            ids = [item["id"] for item in pedidos_completos]
            collection.upsert(
                ids=ids,
                embeddings=create_embeddings(documents),
                documents=documents,
                metadatas=[PedidoService._metadata(item) for item in pedidos_completos],
            )
            ids_criados.extend(ids)
        return ids_criados
