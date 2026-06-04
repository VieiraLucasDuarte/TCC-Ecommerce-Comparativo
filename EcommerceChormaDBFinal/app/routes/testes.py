from fastapi import APIRouter, Query

from app.schemas.teste import PopularRequest
from app.services.teste_service import TesteService
from app.utils.metrics import save_metric

router = APIRouter(prefix="/testes", tags=["testes"])


@router.post("/popular")
async def popular_base(parametros: PopularRequest):
    return TesteService.popular(
        quantidade_produtos=parametros.quantidade_produtos,
        quantidade_pessoas=parametros.quantidade_pessoas,
        quantidade_pedidos=parametros.quantidade_pedidos,
    )


@router.post("/limpar")
async def limpar_base():
    return TesteService.limpar()


@router.post("/produtos/lote")
async def criar_produtos_lote(quantidade: int = Query(..., ge=0)):
    return TesteService.criar_produtos_lote(quantidade=quantidade)


@router.post("/pedidos/lote")
async def criar_pedidos_lote(quantidade: int = Query(..., ge=0)):
    return TesteService.criar_pedidos_lote(quantidade=quantidade)


@router.get("/contagem")
async def contagem_base():
    return TesteService.contagem()


@router.get("/metricas-teste")
async def metricas_teste():
    save_metric(
        endpoint="Teste Métricas",
        banco="ChromaDB",
        tempo_ms=1.23,
        cpu_pico=4.56,
        memoria_pico=78.9,
        leitura_proc=0.1,
        escrita_proc=0.2,
        leitura_maquina=0.3,
        escrita_maquina=0.4,
    )
    return {"status": "ok", "mensagem": "Métrica de teste salva"}
