from pydantic import BaseModel, ConfigDict, Field


class PessoaBase(BaseModel):
    nome: str = Field(..., min_length=1)


class PessoaCreate(PessoaBase):
    pass


class PessoaUpdate(PessoaBase):
    pass


class PessoaResponse(PessoaBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
