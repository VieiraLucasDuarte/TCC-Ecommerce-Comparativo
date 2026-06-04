from sqlalchemy import Column, Integer, String, Float
from app.database import Base


class Produto(Base):
    __tablename__ = "produtos"

    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    nome = Column(String(255), nullable=False, index=True)
    descricao = Column(String(500), nullable=True)
    valor = Column(Float, nullable=False)
    quantidade = Column(Integer, nullable=False, default=0)

