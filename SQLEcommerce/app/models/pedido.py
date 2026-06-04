from sqlalchemy import Column, Integer, Float, ForeignKey
from sqlalchemy.orm import relationship
from app.database import Base


class Pedido(Base):
    __tablename__ = "pedidos"

    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    id_pessoa = Column(Integer, ForeignKey("pessoas.id"), nullable=False, index=True)
    valor = Column(Float, nullable=False, default=0)

    pessoa = relationship("Pessoa")
    itens = relationship("PedidoItem", back_populates="pedido")

