from fastapi import APIRouter, HTTPException, Query

from app.schemas.pedido import PedidoCreate, PedidoResponse, PedidoUpdate
from app.services.pedido_service import PedidoService
from app.utils.metrics import metric_aliases, monitor_metric

router = APIRouter(prefix="/pedidos", tags=["pedidos"])


@router.post("", response_model=PedidoResponse, status_code=201)
async def criar_pedido(pedido: PedidoCreate):
    pedido_criado = None
    with monitor_metric("POST /pedidos") as metricas:
        try:
            pedido_criado = PedidoService.criar(pedido.model_dump())
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    pedido_criado["metricas"] = metric_aliases(metricas)
    return pedido_criado


@router.put("/{pedido_id}", response_model=PedidoResponse)
async def atualizar_pedido(pedido_id: str, pedido: PedidoUpdate):
    with monitor_metric("PUT /pedidos/{id}"):
        try:
            atualizado = PedidoService.atualizar(pedido_id, pedido.model_dump())
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if atualizado is None:
            raise HTTPException(status_code=404, detail="Pedido não encontrado")
        return atualizado


@router.get("", response_model=list[PedidoResponse])
async def listar_pedidos(limit: int = Query(100, ge=1, le=1000)):
    with monitor_metric("GET /pedidos"):
        return PedidoService.listar(limit=limit)


@router.get("/{pedido_id}", response_model=PedidoResponse)
async def obter_pedido(pedido_id: str):
    with monitor_metric("GET /pedidos/{id}"):
        pedido = PedidoService.obter(pedido_id)
        if pedido is None:
            raise HTTPException(status_code=404, detail="Pedido não encontrado")
        return pedido
