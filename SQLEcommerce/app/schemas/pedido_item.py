from pydantic import BaseModel, Field


class PedidoItemResponse(BaseModel):
    id: int = Field(..., description="ID do item")
    id_pedido: int = Field(..., description="ID do pedido")
    id_produto: int = Field(..., description="ID do produto")
    quantidade: int = Field(..., description="Quantidade de itens")

    class Config:
        from_attributes = True

