import logging
import os

from fastapi import FastAPI

from app.database import Base, engine, garantir_schema_relacional
from app.logging_config import configure_logging
from app.models import Pedido, PedidoItem, Pessoa, Produto
from app.routes import pedido, pessoa, produto
from app.routes.testes import router as testes_router
from app.utils.metrics import end_metrics, get_docker_debug_info, start_metrics


configure_logging()
logger = logging.getLogger(__name__)

Base.metadata.create_all(bind=engine)
garantir_schema_relacional()
logger.info("Tabelas verificadas/criadas no PostgreSQL")

app = FastAPI(title="API E-commerce", version="1.0.0")


@app.on_event("startup")
def log_docker_socket_status():
    print(
        "Docker socket existe:",
        os.path.exists("/var/run/docker.sock"),
        flush=True,
    )

app.include_router(pessoa.router)
app.include_router(produto.router)
app.include_router(pedido.router)
app.include_router(testes_router)


@app.get("/")
def root():
    metrics = start_metrics()
    try:
        logger.info("Endpoint GET / executado")
        print("ENDPOINT EXECUTADO", flush=True)
        return {"mensagem": "API de e-commerce rodando"}
    finally:
        end_metrics(metrics, "GET /", banco="PostgreSQL Docker")


@app.get("/debug/teste-csv")
def debug_teste_csv():
    metrics = start_metrics()
    try:
        logger.info("Endpoint GET /debug/teste-csv executado")
        print("ENDPOINT EXECUTADO", flush=True)
        return {"mensagem": "Endpoint de teste CSV executado com sucesso"}
    finally:
        end_metrics(metrics, "GET /debug/teste-csv", banco="PostgreSQL Docker")


@app.get("/debug/docker")
def debug_docker():
    metrics = start_metrics()
    try:
        logger.info("Endpoint GET /debug/docker executado")
        return get_docker_debug_info()
    finally:
        end_metrics(metrics, "GET /debug/docker", banco="PostgreSQL Docker")
