from pydantic import BaseModel, Field
from typing import Optional


class ProdutoBase(BaseModel):
    nome: str = Field(..., min_length=1, max_length=255, description="Nome do produto")
    descricao: Optional[str] = Field(None, max_length=500, description="Descricao do produto")
    valor: float = Field(..., gt=0, description="Valor do produto")
    quantidade: int = Field(..., ge=0, description="Quantidade em estoque")


class ProdutoCreate(ProdutoBase):
    pass


class ProdutoUpdate(BaseModel):
    nome: Optional[str] = Field(None, min_length=1, max_length=255)
    descricao: Optional[str] = Field(None, max_length=500)
    valor: Optional[float] = Field(None, gt=0)
    quantidade: Optional[int] = Field(None, ge=0)


class ProdutoResponse(ProdutoBase):
    id: int = Field(..., description="ID do produto")

    class Config:
        from_attributes = True


class ProdutosBuscaResponse(BaseModel):
    id: int
    nome: str
    descricao: Optional[str] = None
    valor: float
    quantidade: int

    class Config:
        from_attributes = True

