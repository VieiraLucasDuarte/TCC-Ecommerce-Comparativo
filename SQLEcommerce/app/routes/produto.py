import logging

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.produto import Produto
from app.schemas.produto import ProdutoCreate, ProdutoUpdate, ProdutoResponse, ProdutosBuscaResponse
from app.services.produto_service import ProdutoService
from app.utils.metrics import end_metrics, start_metrics


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/produtos",
    tags=["Produtos"],
    responses={404: {"description": "Nao encontrado"}}
)


@router.post("/", response_model=ProdutoResponse, status_code=status.HTTP_201_CREATED)
def criar_produto(produto: ProdutoCreate, db: Session = Depends(get_db)):
    metrics = start_metrics()
    try:
        novo_produto = Produto(
            nome=produto.nome,
            descricao=produto.descricao,
            valor=produto.valor,
            quantidade=produto.quantidade
        )
        db.add(novo_produto)
        db.commit()
        db.refresh(novo_produto)
        return novo_produto
    finally:
        end_metrics(metrics, "criar_produto")


@router.get("/", response_model=list[ProdutoResponse])
def listar_produtos(db: Session = Depends(get_db)):
    metrics = start_metrics()
    try:
        produtos = db.query(Produto).all()
        return produtos
    finally:
        end_metrics(metrics, "listar_produtos")


@router.get("/busca/like", response_model=list[ProdutosBuscaResponse])
def buscar_produtos_like(
    termo: str = Query(..., min_length=1),
    limit: int = Query(10, ge=1),
    db: Session = Depends(get_db),
):
    metrics = start_metrics()
    logger.info("Endpoint iniciado: GET /produtos/busca/like")
    logger.info("[PRODUTOS] Busca LIKE iniciada | termo=%s | limit=%s", termo, limit)

    try:
        if not termo.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="O parametro termo e obrigatorio",
            )

        produtos = ProdutoService.buscar_produtos_like(termo=termo, limit=limit, db=db)
        logger.info(
            "[PRODUTOS] Busca LIKE finalizada | termo=%s | resultados=%s",
            termo,
            len(produtos),
        )
        return produtos
    except Exception as exc:
        logger.exception("[PRODUTOS] Erro na busca LIKE | termo=%s | erro=%s", termo, exc)
        raise
    finally:
        logger.info("Endpoint finalizado: GET /produtos/busca/like")
        end_metrics(metrics, "buscar_produtos_like")


@router.get("/{produto_id}", response_model=ProdutoResponse)
def obter_produto(produto_id: int, db: Session = Depends(get_db)):
    metrics = start_metrics()
    try:
        produto = db.query(Produto).filter(Produto.id == produto_id).first()
        if not produto:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Produto com ID {produto_id} nao encontrado"
            )
        return produto
    finally:
        end_metrics(metrics, "buscar_produto")


@router.put("/{produto_id}", response_model=ProdutoResponse)
def atualizar_produto(produto_id: int, produto_update: ProdutoUpdate, db: Session = Depends(get_db)):
    metrics = start_metrics()
    try:
        produto = db.query(Produto).filter(Produto.id == produto_id).first()
        if not produto:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Produto com ID {produto_id} nao encontrado"
            )

        if produto_update.nome is not None:
            produto.nome = produto_update.nome
        if produto_update.descricao is not None:
            produto.descricao = produto_update.descricao
        if produto_update.valor is not None:
            produto.valor = produto_update.valor
        if produto_update.quantidade is not None:
            produto.quantidade = produto_update.quantidade

        db.commit()
        db.refresh(produto)
        return produto
    finally:
        end_metrics(metrics, "atualizar_produto")


@router.delete("/{produto_id}", status_code=status.HTTP_204_NO_CONTENT)
def deletar_produto(produto_id: int, db: Session = Depends(get_db)):
    metrics = start_metrics()
    try:
        produto = db.query(Produto).filter(Produto.id == produto_id).first()
        if not produto:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Produto com ID {produto_id} nao encontrado"
            )

        db.delete(produto)
        db.commit()
    finally:
        end_metrics(metrics, "deletar_produto")
