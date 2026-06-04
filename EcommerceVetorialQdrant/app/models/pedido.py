from dataclasses import dataclass, asdict, field
from typing import List
from app.models.pedido_item import PedidoItem


@dataclass
class Pedido:
    id: str
    id_pessoa: str
    valor: float
    itens: List[PedidoItem] = field(default_factory=list)

    def to_dict(self) -> dict:
        data = asdict(self)
        # Convert itens to list of dicts if they are objects
        data['itens'] = [item.to_dict() if hasattr(item, 'to_dict') else item for item in self.itens]
        return data

    @classmethod
    def from_dict(cls, data: dict) -> "Pedido":
        itens = data.pop('itens', [])
        instance = cls(**data)
        instance.itens = [
            PedidoItem.from_dict(item) if isinstance(item, dict) else item
            for item in itens
        ]
        return instance

    def get_search_text(self) -> str:
        itens_text = ", ".join([f"produto_{item.id_produto}(qty={item.quantidade})" for item in self.itens])
        return f"Pedido {self.id} pessoa {self.id_pessoa}: {itens_text}"

    def validate(self) -> bool:
        """Validate pedido data."""
        if not self.id or not isinstance(self.id, str):
            raise ValueError("Pedido id must be a non-empty string")
        if not self.id_pessoa or not isinstance(self.id_pessoa, str):
            raise ValueError("Pedido id_pessoa must be a non-empty string")
        if not isinstance(self.valor, (int, float)) or self.valor < 0:
            raise ValueError("Pedido valor must be a non-negative number")
        if not isinstance(self.itens, list) or len(self.itens) == 0:
            raise ValueError("Pedido itens must be a non-empty list")

        # Validate each item
        for item in self.itens:
            if hasattr(item, 'validate'):
                item.validate()

        return True

