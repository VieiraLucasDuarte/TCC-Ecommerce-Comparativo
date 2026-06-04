import os
from pathlib import Path

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import declarative_base, sessionmaker


BASE_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = os.getenv("ENV_FILE", ".env.local")


def load_env_file(path: Path) -> None:
    if not path.exists():
        return

    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


if not os.getenv("DATABASE_URL"):
    load_env_file(BASE_DIR / ENV_FILE)

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg2://postgres:123456@localhost:5432/ecommerce",
)

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def garantir_schema_relacional() -> None:
    inspector = inspect(engine)
    tabelas = set(inspector.get_table_names())

    with engine.begin() as conn:
        if "pedidos" in tabelas:
            colunas_pedidos = {coluna["name"] for coluna in inspector.get_columns("pedidos")}
            if "valor_total" not in colunas_pedidos:
                conn.execute(text("ALTER TABLE pedidos ADD COLUMN valor_total DOUBLE PRECISION"))
                if "valor" in colunas_pedidos:
                    conn.execute(text("UPDATE pedidos SET valor_total = valor"))
                else:
                    conn.execute(text("UPDATE pedidos SET valor_total = 0"))
                conn.execute(text("ALTER TABLE pedidos ALTER COLUMN valor_total SET NOT NULL"))

            if "data_criacao" not in colunas_pedidos:
                conn.execute(
                    text(
                        "ALTER TABLE pedidos "
                        "ADD COLUMN data_criacao TIMESTAMP WITHOUT TIME ZONE "
                        "DEFAULT CURRENT_TIMESTAMP NOT NULL"
                    )
                )

        if "pedido_itens" in tabelas:
            colunas_itens = {coluna["name"] for coluna in inspector.get_columns("pedido_itens")}
            if "valor_unitario" not in colunas_itens:
                conn.execute(
                    text(
                        "ALTER TABLE pedido_itens "
                        "ADD COLUMN valor_unitario DOUBLE PRECISION DEFAULT 0 NOT NULL"
                    )
                )

            if "valor_total_item" not in colunas_itens:
                conn.execute(
                    text(
                        "ALTER TABLE pedido_itens "
                        "ADD COLUMN valor_total_item DOUBLE PRECISION DEFAULT 0 NOT NULL"
                    )
                )

            if "nome_produto_historico" not in colunas_itens:
                conn.execute(
                    text(
                        "ALTER TABLE pedido_itens "
                        "ADD COLUMN nome_produto_historico VARCHAR DEFAULT '' NOT NULL"
                    )
                )

            conn.execute(
                text(
                    "UPDATE pedido_itens AS item "
                    "SET valor_unitario = produto.valor, "
                    "valor_total_item = produto.valor * item.quantidade, "
                    "nome_produto_historico = produto.nome "
                    "FROM produtos AS produto "
                    "WHERE item.id_produto = produto.id "
                    "AND (item.valor_unitario = 0 OR item.nome_produto_historico = '')"
                )
            )
