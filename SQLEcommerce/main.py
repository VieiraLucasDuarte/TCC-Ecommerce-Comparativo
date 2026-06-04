import logging
import time

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.logging_config import setup_logging


setup_logging()

from app import models  # noqa: E402,F401
from app.database import create_all_tables, engine, test_connection  # noqa: E402
from app.routes import pedido, pessoa, produto, seed, testes  # noqa: E402
from app.utils.metrics import end_metrics, start_metrics  # noqa: E402


logger = logging.getLogger(__name__)

app = FastAPI(
    title="E-commerce API",
    description="API de e-commerce com FastAPI, SQLAlchemy e SQL Server local",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    start_time = time.perf_counter()
    logger.info("Endpoint iniciado: %s %s", request.method, request.url.path)

    try:
        response = await call_next(request)
    except Exception as exc:
        elapsed_ms = (time.perf_counter() - start_time) * 1000
        logger.exception(
            "Excecao completa no endpoint %s %s apos %.2f ms: %s",
            request.method,
            request.url.path,
            elapsed_ms,
            exc,
        )
        return JSONResponse(
            status_code=500,
            content={"detail": "Erro interno do servidor"},
        )

    elapsed_ms = (time.perf_counter() - start_time) * 1000
    logger.info(
        "Endpoint finalizado: %s %s | status=%s | tempo=%.2f ms",
        request.method,
        request.url.path,
        response.status_code,
        elapsed_ms,
    )
    return response


@app.on_event("startup")
def on_startup():
    logger.info("[STARTUP] Iniciando E-commerce API")
    if not test_connection():
        logger.error("[STARTUP] Banco indisponivel durante inicializacao")
        return

    create_all_tables()
    logger.info("[STARTUP] Aplicacao pronta")


@app.on_event("shutdown")
def on_shutdown():
    logger.info("[SHUTDOWN] Encerrando E-commerce API")


app.include_router(pessoa.router)
app.include_router(produto.router)
app.include_router(pedido.router)
app.include_router(seed.router)
app.include_router(testes.router)


@app.get("/")
def read_root():
    metrics = start_metrics()
    try:
        return {
            "message": "Bem-vindo a E-commerce API",
            "docs": "http://localhost:8000/docs",
            "status": "servidor ativo",
            "database": "SQL Local",
            "endpoints": {
                "pessoas": "http://localhost:8000/docs#/Pessoas",
                "produtos": "http://localhost:8000/docs#/Produtos",
                "pedidos": "http://localhost:8000/docs#/Pedidos",
                "seed": "http://localhost:8000/docs#/Seed",
            },
        }
    finally:
        end_metrics(metrics, "root")


@app.get("/health")
def health_check():
    metrics = start_metrics()
    try:
        with engine.connect():
            return {
                "status": "ok",
                "database": "conectado",
            }
    except Exception as exc:
        logger.exception("Erro no health check: %s", exc)
        return {
            "status": "servidor_ok_banco_indisponivel",
            "database": "desconectado",
            "error": "Banco SQL local indisponivel",
        }
    finally:
        end_metrics(metrics, "health")


if __name__ == "__main__":
    import uvicorn

    logger.info("[START] Iniciando servidor FastAPI via python main.py")
    uvicorn.run(app, host="0.0.0.0", port=8000)
