from fastapi import APIRouter, HTTPException
from app.services.pessoa_service import PessoaService
from app.services.produto_service import ProdutoService
from app.services.pedido_service import PedidoService

from app.schemas.pessoa import (
    PessoaCreate,
    PessoaUpdate,
    PessoaResponse
)

from typing import List

import logging
import random

from app.utils.metrics import start_metrics, end_metrics

# Logger
logger = logging.getLogger(__name__)

router = APIRouter(prefix="/pessoas", tags=["pessoas"])


@router.post("", response_model=PessoaResponse, status_code=201)
async def criar_pessoa(pessoa_data: PessoaCreate):

    logger.info("🟢 Endpoint iniciado: POST /pessoas")

    metrics = start_metrics()

    try:

        pessoa = PessoaService.criar_pessoa(
            nome=pessoa_data.nome
        )

        return PessoaResponse(
            id=pessoa.id,
            nome=pessoa.nome
        )

    except Exception as e:
        logger.exception("Unexpected error creating pessoa: %s", e)
        raise HTTPException(status_code=500, detail="Erro inesperado ao criar pessoa")

    finally:
        logger.info("⏹️ Finally executado: POST /pessoas")
        end_metrics(metrics, "POST /pessoas", banco="Qdrant Docker")


@router.get("/{pessoa_id}", response_model=PessoaResponse)
async def obter_pessoa(pessoa_id: str):

    logger.info("🟢 Endpoint iniciado: GET /pessoas/{pessoa_id}")

    metrics = start_metrics()

    try:

        pessoa = PessoaService.obter_pessoa(pessoa_id)

        if not pessoa:
            raise HTTPException(
                status_code=404,
                detail="Pessoa not found"
            )

        return PessoaResponse(
            id=pessoa.id,
            nome=pessoa.nome
        )

    except HTTPException:
        raise

    except Exception as e:
        logger.exception("Unexpected error getting pessoa: %s", e)
        raise HTTPException(status_code=500, detail="Erro inesperado ao buscar pessoa")

    finally:
        logger.info("⏹️ Finally executado: GET /pessoas/{pessoa_id}")
        end_metrics(metrics, "GET /pessoas/{pessoa_id}", banco="Qdrant Docker")


@router.get("", response_model=List[PessoaResponse])
async def listar_pessoas():

    logger.info("🟢 Endpoint iniciado: GET /pessoas")

    metrics = start_metrics()

    try:

        pessoas = PessoaService.listar_pessoas()

        return [
            PessoaResponse(
                id=p.id,
                nome=p.nome
            )
            for p in pessoas
        ]

    except Exception as e:
        logger.exception("Unexpected error listing pessoas: %s", e)
        raise HTTPException(status_code=500, detail="Erro inesperado ao listar pessoas")

    finally:
        logger.info("⏹️ Finally executado: GET /pessoas")
        end_metrics(metrics, "GET /pessoas", banco="Qdrant Docker")


@router.put("/{pessoa_id}", response_model=PessoaResponse)
async def atualizar_pessoa(
    pessoa_id: str,
    pessoa_data: PessoaUpdate
):

    logger.info("🟢 Endpoint iniciado: PUT /pessoas/{pessoa_id}")

    metrics = start_metrics()

    try:

        pessoa = PessoaService.atualizar_pessoa(
            pessoa_id=pessoa_id,
            nome=pessoa_data.nome
        )

        if not pessoa:
            raise HTTPException(
                status_code=404,
                detail="Pessoa not found"
            )

        return PessoaResponse(
            id=pessoa.id,
            nome=pessoa.nome
        )

    except HTTPException:
        raise

    except Exception as e:
        logger.exception("Unexpected error updating pessoa: %s", e)
        raise HTTPException(status_code=500, detail="Erro inesperado ao atualizar pessoa")

    finally:
        logger.info("⏹️ Finally executado: PUT /pessoas/{pessoa_id}")
        end_metrics(metrics, "PUT /pessoas/{pessoa_id}", banco="Qdrant Docker")


@router.delete("/{pessoa_id}", status_code=204)
async def deletar_pessoa(pessoa_id: str):

    logger.info("🟢 Endpoint iniciado: DELETE /pessoas/{pessoa_id}")

    metrics = start_metrics()

    try:

        success = PessoaService.deletar_pessoa(pessoa_id)

        if not success:
            raise HTTPException(
                status_code=404,
                detail="Pessoa not found"
            )

    except HTTPException:
        raise

    except Exception as e:
        logger.exception("Unexpected error deleting pessoa: %s", e)
        raise HTTPException(status_code=500, detail="Erro inesperado ao deletar pessoa")

    finally:
        logger.info("⏹️ Finally executado: DELETE /pessoas/{pessoa_id}")
        end_metrics(metrics, "DELETE /pessoas/{pessoa_id}", banco="Qdrant Docker")


@router.post("/popular")
async def popular_banco():

    logger.info("🟢 Endpoint iniciado: POST /pessoas/popular")

    metrics = start_metrics()

    try:

        produtos_base = [
            {
                "nome": "Celular",
                "descricao": "Smartphone Android",
                "valor": 2500,
                "quantidade": 10000
            },
            {
                "nome": "Computador",
                "descricao": "PC Gamer",
                "valor": 7000,
                "quantidade": 10000
            },
            {
                "nome": "Mouse",
                "descricao": "Mouse Gamer RGB",
                "valor": 150,
                "quantidade": 10000
            },
            {
                "nome": "Teclado",
                "descricao": "Teclado Mecânico",
                "valor": 350,
                "quantidade": 10000
            }
        ]

        logger.info("Criando produtos...")

        produtos = []

        tipos_produto = [
            {
                "nome": "Celular",
                "descricao": "Smartphone Android"
            },
            {
                "nome": "Computador",
                "descricao": "PC Gamer"
            },
            {
                "nome": "Mouse",
                "descricao": "Mouse Gamer RGB"
            },
            {
                "nome": "Teclado",
                "descricao": "Teclado Mecânico"
            }
        ]

        for i in range(10000):
            tipo = random.choice(tipos_produto)

            produto = ProdutoService.criar_produto(
                nome=f"{tipo['nome']} {i}",
                descricao=f"{tipo['descricao']} modelo {i}",
                valor=random.randint(100, 10000),
                quantidade=100000
            )

            produtos.append(produto)

        pessoas = []

        logger.info("Criando pessoas...")

        for i in range(100):

            pessoa = PessoaService.criar_pessoa(
                nome=f"Pessoa {i}"
            )

            pessoas.append(pessoa)

        logger.info("Criando pedidos...")

        for i in range(1000):

            pessoa = random.choice(pessoas)

            quantidade_itens = random.randint(1, 4)

            itens = []

            for _ in range(quantidade_itens):

                produto = random.choice(produtos)

                itens.append({
                    "id_produto": produto.id,
                    "quantidade": random.randint(1, 3)
                })

            try:

                PedidoService.criar_pedido(
                    id_pessoa=pessoa.id,
                    itens_data=itens
                )

            except Exception as e:
                logger.error(f"Erro ao criar pedido: {str(e)}")

        return {
            "message": "Banco populado com sucesso",
            "produtos": len(produtos),
            "pessoas": len(pessoas),
            "pedidos": 1000
        }

    except Exception as e:
        logger.exception("Unexpected error populating database: %s", e)
        raise HTTPException(status_code=500, detail="Erro inesperado ao popular banco")

    finally:
        logger.info("⏹️ Finally executado: POST /pessoas/popular")
        end_metrics(metrics, "POST /pessoas/popular", banco="Qdrant Docker")
