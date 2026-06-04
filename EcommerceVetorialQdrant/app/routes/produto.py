from fastapi import APIRouter, HTTPException, Query
from app.services.produto_service import ProdutoService
from app.schemas.produto import (
    ProdutoCreate,
    ProdutoUpdate,
    ProdutoResponse,
    ProdutosBuscaResponse,
)
from typing import List
import logging
from app.utils.metrics import start_metrics, end_metrics

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/produtos", tags=["produtos"])


@router.post("", response_model=ProdutoResponse, status_code=201)
async def criar_produto(produto_data: ProdutoCreate):
    logger.info("Endpoint iniciado: POST /produtos")
    metrics = start_metrics()
    try:
        produto = ProdutoService.criar_produto(
            nome=produto_data.nome,
            descricao=produto_data.descricao,
            valor=produto_data.valor,
            quantidade=produto_data.quantidade,
        )
        return ProdutoResponse(
            id=produto.id,
            nome=produto.nome,
            descricao=produto.descricao,
            valor=produto.valor,
            quantidade=produto.quantidade,
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        logger.info("Finally executado: POST /produtos")
        end_metrics(metrics, "POST /produtos", banco="Qdrant Docker")


@router.get("", response_model=List[ProdutoResponse])
async def listar_produtos():
    logger.info("Endpoint iniciado: GET /produtos")
    metrics = start_metrics()
    try:
        produtos = ProdutoService.listar_produtos()
        return [
            ProdutoResponse(
                id=p.id,
                nome=p.nome,
                descricao=p.descricao,
                valor=p.valor,
                quantidade=p.quantidade,
            )
            for p in produtos
        ]
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        logger.info("Finally executado: GET /produtos")
        end_metrics(metrics, "GET /produtos", banco="Qdrant Docker")


@router.get("/busca/semantica", response_model=List[ProdutosBuscaResponse])
async def buscar_produtos_semantica(
    texto: str = Query(..., min_length=1),
    limit: int = Query(10, ge=1, le=100),
):
    logger.info("Endpoint iniciado: GET /produtos/busca/semantica")
    metrics = start_metrics()

    try:
        resultados = ProdutoService.buscar_produtos(texto, limit)

        return [
            ProdutosBuscaResponse(
                id=r["id"],
                nome=r["nome"],
                descricao=r["descricao"],
                valor=r["valor"],
                quantidade=r["quantidade"],
                score=r["score"],
            )
            for r in resultados
        ]
    finally:
        logger.info("Finally executado: GET /produtos/busca/semantica")
        end_metrics(metrics, "GET /produtos/busca/semantica", banco="Qdrant Docker")


@router.get("/{produto_id}", response_model=ProdutoResponse)
async def obter_produto(produto_id: str):
    logger.info("Endpoint iniciado: GET /produtos/{produto_id}")
    metrics = start_metrics()
    try:
        produto = ProdutoService.obter_produto(produto_id)
        if not produto:
            raise HTTPException(status_code=404, detail="Produto not found")
        return ProdutoResponse(
            id=produto.id,
            nome=produto.nome,
            descricao=produto.descricao,
            valor=produto.valor,
            quantidade=produto.quantidade,
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        logger.info("Finally executado: GET /produtos/{produto_id}")
        end_metrics(metrics, "GET /produtos/{produto_id}", banco="Qdrant Docker")


@router.put("/{produto_id}", response_model=ProdutoResponse)
async def atualizar_produto(produto_id: str, produto_data: ProdutoUpdate):
    logger.info("Endpoint iniciado: PUT /produtos/{produto_id}")
    metrics = start_metrics()
    try:
        produto = ProdutoService.atualizar_produto(
            produto_id=produto_id,
            nome=produto_data.nome,
            descricao=produto_data.descricao,
            valor=produto_data.valor,
            quantidade=produto_data.quantidade,
        )
        if not produto:
            raise HTTPException(status_code=404, detail="Produto not found")
        return ProdutoResponse(
            id=produto.id,
            nome=produto.nome,
            descricao=produto.descricao,
            valor=produto.valor,
            quantidade=produto.quantidade,
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        logger.info("Finally executado: PUT /produtos/{produto_id}")
        end_metrics(metrics, "PUT /produtos/{produto_id}", banco="Qdrant Docker")


@router.delete("/{produto_id}", status_code=204)
async def deletar_produto(produto_id: str):
    logger.info("Endpoint iniciado: DELETE /produtos/{produto_id}")
    metrics = start_metrics()
    try:
        success = ProdutoService.deletar_produto(produto_id)
        if not success:
            raise HTTPException(status_code=404, detail="Produto not found")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        logger.info("Finally executado: DELETE /produtos/{produto_id}")
        end_metrics(metrics, "DELETE /produtos/{produto_id}", banco="Qdrant Docker")
