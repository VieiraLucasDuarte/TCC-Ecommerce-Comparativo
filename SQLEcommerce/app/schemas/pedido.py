from pydantic import BaseModel, Field
from typing import List


class PedidoItemCreate(BaseModel):
    id_produto: int = Field(..., description="ID do produto")
    quantidade: int = Field(..., gt=0, description="Quantidade de itens")


class PedidoItemResponse(BaseModel):
    id: int = Field(..., description="ID do item")
    id_pedido: int = Field(..., description="ID do pedido")
    id_produto: int = Field(..., description="ID do produto")
    quantidade: int = Field(..., description="Quantidade de itens")

    class Config:
        from_attributes = True


class PedidoBase(BaseModel):
    id_pessoa: int = Field(..., description="ID da pessoa")


class PedidoCreate(PedidoBase):
    itens: List[PedidoItemCreate] = Field(..., min_items=1, description="Lista de itens do pedido")


class PedidoUpdate(BaseModel):
    itens: List[PedidoItemCreate] = Field(..., min_items=1, description="Nova lista de itens do pedido")


class PedidoResponse(PedidoBase):
    id: int = Field(..., description="ID do pedido")
    valor: float = Field(..., description="Valor total do pedido")
    itens: List[PedidoItemResponse] = Field(default_factory=list, description="Itens do pedido")

    class Config:
        from_attributes = True

