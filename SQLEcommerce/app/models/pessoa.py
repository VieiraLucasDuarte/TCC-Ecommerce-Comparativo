from sqlalchemy import Column, Integer, String
from app.database import Base


class Pessoa(Base):
    __tablename__ = "pessoas"

    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    nome = Column(String(255), nullable=False, index=True)

