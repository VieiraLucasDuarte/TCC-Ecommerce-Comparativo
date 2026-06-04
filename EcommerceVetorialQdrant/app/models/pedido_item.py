from dataclasses import dataclass, asdict


@dataclass
class PedidoItem:
    id_produto: str
    quantidade: int

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "PedidoItem":
        return cls(**data)

    def validate(self) -> bool:
        if not self.id_produto or not isinstance(self.id_produto, str):
            raise ValueError("PedidoItem id_produto must be a non-empty string")
        if not isinstance(self.quantidade, int) or self.quantidade <= 0:
            raise ValueError("PedidoItem quantidade must be a positive integer")
        return True

