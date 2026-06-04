import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.services.seed_service import SeedService
from app.utils.metrics import end_metrics, start_metrics


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/seed",
    tags=["Seed"],
)


@router.post("/incluir-tudo/{quantidade}")
def incluir_tudo(quantidade: int, db: Session = Depends(get_db)):
    metrics = start_metrics()
    try:
        if quantidade <= 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A quantidade deve ser maior que zero",
            )
        return SeedService.incluir_tudo(db, quantidade)
    finally:
        end_metrics(metrics, "seed_incluir_tudo")


@router.delete("/limpar")
def limpar(db: Session = Depends(get_db)):
    metrics = start_metrics()
    try:
        return SeedService.limpar_base(db)
    finally:
        end_metrics(metrics, "seed_limpar")
