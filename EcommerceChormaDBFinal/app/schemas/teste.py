from pydantic import BaseModel, Field


class PopularRequest(BaseModel):
    quantidade_produtos: int = Field(10000, ge=0)
    quantidade_pessoas: int = Field(10000, ge=0)
    quantidade_pedidos: int = Field(10000, ge=0)
