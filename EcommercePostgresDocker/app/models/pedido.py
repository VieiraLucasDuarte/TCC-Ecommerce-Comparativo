from datetime import datetime

from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer
from sqlalchemy.orm import relationship

from app.database import Base


class Pedido(Base):
    __tablename__ = "pedidos"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    id_pessoa = Column(Integer, ForeignKey("pessoas.id"), nullable=False)
    valor_legacy = Column("valor", Float, nullable=True)
    valor_total = Column(Float, nullable=False)
    data_criacao = Column(DateTime, nullable=False, default=datetime.utcnow)

    pessoa = relationship("Pessoa", back_populates="pedidos")
    itens = relationship("PedidoItem", back_populates="pedido", cascade="all, delete-orphan")

    @property
    def valor(self) -> float:
        return self.valor_total
