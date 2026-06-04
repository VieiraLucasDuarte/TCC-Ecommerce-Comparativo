from fastapi import APIRouter, HTTPException, Query

from app.schemas.produto import ProdutoBuscaResponse, ProdutoCreate, ProdutoResponse, ProdutoUpdate
from app.services.produto_service import ProdutoService
from app.utils.metrics import monitor_metric

router = APIRouter(prefix="/produtos", tags=["produtos"])


@router.post("", response_model=ProdutoResponse, status_code=201)
async def criar_produto(produto: ProdutoCreate):
    with monitor_metric("POST /produtos"):
        return ProdutoService.criar(produto.model_dump())


@router.put("/{produto_id}", response_model=ProdutoResponse)
async def atualizar_produto(produto_id: str, produto: ProdutoUpdate):
    with monitor_metric("PUT /produtos/{id}"):
        atualizado = ProdutoService.atualizar(produto_id, produto.model_dump())
        if atualizado is None:
            raise HTTPException(status_code=404, detail="Produto não encontrado")
        return atualizado


@router.get("", response_model=list[ProdutoResponse])
async def listar_produtos(limit: int = Query(100, ge=1, le=1000)):
    with monitor_metric("GET /produtos"):
        return ProdutoService.listar(limit=limit)


@router.get("/busca", response_model=list[ProdutoBuscaResponse])
async def buscar_produtos(termo: str = Query(..., min_length=1), n_results: int = Query(10, ge=1, le=50)):
    with monitor_metric("GET /produtos/busca"):
        return ProdutoService.buscar(termo, n_results=n_results)


@router.get("/{produto_id}", response_model=ProdutoResponse)
async def obter_produto(produto_id: str):
    with monitor_metric("GET /produtos/{id}"):
        produto = ProdutoService.obter(produto_id)
        if produto is None:
            raise HTTPException(status_code=404, detail="Produto não encontrado")
        return produto
