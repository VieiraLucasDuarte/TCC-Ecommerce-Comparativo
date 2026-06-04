import random
import time
from datetime import datetime

from app.services.pedido_service import PedidoService
from app.services.pessoa_service import PessoaService
from app.services.produto_service import ProdutoService
from app.database.chroma import (
    COLLECTION_PEDIDOS,
    COLLECTION_PESSOAS,
    COLLECTION_PRODUTOS,
    get_collection,
    reset_database,
)

CATEGORIAS = ["eletronicos", "casa", "moda", "livros", "esporte", "mercado"]


class TesteService:
    @staticmethod
    def limpar() -> dict:
        inicio = time.perf_counter()
        reset_database()
        return {
            "status": "ok",
            "mensagem": "Base limpa",
            "tempo_total_ms": round((time.perf_counter() - inicio) * 1000, 3),
        }

    @staticmethod
    def contagem() -> dict:
        produtos = get_collection(COLLECTION_PRODUTOS).count()
        pessoas = get_collection(COLLECTION_PESSOAS).count()
        pedidos = get_collection(COLLECTION_PEDIDOS).count()
        return {
            "produtos": produtos,
            "pessoas": pessoas,
            "pedidos": pedidos,
            "base_com_10000_ou_mais": produtos >= 10000 and pessoas >= 10000 and pedidos >= 10000,
        }

    @staticmethod
    def criar_produtos_lote(quantidade: int) -> dict:
        inicio = time.perf_counter()
        produtos = [
            {
                "id": f"prod_lote_{index}",
                "nome": f"Produto Lote {index}",
                "descricao": f"Descricao do produto de lote {index} para teste de escalabilidade",
                "preco": round(10 + (index % 5000) * 0.37, 2),
                "categoria": CATEGORIAS[index % len(CATEGORIAS)],
                "estoque": 1000 + (index % 500),
            }
            for index in range(quantidade)
        ]
        ids = ProdutoService.criar_lote(produtos)
        return {
            "produtos_criados": len(ids),
            "produto_ids": ids,
            "tempo_total_ms": round((time.perf_counter() - inicio) * 1000, 3),
        }

    @staticmethod
    def criar_pedidos_lote(quantidade: int) -> dict:
        inicio = time.perf_counter()
        pessoas = [{
            "id": "pes_lote_0",
            "nome": "Pessoa Lote 0",
            "email": "pessoa.lote.0@email.com",
            "documento": "00000000000",
        }] if quantidade > 0 else []
        pessoa_ids = PessoaService.criar_lote(pessoas)

        produto_ids = [f"prod_lote_{index}" for index in range(max(quantidade, 1))]
        pedidos = []
        if pessoa_ids:
            for index in range(quantidade):
                produto_id = produto_ids[index % len(produto_ids)]
                quantidade_item = 1 + (index % 5)
                preco = round(10 + ((index % len(produto_ids)) % 5000) * 0.37, 2)
                pedidos.append(
                    {
                        "id": f"ped_lote_{index}",
                        "pessoa_id": pessoa_ids[0],
                        "itens": [{"produto_id": produto_id, "quantidade": quantidade_item}],
                        "valor_total": round(preco * quantidade_item, 2),
                        "data_criacao": datetime.now().isoformat(),
                    }
                )
        pedido_ids = PedidoService.criar_lote(pedidos)

        return {
            "pessoas_criadas": len(pessoa_ids),
            "pedidos_criados": len(pedido_ids),
            "pessoa_ids": pessoa_ids,
            "pedido_ids": pedido_ids,
            "tempo_total_ms": round((time.perf_counter() - inicio) * 1000, 3),
        }

    @staticmethod
    def popular(quantidade_produtos: int, quantidade_pessoas: int, quantidade_pedidos: int) -> dict:
        inicio = time.perf_counter()

        produtos = [
            {
                "id": f"prod_teste_{index}",
                "nome": f"Produto {index}",
                "descricao": f"Descricao detalhada do produto {index} para busca semantica",
                "preco": round(random.uniform(10, 5000), 2),
                "categoria": CATEGORIAS[index % len(CATEGORIAS)],
                "estoque": random.randint(10, 1000),
            }
            for index in range(quantidade_produtos)
        ]
        pessoas = [
            {
                "id": f"pes_teste_{index}",
                "nome": f"Pessoa {index}",
                "email": f"pessoa{index}@email.com",
                "documento": f"{index:011d}",
            }
            for index in range(quantidade_pessoas)
        ]

        produto_ids = ProdutoService.criar_lote(produtos)
        pessoa_ids = PessoaService.criar_lote(pessoas)

        pedidos = []
        if produto_ids and pessoa_ids:
            precos = {produto["id"]: produto["preco"] for produto in produtos}
            for index in range(quantidade_pedidos):
                produto_id = produto_ids[index % len(produto_ids)]
                quantidade = random.randint(1, 5)
                itens = [{"produto_id": produto_id, "quantidade": quantidade}]
                pedidos.append(
                    {
                        "id": f"ped_teste_{index}",
                        "pessoa_id": pessoa_ids[index % len(pessoa_ids)],
                        "itens": itens,
                        "valor_total": round(precos[produto_id] * quantidade, 2),
                        "data_criacao": datetime.now().isoformat(),
                    }
                )
        pedido_ids = PedidoService.criar_lote(pedidos)

        return {
            "produtos_criados": len(produto_ids),
            "pessoas_criadas": len(pessoa_ids),
            "pedidos_criados": len(pedido_ids),
            "tempo_total_ms": round((time.perf_counter() - inicio) * 1000, 3),
        }
