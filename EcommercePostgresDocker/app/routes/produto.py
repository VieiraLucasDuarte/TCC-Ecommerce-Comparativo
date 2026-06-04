import logging

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.encoders import jsonable_encoder
from sqlalchemy.orm import Session

from app.database import get_db
from app.metrics import iniciar_metricas, resposta_com_metricas
from app.models.produto import Produto
from app.schemas.produto import (
    ProdutoCreate,
    ProdutoResponse,
    ProdutosBuscaResponse,
    ProdutoUpdate,
)
from app.services.produto_service import buscar_produtos_semantica
from app.utils.metrics import end_metrics, start_metrics


logger = logging.getLogger(__name__)
router = APIRouter(prefix="/produtos", tags=["Produtos"])


@router.post("", status_code=status.HTTP_201_CREATED)
def criar_produto(produto_schema: ProdutoCreate, db: Session = Depends(get_db)):
    metrics = start_metrics()
    inicio = iniciar_metricas()
    try:
        produto = Produto(**produto_schema.model_dump())
        db.add(produto)
        db.commit()
        db.refresh(produto)

        dados = ProdutoResponse.model_validate(produto)
        print("ENDPOINT EXECUTADO", flush=True)
        return resposta_com_metricas(jsonable_encoder(dados), inicio)
    except Exception:
        db.rollback()
        raise
    finally:
        end_metrics(metrics, "POST /produtos", banco="PostgreSQL Docker")


@router.get("")
def listar_produtos(db: Session = Depends(get_db)):
    metrics = start_metrics()
    inicio = iniciar_metricas()
    try:
        produtos = db.query(Produto).order_by(Produto.id).all()
        dados = [ProdutoResponse.model_validate(produto) for produto in produtos]
        print("ENDPOINT EXECUTADO", flush=True)
        return resposta_com_metricas(jsonable_encoder(dados), inicio)
    finally:
        end_metrics(metrics, "GET /produtos", banco="PostgreSQL Docker")


@router.get("/busca/semantica")
def buscar_produtos_por_texto(
    texto: str = Query(..., min_length=1),
    limit: int = Query(default=10, ge=1),
    db: Session = Depends(get_db),
):
    metrics = start_metrics()
    inicio = iniciar_metricas()
    logger.info("Endpoint iniciado: GET /produtos/busca/semantica")
    logger.info("Texto pesquisado: %s", texto)

    try:
        if not texto.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Texto de busca nao pode ser vazio",
            )

        produtos = buscar_produtos_semantica(db, texto=texto, limit=limit)
        dados = [ProdutosBuscaResponse.model_validate(produto) for produto in produtos]

        logger.info("Quantidade de resultados: %s", len(dados))
        print("ENDPOINT EXECUTADO", flush=True)
        return resposta_com_metricas(jsonable_encoder(dados), inicio)
    except Exception:
        logger.exception("Erro no endpoint GET /produtos/busca/semantica")
        raise
    finally:
        logger.info("Finalizacao do endpoint: GET /produtos/busca/semantica")
        end_metrics(
            metrics,
            "GET /produtos/busca/semantica",
            banco="PostgreSQL Docker",
        )


@router.get("/busca/like")
def buscar_produtos_por_like(
    texto: str = Query(..., min_length=1),
    limit: int = Query(default=10, ge=1),
    db: Session = Depends(get_db),
):
    metrics = start_metrics()
    inicio = iniciar_metricas()
    logger.info("Endpoint iniciado: GET /produtos/busca/like")
    logger.info("Texto pesquisado: %s", texto)

    try:
        if not texto.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Texto de busca nao pode ser vazio",
            )

        produtos = buscar_produtos_semantica(db, texto=texto, limit=limit)
        dados = [ProdutosBuscaResponse.model_validate(produto) for produto in produtos]

        logger.info("Quantidade de resultados: %s", len(dados))
        print("ENDPOINT EXECUTADO", flush=True)
        return resposta_com_metricas(jsonable_encoder(dados), inicio)
    except Exception:
        logger.exception("Erro no endpoint GET /produtos/busca/like")
        raise
    finally:
        logger.info("Finalizacao do endpoint: GET /produtos/busca/like")
        end_metrics(
            metrics,
            "GET /produtos/busca/like",
            banco="PostgreSQL Docker",
        )


@router.get("/{produto_id}")
def buscar_produto(produto_id: int, db: Session = Depends(get_db)):
    metrics = start_metrics()
    inicio = iniciar_metricas()
    try:
        produto = db.query(Produto).filter(Produto.id == produto_id).first()
        if not produto:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Produto nao encontrado",
            )

        dados = ProdutoResponse.model_validate(produto)
        print("ENDPOINT EXECUTADO", flush=True)
        return resposta_com_metricas(jsonable_encoder(dados), inicio)
    finally:
        end_metrics(metrics, "GET /produtos/{produto_id}", banco="PostgreSQL Docker")


@router.put("/{produto_id}")
def atualizar_produto(
    produto_id: int,
    produto_schema: ProdutoUpdate,
    db: Session = Depends(get_db),
):
    metrics = start_metrics()
    inicio = iniciar_metricas()
    try:
        produto = db.query(Produto).filter(Produto.id == produto_id).first()
        if not produto:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Produto nao encontrado",
            )

        for campo, valor in produto_schema.model_dump().items():
            setattr(produto, campo, valor)

        db.commit()
        db.refresh(produto)

        dados = ProdutoResponse.model_validate(produto)
        print("ENDPOINT EXECUTADO", flush=True)
        return resposta_com_metricas(jsonable_encoder(dados), inicio)
    except Exception:
        db.rollback()
        raise
    finally:
        end_metrics(metrics, "PUT /produtos/{produto_id}", banco="PostgreSQL Docker")


@router.delete("/{produto_id}")
def remover_produto(produto_id: int, db: Session = Depends(get_db)):
    metrics = start_metrics()
    inicio = iniciar_metricas()
    try:
        produto = db.query(Produto).filter(Produto.id == produto_id).first()
        if not produto:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Produto nao encontrado",
            )

        db.delete(produto)
        db.commit()

        print("ENDPOINT EXECUTADO", flush=True)
        return resposta_com_metricas({"mensagem": "Produto removido com sucesso"}, inicio)
    except Exception:
        db.rollback()
        raise
    finally:
        end_metrics(metrics, "DELETE /produtos/{produto_id}", banco="PostgreSQL Docker")
