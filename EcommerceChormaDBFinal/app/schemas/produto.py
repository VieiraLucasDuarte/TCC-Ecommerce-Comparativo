from pydantic import BaseModel, Field


class ProdutoBase(BaseModel):
    nome: str = Field(..., min_length=1)
    descricao: str = Field(..., min_length=1)
    preco: float = Field(..., gt=0)
    categoria: str = Field(..., min_length=1)
    estoque: int = Field(..., ge=0)


class ProdutoCreate(ProdutoBase):
    pass


class ProdutoUpdate(BaseModel):
    nome: str | None = Field(None, min_length=1)
    descricao: str | None = Field(None, min_length=1)
    preco: float | None = Field(None, gt=0)
    categoria: str | None = Field(None, min_length=1)
    estoque: int | None = Field(None, ge=0)


class ProdutoResponse(ProdutoBase):
    id: str


class ProdutoBuscaResponse(ProdutoResponse):
    score: float
