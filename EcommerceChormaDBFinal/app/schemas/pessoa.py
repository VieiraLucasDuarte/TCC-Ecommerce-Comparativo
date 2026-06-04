from pydantic import BaseModel, EmailStr, Field


class PessoaBase(BaseModel):
    nome: str = Field(..., min_length=1)
    email: EmailStr
    documento: str = Field(..., min_length=1)


class PessoaCreate(PessoaBase):
    pass


class PessoaResponse(PessoaBase):
    id: str
