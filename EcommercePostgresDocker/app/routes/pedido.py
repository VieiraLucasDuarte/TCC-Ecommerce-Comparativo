import logging

from fastapi import APIRouter, Depends, status
from fastapi.encoders import jsonable_encoder
from sqlalchemy.orm import Session

from app.database import get_db
from app.metrics import iniciar_metricas, resposta_com_metricas
from app.schemas.pedido import PedidoCreate, PedidoResponse, PedidoUpdate
from app.services import pedido_service
from app.utils.metrics import end_metrics, start_metrics


logger = logging.getLogger(__name__)
router = APIRouter(prefix="/pedidos", tags=["Pedidos"])


@router.post("", status_code=status.HTTP_201_CREATED)
def criar_pedido(pedido_schema: PedidoCreate, db: Session = Depends(get_db)):
    metrics = start_metrics()
    inicio = iniciar_metricas()
    try:
        pedido = pedido_service.criar_pedido(db, pedido_schema)
        dados = PedidoResponse.model_validate(pedido)
        print("ENDPOINT EXECUTADO", flush=True)
        return resposta_com_metricas(jsonable_encoder(dados), inicio)
    finally:
        end_metrics(metrics, "POST /pedidos", banco="PostgreSQL Docker")


@router.get("")
def listar_pedidos(db: Session = Depends(get_db)):
    metrics = start_metrics()
    inicio = iniciar_metricas()
    try:
        pedidos = pedido_service.listar_pedidos(db)
        dados = [PedidoResponse.model_validate(pedido) for pedido in pedidos]
        print("ENDPOINT EXECUTADO", flush=True)
        return resposta_com_metricas(jsonable_encoder(dados), inicio)
    finally:
        end_metrics(metrics, "GET /pedidos", banco="PostgreSQL Docker")


@router.get("/{pedido_id}")
def buscar_pedido(pedido_id: int, db: Session = Depends(get_db)):
    metrics = start_metrics()
    inicio = iniciar_metricas()
    try:
        pedido = pedido_service.buscar_pedido_por_id(db, pedido_id)
        dados = PedidoResponse.model_validate(pedido)
        print("ENDPOINT EXECUTADO", flush=True)
        return resposta_com_metricas(jsonable_encoder(dados), inicio)
    finally:
        end_metrics(metrics, "GET /pedidos/{pedido_id}", banco="PostgreSQL Docker")


@router.put("/{pedido_id}")
def atualizar_pedido(
    pedido_id: int,
    pedido_schema: PedidoUpdate,
    db: Session = Depends(get_db),
):
    metrics = start_metrics()
    inicio = iniciar_metricas()
    logger.info("Endpoint iniciado: PUT /pedidos/{pedido_id}")

    try:
        pedido = pedido_service.atualizar_pedido(
            pedido_id=pedido_id,
            itens_data=pedido_schema.itens,
            db=db,
        )
        dados = PedidoResponse.model_validate(pedido)
        print("ENDPOINT EXECUTADO", flush=True)
        return resposta_com_metricas(jsonable_encoder(dados), inicio)
    except Exception:
        logger.exception("Erro no endpoint PUT /pedidos/{pedido_id}")
        raise
    finally:
        logger.info("Finalizacao do endpoint: PUT /pedidos/{pedido_id}")
        end_metrics(
            metrics,
            "PUT /pedidos/{pedido_id}",
            banco="PostgreSQL Docker",
        )
