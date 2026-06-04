from pydantic import BaseModel, Field
from typing import Any, List


class PedidoItemCreate(BaseModel):
    id_produto: str = Field(..., min_length=1, description="ID do produto")
    quantidade: int = Field(..., gt=0, description="Quantidade do produto")

    model_config = {
        "json_schema_extra": {
            "example": {
                "id_produto": "prod_1",
                "quantidade": 2
            }
        }
    }


class PedidoItemResponse(BaseModel):
    id_produto: str
    quantidade: int

    model_config = {
        "json_schema_extra": {
            "example": {
                "id_produto": "prod_1",
                "quantidade": 2
            }
        }
    }


class PedidoCreate(BaseModel):
    id_pessoa: str = Field(..., min_length=1, description="ID da pessoa")
    itens: List[PedidoItemCreate] = Field(..., min_items=1, description="Lista de itens do pedido")

    model_config = {
        "json_schema_extra": {
            "example": {
                "id_pessoa": "pes_1",
                "itens": [
                    {"id_produto": "prod_1", "quantidade": 2},
                    {"id_produto": "prod_2", "quantidade": 1}
                ]
            }
        }
    }


class PedidoResponse(BaseModel):
    id: str
    id_pessoa: str
    valor: float
    itens: List[PedidoItemResponse]

    model_config = {
        "json_schema_extra": {
            "example": {
                "id": "ped_1",
                "id_pessoa": "pes_1",
                "valor": 7200.00,
                "itens": [
                    {"id_produto": "prod_1", "quantidade": 2},
                    {"id_produto": "prod_2", "quantidade": 1}
                ]
            }
        }
    }


class PedidoCreateResponse(PedidoResponse):
    metricas: dict[str, Any]


class PedidoUpdate(BaseModel):
    itens: List[PedidoItemCreate] = Field(..., min_items=1, description="Lista atualizada de itens do pedido")

    model_config = {
        "json_schema_extra": {
            "example": {
                "itens": [
                    {"id_produto": "prod_1", "quantidade": 3},
                    {"id_produto": "prod_2", "quantidade": 2}
                ]
            }
        }
    }


class PedidoUpdateResponse(BaseModel):
    message: str
    pedido: PedidoResponse
