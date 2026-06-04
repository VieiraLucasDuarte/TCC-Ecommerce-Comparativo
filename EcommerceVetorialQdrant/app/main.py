from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import logging

from app.database import initialize_database

from app.routes.produto import router as produto_router
from app.routes.pessoa import router as pessoa_router
from app.routes.pedido import router as pedido_router
from app.routes.testes import router as testes_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)

logger = logging.getLogger(__name__)

app = FastAPI(
    title="E-commerce Vetorial Qdrant API",
    description="API de e-commerce com embeddings vetoriais usando Qdrant",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
async def startup_event():
    try:
        logger.info("Starting up E-commerce API...")

        initialize_database()

        logger.info("Database initialized successfully")

    except Exception as e:
        logger.error(f"Error during startup: {str(e)}")
        raise


@app.on_event("shutdown")
async def shutdown_event():
    logger.info("Shutting down E-commerce API...")


@app.get("/")
async def root():
    return {
        "message": "E-commerce Vetorial Qdrant API",
        "version": "1.0.0",
        "docs": "/docs",
        "health": "/health"
    }


@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "E-commerce API"
    }


app.include_router(produto_router)
app.include_router(pessoa_router)
app.include_router(pedido_router)
app.include_router(testes_router)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=False,
        log_level="info"
    )
