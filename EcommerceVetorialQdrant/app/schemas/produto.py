from pydantic import BaseModel, Field
from typing import Optional


class ProdutoCreate(BaseModel):
    nome: str = Field(..., min_length=1, description="Nome do produto")
    descricao: str = Field(..., min_length=1, description="Descrição do produto")
    valor: float = Field(..., gt=0, description="Valor do produto")
    quantidade: int = Field(..., ge=0, description="Quantidade em estoque")

    model_config = {
        "json_schema_extra": {
            "example": {
                "nome": "Notebook",
                "descricao": "Notebook de alta performance",
                "valor": 3500.00,
                "quantidade": 10
            }
        }
    }


class ProdutoUpdate(BaseModel):
    nome: Optional[str] = Field(None, min_length=1, description="Nome do produto")
    descricao: Optional[str] = Field(None, min_length=1, description="Descrição do produto")
    valor: Optional[float] = Field(None, gt=0, description="Valor do produto")
    quantidade: Optional[int] = Field(None, ge=0, description="Quantidade em estoque")

    model_config = {
        "json_schema_extra": {
            "example": {
                "nome": "Notebook Premium",
                "valor": 3800.00
            }
        }
    }


class ProdutoResponse(BaseModel):
    id: str
    nome: str
    descricao: str
    valor: float
    quantidade: int

    model_config = {
        "json_schema_extra": {
            "example": {
                "id": "prod_1",
                "nome": "Notebook",
                "descricao": "Notebook de alta performance",
                "valor": 3500.00,
                "quantidade": 10
            }
        }
    }


class ProdutosBuscaResponse(BaseModel):
    id: str
    nome: str
    descricao: str
    valor: float
    quantidade: int
    score: float = Field(..., description="Score de similaridade da busca")

    model_config = {
        "json_schema_extra": {
            "example": {
                "id": "prod_1",
                "nome": "Notebook",
                "descricao": "Notebook de alta performance",
                "valor": 3500.00,
                "quantidade": 10,
                "score": 0.95
            }
        }
    }
