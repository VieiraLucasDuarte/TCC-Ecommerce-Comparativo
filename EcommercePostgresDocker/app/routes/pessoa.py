from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.encoders import jsonable_encoder
from sqlalchemy.orm import Session

from app.database import get_db
from app.metrics import iniciar_metricas, resposta_com_metricas
from app.models.pessoa import Pessoa
from app.schemas.pessoa import PessoaCreate, PessoaResponse, PessoaUpdate
from app.utils.metrics import end_metrics, start_metrics


router = APIRouter(prefix="/pessoas", tags=["Pessoas"])


@router.post("", status_code=status.HTTP_201_CREATED)
def criar_pessoa(pessoa_schema: PessoaCreate, db: Session = Depends(get_db)):
    metrics = start_metrics()
    inicio = iniciar_metricas()
    try:
        pessoa = Pessoa(nome=pessoa_schema.nome)
        db.add(pessoa)
        db.commit()
        db.refresh(pessoa)

        dados = PessoaResponse.model_validate(pessoa)
        print("ENDPOINT EXECUTADO", flush=True)
        return resposta_com_metricas(jsonable_encoder(dados), inicio)
    finally:
        end_metrics(metrics, "POST /pessoas", banco="PostgreSQL Docker")


@router.get("")
def listar_pessoas(db: Session = Depends(get_db)):
    metrics = start_metrics()
    inicio = iniciar_metricas()
    try:
        pessoas = db.query(Pessoa).order_by(Pessoa.id).all()
        dados = [PessoaResponse.model_validate(pessoa) for pessoa in pessoas]
        print("ENDPOINT EXECUTADO", flush=True)
        return resposta_com_metricas(jsonable_encoder(dados), inicio)
    finally:
        end_metrics(metrics, "GET /pessoas", banco="PostgreSQL Docker")


@router.get("/{pessoa_id}")
def buscar_pessoa(pessoa_id: int, db: Session = Depends(get_db)):
    metrics = start_metrics()
    inicio = iniciar_metricas()
    try:
        pessoa = db.query(Pessoa).filter(Pessoa.id == pessoa_id).first()
        if not pessoa:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Pessoa nao encontrada",
            )

        dados = PessoaResponse.model_validate(pessoa)
        print("ENDPOINT EXECUTADO", flush=True)
        return resposta_com_metricas(jsonable_encoder(dados), inicio)
    finally:
        end_metrics(metrics, "GET /pessoas/{pessoa_id}", banco="PostgreSQL Docker")


@router.put("/{pessoa_id}")
def atualizar_pessoa(
    pessoa_id: int,
    pessoa_schema: PessoaUpdate,
    db: Session = Depends(get_db),
):
    metrics = start_metrics()
    inicio = iniciar_metricas()
    try:
        pessoa = db.query(Pessoa).filter(Pessoa.id == pessoa_id).first()
        if not pessoa:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Pessoa nao encontrada",
            )

        pessoa.nome = pessoa_schema.nome
        db.commit()
        db.refresh(pessoa)

        dados = PessoaResponse.model_validate(pessoa)
        print("ENDPOINT EXECUTADO", flush=True)
        return resposta_com_metricas(jsonable_encoder(dados), inicio)
    finally:
        end_metrics(metrics, "PUT /pessoas/{pessoa_id}", banco="PostgreSQL Docker")


@router.delete("/{pessoa_id}")
def remover_pessoa(pessoa_id: int, db: Session = Depends(get_db)):
    metrics = start_metrics()
    inicio = iniciar_metricas()
    try:
        pessoa = db.query(Pessoa).filter(Pessoa.id == pessoa_id).first()
        if not pessoa:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Pessoa nao encontrada",
            )

        db.delete(pessoa)
        db.commit()

        print("ENDPOINT EXECUTADO", flush=True)
        return resposta_com_metricas({"mensagem": "Pessoa removida com sucesso"}, inicio)
    finally:
        end_metrics(metrics, "DELETE /pessoas/{pessoa_id}", banco="PostgreSQL Docker")
