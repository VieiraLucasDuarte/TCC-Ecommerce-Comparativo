from pydantic import BaseModel, ConfigDict, Field


class PedidoItemCreate(BaseModel):
    id_produto: int
    quantidade: int = Field(..., gt=0)


class PedidoCreate(BaseModel):
    id_pessoa: int
    itens: list[PedidoItemCreate] = Field(..., min_length=1)


class PedidoUpdate(BaseModel):
    itens: list[PedidoItemCreate] = Field(..., min_length=1)


class PedidoItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    id_pedido: int
    id_produto: int
    quantidade: int
    valor_unitario: float
    valor_total_item: float
    nome_produto_historico: str


class PedidoResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    id_pessoa: int
    valor_total: float
    valor: float
    itens: list[PedidoItemResponse] = []
