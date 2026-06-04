from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.pessoa import Pessoa
from app.schemas.pessoa import PessoaCreate, PessoaUpdate, PessoaResponse
from app.utils.metrics import end_metrics, start_metrics

router = APIRouter(
    prefix="/pessoas",
    tags=["Pessoas"],
    responses={404: {"description": "Nao encontrado"}}
)


@router.post("/", response_model=PessoaResponse, status_code=status.HTTP_201_CREATED)
def criar_pessoa(pessoa: PessoaCreate, db: Session = Depends(get_db)):
    metrics = start_metrics()
    try:
        nova_pessoa = Pessoa(nome=pessoa.nome)
        db.add(nova_pessoa)
        db.commit()
        db.refresh(nova_pessoa)
        return nova_pessoa
    finally:
        end_metrics(metrics, "criar_pessoa")


@router.get("/", response_model=list[PessoaResponse])
def listar_pessoas(db: Session = Depends(get_db)):
    metrics = start_metrics()
    try:
        pessoas = db.query(Pessoa).all()
        return pessoas
    finally:
        end_metrics(metrics, "listar_pessoas")


@router.get("/{pessoa_id}", response_model=PessoaResponse)
def obter_pessoa(pessoa_id: int, db: Session = Depends(get_db)):
    metrics = start_metrics()
    try:
        pessoa = db.query(Pessoa).filter(Pessoa.id == pessoa_id).first()
        if not pessoa:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Pessoa com ID {pessoa_id} nao encontrada"
            )
        return pessoa
    finally:
        end_metrics(metrics, "buscar_pessoa")


@router.put("/{pessoa_id}", response_model=PessoaResponse)
def atualizar_pessoa(pessoa_id: int, pessoa_update: PessoaUpdate, db: Session = Depends(get_db)):
    metrics = start_metrics()
    try:
        pessoa = db.query(Pessoa).filter(Pessoa.id == pessoa_id).first()
        if not pessoa:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Pessoa com ID {pessoa_id} nao encontrada"
            )

        if pessoa_update.nome is not None:
            pessoa.nome = pessoa_update.nome

        db.commit()
        db.refresh(pessoa)
        return pessoa
    finally:
        end_metrics(metrics, "atualizar_pessoa")


@router.delete("/{pessoa_id}", status_code=status.HTTP_204_NO_CONTENT)
def deletar_pessoa(pessoa_id: int, db: Session = Depends(get_db)):
    metrics = start_metrics()
    try:
        pessoa = db.query(Pessoa).filter(Pessoa.id == pessoa_id).first()
        if not pessoa:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Pessoa com ID {pessoa_id} nao encontrada"
            )

        db.delete(pessoa)
        db.commit()
    finally:
        end_metrics(metrics, "deletar_pessoa")

