import json
from typing import Any


def chunks(items: list[Any], size: int):
    for index in range(0, len(items), size):
        yield items[index:index + size]


def document_from_produto(data: dict) -> str:
    return f"{data['nome']} {data['descricao']} categoria {data['categoria']} preco {data['preco']}"


def document_from_pessoa(data: dict) -> str:
    return f"{data['nome']} email {data['email']} documento {data['documento']}"


def document_from_pedido(data: dict) -> str:
    itens = data.get("itens", [])
    return f"pedido pessoa {data['pessoa_id']} itens {json.dumps(itens, ensure_ascii=False)} valor {data['valor_total']}"


def metadata_to_pedido(metadata: dict) -> dict:
    return {
        "id": metadata["id"],
        "pessoa_id": metadata["pessoa_id"],
        "itens": json.loads(metadata["itens"]),
        "valor_total": float(metadata["valor_total"]),
        "data_criacao": metadata["data_criacao"],
    }
