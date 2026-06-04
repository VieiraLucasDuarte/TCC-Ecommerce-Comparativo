from pydantic import BaseModel, Field
from typing import Optional


class PessoaBase(BaseModel):
    nome: str = Field(..., min_length=1, max_length=255, description="Nome da pessoa")


class PessoaCreate(PessoaBase):
    pass


class PessoaUpdate(BaseModel):
    nome: Optional[str] = Field(None, min_length=1, max_length=255, description="Nome da pessoa")


class PessoaResponse(PessoaBase):
    id: int = Field(..., description="ID da pessoa")

    class Config:
        from_attributes = True

