from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class PedidoItem(BaseModel):
    produto_id: str = Field(..., min_length=1)
    quantidade: int = Field(..., gt=0)


class PedidoCreate(BaseModel):
    pessoa_id: str = Field(..., min_length=1)
    itens: list[PedidoItem] = Field(..., min_length=1)


class PedidoUpdate(BaseModel):
    pessoa_id: str | None = Field(None, min_length=1)
    itens: list[PedidoItem] | None = Field(None, min_length=1)


class PedidoResponse(BaseModel):
    id: str
    pessoa_id: str
    itens: list[PedidoItem]
    valor_total: float
    data_criacao: datetime
    metricas: dict[str, Any] | None = None
