from dataclasses import dataclass, asdict
from typing import Optional


@dataclass
class Produto:
    id: str
    nome: str
    descricao: str
    valor: float
    quantidade: int

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Produto":
        produto_fields = {
            "id": data.get("id"),
            "nome": data.get("nome"),
            "descricao": data.get("descricao"),
            "valor": data.get("valor"),
            "quantidade": data.get("quantidade"),
        }
        return cls(**produto_fields)

    def get_search_text(self) -> str:
        if self.valor <= 100:
            faixa_preco = "barato economico baixo custo acessivel"
        elif self.valor <= 1000:
            faixa_preco = "preco medio custo intermediario"
        else:
            faixa_preco = "premium caro alto valor"

        return (
            f"produto {self.nome}. "
            f"descricao {self.descricao}. "
            f"preco {self.valor:.2f}. "
            f"{faixa_preco}."
        )

    def validate(self) -> bool:
        if not self.id or not isinstance(self.id, str):
            raise ValueError("Produto id must be a non-empty string")
        if not self.nome or not isinstance(self.nome, str):
            raise ValueError("Produto nome must be a non-empty string")
        if not self.descricao or not isinstance(self.descricao, str):
            raise ValueError("Produto descricao must be a non-empty string")
        if not isinstance(self.valor, (int, float)) or self.valor < 0:
            raise ValueError("Produto valor must be a non-negative number")
        if not isinstance(self.quantidade, int) or self.quantidade < 0:
            raise ValueError("Produto quantidade must be a non-negative integer")
        return True

