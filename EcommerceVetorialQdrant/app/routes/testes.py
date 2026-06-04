from fastapi import APIRouter, Body, HTTPException, Query
import logging
import random
import uuid

from qdrant_client.models import PointStruct

from app.database import (
    COLLECTION_PEDIDOS,
    COLLECTION_PESSOAS,
    COLLECTION_PRODUTOS,
    VECTOR_SIZE,
    create_embedding,
    get_client,
    reset_database,
)
from app.models.pedido import Pedido
from app.models.pedido_item import PedidoItem
from app.models.pessoa import Pessoa
from app.models.produto import Produto
from app.utils.metrics import end_metrics, start_metrics

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/testes", tags=["testes"])

NOMES_PRODUTOS = [
    "Celular",
    "Computador",
    "Mouse",
    "Teclado",
    "Monitor",
    "Notebook",
]

CATEGORIAS_PRODUTOS = {
    "Celular": "eletronicos smartphones",
    "Computador": "informatica computadores",
    "Mouse": "informatica perifericos mouse barato",
    "Teclado": "informatica perifericos teclado",
    "Monitor": "informatica monitores",
    "Notebook": "informatica notebooks",
}

BATCH_SIZE_QDRANT = 1000
EMBEDDING_TIPO_REAL = "real"


def gerar_vetor_benchmark(dim: int, seed: int) -> list:
    return [((seed + i) % 97) / 97 for i in range(dim)]


def _uuid_ponto(prefixo: str, entity_id: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"{prefixo}:{entity_id}"))


def _categoria_produto(produto: Produto) -> str:
    nome_base = produto.nome.rsplit(" ", 1)[0]
    return CATEGORIAS_PRODUTOS.get(nome_base, "produtos")


def _texto_embedding_produto_teste(produto: Produto) -> str:
    categoria = _categoria_produto(produto)
    return f"{produto.nome} {produto.descricao} {categoria}"


def gerar_produtos_teste(quantidade: int) -> list[Produto]:
    produtos = []

    for i in range(1, quantidade + 1):
        nome_base = NOMES_PRODUTOS[(i - 1) % len(NOMES_PRODUTOS)]
        categoria = CATEGORIAS_PRODUTOS.get(nome_base, "produtos")
        produto = Produto(
            id=f"prod_teste_{i}",
            nome=f"{nome_base} {i}",
            descricao=f"{nome_base} {categoria} criado para validacao semantica {i}",
            valor=round(50 + ((i * 37) % 995000) / 100, 2),
            quantidade=100000,
        )
        produto.validate()
        produtos.append(produto)

    return produtos


def gerar_pessoas_teste(quantidade: int) -> list[Pessoa]:
    pessoas = []

    for i in range(1, quantidade + 1):
        pessoa = Pessoa(
            id=f"pes_teste_{i}",
            nome=f"Pessoa {i}",
        )
        pessoa.validate()
        pessoas.append(pessoa)

    return pessoas


def gerar_pedidos_teste(
    quantidade: int,
    pessoas: list[Pessoa],
    produtos: list[Produto],
) -> list[Pedido]:
    pedidos = []
    rng = random.Random(quantidade)
    max_itens = min(4, len(produtos))

    if not pessoas or not produtos:
        return pedidos

    for i in range(1, quantidade + 1):
        pessoa = pessoas[(i - 1) % len(pessoas)]
        quantidade_itens = rng.randint(1, max_itens)
        produtos_pedido = rng.sample(produtos, k=quantidade_itens)
        itens = []
        valor_total = 0.0

        for produto in produtos_pedido:
            quantidade_item = rng.randint(1, 3)
            produto.quantidade -= quantidade_item
            itens.append(
                PedidoItem(
                    id_produto=produto.id,
                    quantidade=quantidade_item,
                )
            )
            valor_total += produto.valor * quantidade_item

        pedido = Pedido(
            id=f"ped_teste_{i}",
            id_pessoa=pessoa.id,
            valor=round(valor_total, 2),
            itens=itens,
        )
        pedido.validate()
        pedidos.append(pedido)

    return pedidos


def montar_pontos_produtos(produtos: list[Produto]) -> list[PointStruct]:
    return [
        PointStruct(
            id=_uuid_ponto("produto", produto.id),
            vector=create_embedding(_texto_embedding_produto_teste(produto)),
            payload={
                "id": produto.id,
                "nome": produto.nome,
                "descricao": produto.descricao,
                "categoria": _categoria_produto(produto),
                "valor": produto.valor,
                "quantidade": produto.quantidade,
                "texto_embedding": _texto_embedding_produto_teste(produto),
                "embedding_tipo": EMBEDDING_TIPO_REAL,
            },
        )
        for produto in produtos
    ]


def montar_pontos_pessoas(pessoas: list[Pessoa]) -> list[PointStruct]:
    return [
        PointStruct(
            id=_uuid_ponto("pessoa", pessoa.id),
            vector=gerar_vetor_benchmark(VECTOR_SIZE, i),
            payload=pessoa.to_dict(),
        )
        for i, pessoa in enumerate(pessoas, start=1)
    ]


def montar_pontos_pedidos(pedidos: list[Pedido]) -> list[PointStruct]:
    return [
        PointStruct(
            id=hash(pedido.id) % (10 ** 8),
            vector=gerar_vetor_benchmark(VECTOR_SIZE, i),
            payload=pedido.to_dict(),
        )
        for i, pedido in enumerate(pedidos, start=1)
    ]


def inserir_em_lote(collection_name: str, pontos: list[PointStruct], batch_size: int = BATCH_SIZE_QDRANT) -> int:
    client = get_client()

    for i in range(0, len(pontos), batch_size):
        client.upsert(
            collection_name=collection_name,
            points=pontos[i:i + batch_size],
        )

    return len(pontos)


def listar_produtos_teste_existentes(quantidade: int) -> list[Produto]:
    client = get_client()
    produtos: list[Produto] = []
    offset = None

    while len(produtos) < quantidade:
        pontos, offset = client.scroll(
            collection_name=COLLECTION_PRODUTOS,
            limit=min(BATCH_SIZE_QDRANT, quantidade - len(produtos)),
            offset=offset,
            with_payload=True,
        )
        for ponto in pontos:
            produtos.append(Produto.from_dict(ponto.payload))

        if offset is None:
            break

    return produtos


@router.post("/produtos/lote")
async def criar_produtos_lote(
    quantidade: int = Query(100, ge=1, le=10000),
):
    logger.info("Endpoint iniciado: POST /testes/produtos/lote")
    metrics = start_metrics()

    try:
        produtos = gerar_produtos_teste(quantidade)
        quantidade_criada = inserir_em_lote(
            COLLECTION_PRODUTOS,
            montar_pontos_produtos(produtos),
        )

        return {
            "quantidade_criada": quantidade_criada,
            "produto_ids": [produto.id for produto in produtos],
        }

    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

    finally:
        logger.info("Finally executado: POST /testes/produtos/lote")
        end_metrics(metrics, "POST /testes/produtos/lote", banco="Qdrant Docker")


@router.post("/pedidos/lote")
async def criar_pedidos_lote(
    quantidade: int = Query(100, ge=1, le=10000),
):
    logger.info("Endpoint iniciado: POST /testes/pedidos/lote")
    metrics = start_metrics()

    try:
        produtos = listar_produtos_teste_existentes(quantidade)
        if not produtos:
            produtos = gerar_produtos_teste(quantidade)
            inserir_em_lote(COLLECTION_PRODUTOS, montar_pontos_produtos(produtos))

        pessoas = gerar_pessoas_teste(quantidade)
        pedidos = gerar_pedidos_teste(quantidade, pessoas, produtos)

        pessoas_criadas = inserir_em_lote(
            COLLECTION_PESSOAS,
            montar_pontos_pessoas(pessoas),
        )
        pedidos_criados = inserir_em_lote(
            COLLECTION_PEDIDOS,
            montar_pontos_pedidos(pedidos),
        )

        return {
            "quantidade_criada": pedidos_criados,
            "pessoas_criadas": pessoas_criadas,
            "pedido_ids": [pedido.id for pedido in pedidos],
            "pessoa_ids": [pessoa.id for pessoa in pessoas],
            "produto_ids": [produto.id for produto in produtos],
        }

    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

    finally:
        logger.info("Finally executado: POST /testes/pedidos/lote")
        end_metrics(metrics, "POST /testes/pedidos/lote", banco="Qdrant Docker")


@router.post("/popular")
async def popular_dados_teste(
    quantidade: int = Query(100, ge=1, le=10000),
):
    logger.info("Endpoint iniciado: POST /testes/popular")
    metrics = start_metrics()

    try:
        produtos = gerar_produtos_teste(quantidade)
        pessoas = gerar_pessoas_teste(quantidade)
        pedidos = gerar_pedidos_teste(quantidade, pessoas, produtos)

        produtos_inseridos = inserir_em_lote(
            COLLECTION_PRODUTOS,
            montar_pontos_produtos(produtos),
        )
        pessoas_inseridas = inserir_em_lote(
            COLLECTION_PESSOAS,
            montar_pontos_pessoas(pessoas),
        )
        pedidos_inseridos = inserir_em_lote(
            COLLECTION_PEDIDOS,
            montar_pontos_pedidos(pedidos),
        )

        return {
            "message": "Dados de teste criados com sucesso",
            "quantidade_solicitada": quantidade,
            "produtos_criados": produtos_inseridos,
            "pessoas_criadas": pessoas_inseridas,
            "pedidos_criados": pedidos_inseridos,
            "pedidos_com_erro": quantidade - pedidos_inseridos,
            "embeddings_produtos": "reais",
        }

    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

    finally:
        logger.info("Finally executado: POST /testes/popular")
        end_metrics(metrics, "POST /testes/popular", banco="Qdrant Docker")


@router.delete("/limpar")
async def limpar_dados_teste():
    logger.info("Endpoint iniciado: DELETE /testes/limpar")
    metrics = start_metrics()

    try:
        reset_database()

        return {
            "message": "Dados removidos com sucesso",
            "colecoes_recriadas": [
                "produtos",
                "pessoas",
                "pedidos",
            ],
        }

    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

    finally:
        logger.info("Finally executado: DELETE /testes/limpar")
        end_metrics(metrics, "DELETE /testes/limpar", banco="Qdrant Docker")


@router.post("/limpar")
async def limpar_dados_teste_post(payload: dict | None = Body(default=None)):
    logger.info("Endpoint iniciado: POST /testes/limpar")
    metrics = start_metrics()

    try:
        reset_database()

        return {
            "message": "Dados removidos com sucesso",
            "colecoes_recriadas": [
                "produtos",
                "pessoas",
                "pedidos",
            ],
        }

    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

    finally:
        logger.info("Finally executado: POST /testes/limpar")
        end_metrics(metrics, "POST /testes/limpar", banco="Qdrant Docker")


@router.post("/limpar/forcado")
async def limpar_dados_teste_forcado(payload: dict | None = Body(default=None)):
    logger.info("Endpoint iniciado: POST /testes/limpar/forcado")
    metrics = start_metrics()

    try:
        reset_database()

        return {
            "message": "Dados removidos com sucesso",
            "payload_recebido": payload or {},
            "colecoes_recriadas": [
                "produtos",
                "pessoas",
                "pedidos",
            ],
        }

    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

    finally:
        logger.info("Finally executado: POST /testes/limpar/forcado")
        end_metrics(metrics, "POST /testes/limpar/forcado", banco="Qdrant Docker")
