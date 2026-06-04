from dataclasses import dataclass, asdict


@dataclass
class Pessoa:
    id: str
    nome: str

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Pessoa":
        return cls(**data)

    def get_search_text(self) -> str:
        return self.nome

    def validate(self) -> bool:
        if not self.id or not isinstance(self.id, str):
            raise ValueError("Pessoa id must be a non-empty string")
        if not self.nome or not isinstance(self.nome, str):
            raise ValueError("Pessoa nome must be a non-empty string")
        return True

