#!/usr/bin/env python
"""Script opcional para criar as tabelas no SQL Server local configurado."""

from app.database import Base, engine


def criar_banco():
    """Cria as tabelas no banco SQL local configurado."""
    print("[SETUP] Criando tabelas no SQL Server local...")

    try:
        Base.metadata.create_all(bind=engine)
        print("[SETUP] OK: Tabelas criadas/verificadas com sucesso")
        return True
    except Exception as exc:
        print(f"[SETUP] ERRO: {exc}")
        print("[INFO] Verifique se o SQL Server local esta rodando e se o banco Ecommerce existe.")
        return False


if __name__ == "__main__":
    criar_banco()
