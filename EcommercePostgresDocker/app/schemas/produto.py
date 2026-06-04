from pydantic import BaseModel, ConfigDict, Field


class ProdutoBase(BaseModel):
    nome: str = Field(..., min_length=1)
    descricao: str = Field(..., min_length=1)
    valor: float = Field(..., ge=0)
    quantidade: int = Field(..., ge=0)


class ProdutoCreate(ProdutoBase):
    pass


class ProdutoUpdate(ProdutoBase):
    pass


class ProdutoResponse(ProdutoBase):
    model_config = ConfigDict(from_attributes=True)

    id: int


class ProdutosBuscaResponse(ProdutoBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    score: float | None = None
