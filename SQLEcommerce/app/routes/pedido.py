import logging

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session
from app.database import get_db
from app.schemas.pedido import PedidoCreate, PedidoResponse, PedidoUpdate
from app.services.pedido_service import PedidoService
from app.utils.metrics import end_metrics, start_metrics


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/pedidos",
    tags=["Pedidos"],
    responses={404: {"description": "Nao encontrado"}}
)


@router.post("/", response_model=PedidoResponse, status_code=status.HTTP_201_CREATED)
def criar_pedido(pedido: PedidoCreate, db: Session = Depends(get_db)):
    metrics = start_metrics()
    try:
        return PedidoService.criar_pedido(db, pedido)
    finally:
        end_metrics(metrics, "criar_pedido")


@router.get("/", response_model=list[PedidoResponse])
def listar_pedidos(db: Session = Depends(get_db)):
    metrics = start_metrics()
    try:
        return PedidoService.listar_pedidos(db)
    finally:
        end_metrics(metrics, "listar_pedidos")


@router.get("/{pedido_id}", response_model=PedidoResponse)
def obter_pedido(pedido_id: int, db: Session = Depends(get_db)):
    metrics = start_metrics()
    try:
        return PedidoService.obter_pedido(db, pedido_id)
    finally:
        end_metrics(metrics, "buscar_pedido")


@router.put("/{pedido_id}", response_model=PedidoResponse)
def atualizar_pedido(pedido_id: int, pedido_data: PedidoUpdate, db: Session = Depends(get_db)):
    metrics = start_metrics()
    logger.info("🟢 Endpoint iniciado: PUT /pedidos/{pedido_id}")

    try:
        pedido_atualizado = PedidoService.atualizar_pedido(pedido_id, pedido_data, db)
        logger.info(
            "[PEDIDOS] Pedido atualizado com sucesso | id=%s | valor_total=%.2f",
            pedido_atualizado.id,
            pedido_atualizado.valor,
        )
        return pedido_atualizado
    except Exception as exc:
        logger.exception("[PEDIDOS] Erro no endpoint de atualizar pedido | id=%s | erro=%s", pedido_id, exc)
        raise
    finally:
        end_metrics(metrics, "atualizar_pedido")


@router.delete("/{pedido_id}", status_code=status.HTTP_204_NO_CONTENT)
def deletar_pedido(pedido_id: int, db: Session = Depends(get_db)):
    metrics = start_metrics()
    try:
        PedidoService.deletar_pedido(db, pedido_id)
    finally:
        end_metrics(metrics, "deletar_pedido")

