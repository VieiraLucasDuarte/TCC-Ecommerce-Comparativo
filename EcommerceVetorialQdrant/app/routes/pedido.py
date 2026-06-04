from fastapi import APIRouter, HTTPException
from app.services.pedido_service import PedidoService
from app.schemas.pedido import PedidoCreate, PedidoUpdate, PedidoResponse, PedidoItemResponse, PedidoUpdateResponse, PedidoCreateResponse
from typing import List
import logging
from app.utils.metrics import start_metrics, end_metrics, finish_metrics


logger = logging.getLogger(__name__)

router = APIRouter(prefix="/pedidos", tags=["pedidos"])


@router.post("", response_model=PedidoCreateResponse, status_code=201)
async def criar_pedido(pedido_data: PedidoCreate):
    logger.info("Endpoint iniciado: POST /pedidos")
    metrics = start_metrics()
    try:
        pedido = PedidoService.criar_pedido(
            id_pessoa=pedido_data.id_pessoa,
            itens_data=[item.model_dump() for item in pedido_data.itens]
        )
        pedido_response = PedidoResponse(
            id=pedido.id,
            id_pessoa=pedido.id_pessoa,
            valor=pedido.valor,
            itens=[PedidoItemResponse(id_produto=item.id_produto, quantidade=item.quantidade) for item in pedido.itens]
        )
        return PedidoCreateResponse(
            **pedido_response.model_dump(),
            metricas=finish_metrics(metrics, "POST /pedidos", banco="Qdrant Docker"),
        )
    except ValueError as e:
        logger.warning("Validation error creating pedido: %s", e, exc_info=True)
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.exception("Unexpected error creating pedido: %s", e)
        raise HTTPException(status_code=500, detail="Erro inesperado ao criar pedido")
    finally:
        logger.info("Finally executado: POST /pedidos")
        if not metrics.get("finished"):
            end_metrics(metrics, "POST /pedidos", banco="Qdrant Docker")


@router.get("/{pedido_id}", response_model=PedidoResponse)
async def obter_pedido(pedido_id: str):
    logger.info("🟢 Endpoint iniciado: GET /pedidos/{pedido_id}")
    metrics = start_metrics()
    try:
        pedido = PedidoService.obter_pedido(pedido_id)
        if not pedido:
            raise HTTPException(status_code=404, detail="Pedido not found")
        return PedidoResponse(
            id=pedido.id,
            id_pessoa=pedido.id_pessoa,
            valor=pedido.valor,
            itens=[PedidoItemResponse(id_produto=item.id_produto, quantidade=item.quantidade) for item in pedido.itens]
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Unexpected error getting pedido: %s", e)
        raise HTTPException(status_code=500, detail="Erro inesperado ao buscar pedido")
    finally:
        logger.info("⏹️ Finally executado: GET /pedidos/{pedido_id}")
        end_metrics(metrics, "GET /pedidos/{pedido_id}", banco="Qdrant Docker")


@router.put("/{pedido_id}", response_model=PedidoUpdateResponse, status_code=200)
async def atualizar_pedido(pedido_id: str, pedido_data: PedidoUpdate):
    logger.info("🟢 Endpoint iniciado: PUT /pedidos/{pedido_id}")
    metrics = start_metrics()
    try:
        pedido = PedidoService.atualizar_pedido(
            pedido_id=pedido_id,
            itens_data=[item.model_dump() for item in pedido_data.itens]
        )
        if not pedido:
            raise HTTPException(status_code=404, detail="Pedido not found")
        return PedidoUpdateResponse(
            message="Pedido atualizado com sucesso",
            pedido=PedidoResponse(
                id=pedido.id,
                id_pessoa=pedido.id_pessoa,
                valor=pedido.valor,
                itens=[PedidoItemResponse(id_produto=item.id_produto, quantidade=item.quantidade) for item in pedido.itens]
            )
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.exception("Unexpected error updating pedido: %s", e)
        raise HTTPException(status_code=500, detail="Erro inesperado ao atualizar pedido")
    finally:
        logger.info("⏹️ Finally executado: PUT /pedidos/{pedido_id}")
        end_metrics(metrics, "PUT /pedidos/{pedido_id}", banco="Qdrant Docker")


@router.get("", response_model=List[PedidoResponse])
async def listar_pedidos():
    logger.info("🟢 Endpoint iniciado: GET /pedidos")
    metrics = start_metrics()
    try:
        pedidos = PedidoService.listar_pedidos()
        return [
            PedidoResponse(
                id=p.id,
                id_pessoa=p.id_pessoa,
                valor=p.valor,
                itens=[PedidoItemResponse(id_produto=item.id_produto, quantidade=item.quantidade) for item in p.itens]
            )
            for p in pedidos
        ]
    except Exception as e:
        logger.exception("Unexpected error listing pedidos: %s", e)
        raise HTTPException(status_code=500, detail="Erro inesperado ao listar pedidos")
    finally:
        logger.info("⏹️ Finally executado: GET /pedidos")
        end_metrics(metrics, "GET /pedidos", banco="Qdrant Docker")


@router.get("/pessoa/{pessoa_id}", response_model=List[PedidoResponse])
async def listar_pedidos_pessoa(pessoa_id: str):
    logger.info("🟢 Endpoint iniciado: GET /pedidos/pessoa/{pessoa_id}")
    metrics = start_metrics()
    try:
        pedidos = PedidoService.listar_pedidos_pessoa(pessoa_id)
        return [
            PedidoResponse(
                id=p.id,
                id_pessoa=p.id_pessoa,
                valor=p.valor,
                itens=[PedidoItemResponse(id_produto=item.id_produto, quantidade=item.quantidade) for item in p.itens]
            )
            for p in pedidos
        ]
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.exception("Unexpected error listing pedidos by pessoa: %s", e)
        raise HTTPException(status_code=500, detail="Erro inesperado ao listar pedidos da pessoa")
    finally:
        logger.info("⏹️ Finally executado: GET /pedidos/pessoa/{pessoa_id}")
        end_metrics(metrics, "GET /pedidos/pessoa/{pessoa_id}", banco="Qdrant Docker")


@router.delete("/{pedido_id}", status_code=204)
async def deletar_pedido(pedido_id: str):
    logger.info("🟢 Endpoint iniciado: DELETE /pedidos/{pedido_id}")
    metrics = start_metrics()
    try:
        success = PedidoService.deletar_pedido(pedido_id)
        if not success:
            raise HTTPException(status_code=404, detail="Pedido not found")
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Unexpected error deleting pedido: %s", e)
        raise HTTPException(status_code=500, detail="Erro inesperado ao deletar pedido")
    finally:
        logger.info("⏹️ Finally executado: DELETE /pedidos/{pedido_id}")
        end_metrics(metrics, "DELETE /pedidos/{pedido_id}", banco="Qdrant Docker")

