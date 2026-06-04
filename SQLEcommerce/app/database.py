import logging
import os

from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL
from sqlalchemy.orm import declarative_base, sessionmaker


logger = logging.getLogger(__name__)

DB_SERVER = os.getenv("DB_SERVER", r"localhost\SQLEXPRESS")
DB_NAME = os.getenv("DB_NAME", "Ecommerce")
DB_USER = os.getenv("DB_USER", "").strip()
DB_PASSWORD = os.getenv("DB_PASSWORD", "").strip()
DB_DRIVER = os.getenv("DB_DRIVER", "ODBC Driver 17 for SQL Server")

query = {
    "driver": DB_DRIVER,
    "TrustServerCertificate": "yes",
}

if DB_USER and DB_PASSWORD:
    connection_url = URL.create(
        "mssql+pyodbc",
        username=DB_USER,
        password=DB_PASSWORD,
        host=DB_SERVER,
        database=DB_NAME,
        query=query,
    )
else:
    connection_url = URL.create(
        "mssql+pyodbc",
        host=DB_SERVER,
        database=DB_NAME,
        query={**query, "trusted_connection": "yes"},
    )

logger.info("[BANCO] Configurando conexao SQL Server local em %s/%s", DB_SERVER, DB_NAME)

engine = create_engine(
    connection_url,
    echo=os.getenv("SQLALCHEMY_ECHO", "false").lower() == "true",
    pool_size=10,
    max_overflow=20,
    pool_pre_ping=True,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

_database_ready = False


def test_connection():
    global _database_ready
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
            logger.info("[BANCO] OK: Conexao estabelecida com sucesso")
            _database_ready = True
            return True
    except Exception as exc:
        logger.exception("[BANCO] ERRO: Nao foi possivel conectar ao banco de dados: %s", exc)
        _database_ready = False
        return False


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def create_all_tables():
    try:
        Base.metadata.create_all(bind=engine)
        logger.info("[BANCO] OK: Tabelas criadas/verificadas")
    except Exception as exc:
        logger.exception("[BANCO] ERRO ao criar tabelas: %s", exc)
        raise
