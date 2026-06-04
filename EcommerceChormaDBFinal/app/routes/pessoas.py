from fastapi import APIRouter, HTTPException, Query

from app.schemas.pessoa import PessoaCreate, PessoaResponse
from app.services.pessoa_service import PessoaService
from app.utils.metrics import monitor_metric

router = APIRouter(prefix="/pessoas", tags=["pessoas"])


@router.post("", response_model=PessoaResponse, status_code=201)
async def criar_pessoa(pessoa: PessoaCreate):
    with monitor_metric("POST /pessoas"):
        return PessoaService.criar(pessoa.model_dump())


@router.get("", response_model=list[PessoaResponse])
async def listar_pessoas(limit: int = Query(100, ge=1, le=1000)):
    with monitor_metric("GET /pessoas"):
        return PessoaService.listar(limit=limit)


@router.get("/{pessoa_id}", response_model=PessoaResponse)
async def obter_pessoa(pessoa_id: str):
    with monitor_metric("GET /pessoas/{id}"):
        pessoa = PessoaService.obter(pessoa_id)
        if pessoa is None:
            raise HTTPException(status_code=404, detail="Pessoa não encontrada")
        return pessoa
