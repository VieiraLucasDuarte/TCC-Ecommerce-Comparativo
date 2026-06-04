import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database.chroma import initialize_database
from app.routes import routers
from app.utils.metrics import ensure_metrics_file, print_metrics_path

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

app = FastAPI(
    title="E-commerce Vetorial ChromaDB API",
    description="API de e-commerce com ChromaDB local persistente",
    version="1.0.0",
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
    print_metrics_path()
    ensure_metrics_file()
    initialize_database()


@app.get("/")
async def root():
    return {"message": "E-commerce Vetorial ChromaDB API", "docs": "/docs", "health": "/health"}


@app.get("/health")
async def health_check():
    return {"status": "healthy", "banco": "ChromaDB"}


for router in routers:
    app.include_router(router)
