import logging
import time
from datetime import datetime
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.pedido import Pedido
from app.models.pedido_item import PedidoItem
from app.models.pessoa import Pessoa
from app.models.produto import Produto
from app.utils.metrics import end_metrics, start_metrics


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/testes",
    tags=["Testes"],
)

CHUNK_SIZE = 1000


@router.post("/produtos/lote", status_code=status.HTTP_201_CREATED)
def criar_produtos_lote(
    quantidade: int = Query(..., ge=1),
    db: Session = Depends(get_db),
):
    metrics = start_metrics()
    try:
        inicio = time.perf_counter()
        seed_id = f"ESCALA-{datetime.now().strftime('%Y%m%d%H%M%S')}-{uuid4().hex[:8]}"
        registros = [
            {
                "nome": f"Produto Escalabilidade SQL {indice}",
                "descricao": f"{seed_id}; produto de benchmark {indice}",
                "valor": round(10.0 + (indice % 1000) * 0.5, 2),
                "quantidade": 100000,
            }
            for indice in range(1, quantidade + 1)
        ]

        db.bulk_insert_mappings(Produto, registros)
        db.commit()

        produtos = (
            db.query(Produto.id, Produto.valor)
            .filter(Produto.descricao.like(f"{seed_id};%"))
            .order_by(Produto.id)
            .all()
        )
        return {
            "status": "success",
            "banco": "SQL Server",
            "quantidade": quantidade,
            "quantidade_criada": len(produtos),
            "produtos_criados": len(produtos),
            "ids": [produto.id for produto in produtos],
            "tempo_total_ms": round((time.perf_counter() - inicio) * 1000, 2),
            "produtos": [{"id": produto.id, "valor": produto.valor} for produto in produtos],
        }
    except Exception as exc:
        logger.exception("[TESTES] Erro ao criar produtos em lote: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Erro ao criar produtos em lote",
        ) from exc
    finally:
        end_metrics(metrics, "testes_produtos_lote")


@router.get("/produtos/ids")
def listar_produtos_ids(db: Session = Depends(get_db)):
    metrics = start_metrics()
    try:
        produtos = db.query(Produto.id, Produto.valor).order_by(Produto.id).all()
        return {
            "quantidade": len(produtos),
            "produtos": [{"id": produto.id, "valor": produto.valor} for produto in produtos],
        }
    finally:
        end_metrics(metrics, "testes_produtos_ids")


@router.post("/limpar")
def limpar_base_teste(db: Session = Depends(get_db)):
    metrics = start_metrics()
    try:
        itens_removidos = db.query(PedidoItem).delete(synchronize_session=False)
        pedidos_removidos = db.query(Pedido).delete(synchronize_session=False)
        produtos_removidos = db.query(Produto).delete(synchronize_session=False)
        pessoas_removidas = db.query(Pessoa).delete(synchronize_session=False)
        db.commit()
        return {
            "status": "success",
            "pedido_itens": itens_removidos,
            "pedidos": pedidos_removidos,
            "produtos": produtos_removidos,
            "pessoas": pessoas_removidas,
        }
    except Exception as exc:
        db.rollback()
        logger.exception("[TESTES] Erro ao limpar base: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Erro ao limpar base de teste",
        ) from exc
    finally:
        end_metrics(metrics, "testes_limpar")


@router.post("/pedidos/lote", status_code=status.HTTP_201_CREATED)
def criar_pedidos_lote(
    quantidade: int = Query(..., ge=1),
    db: Session = Depends(get_db),
):
    metrics = start_metrics()
    try:
        inicio = time.perf_counter()
        produtos = db.query(Produto.id, Produto.valor).order_by(Produto.id).all()
        if not produtos:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Nao existem produtos cadastrados para criar pedidos em lote",
            )

        pessoa = Pessoa(nome="Pessoa Padrao Lote Escalabilidade SQL Server")
        db.add(pessoa)
        db.flush()

        pedidos_criados = 0
        itens_criados = 0
        for offset in range(0, quantidade, CHUNK_SIZE):
            chunk_qtd = min(CHUNK_SIZE, quantidade - offset)
            pedidos = []
            produtos_chunk = []
            for indice in range(chunk_qtd):
                produto = produtos[(offset + indice) % len(produtos)]
                pedidos.append(Pedido(id_pessoa=pessoa.id, valor=round(float(produto.valor), 2)))
                produtos_chunk.append(produto)

            db.add_all(pedidos)
            db.flush()

            itens = [
                {
                    "id_pedido": pedido.id,
                    "id_produto": produto.id,
                    "quantidade": 1,
                }
                for pedido, produto in zip(pedidos, produtos_chunk)
            ]
            db.bulk_insert_mappings(PedidoItem, itens)
            db.commit()

            pedidos_criados += chunk_qtd
            itens_criados += len(itens)

        return {
            "status": "success",
            "banco": "SQL Server",
            "quantidade": quantidade,
            "pessoa_id": pessoa.id,
            "pedidos_criados": pedidos_criados,
            "itens_criados": itens_criados,
            "tempo_total_ms": round((time.perf_counter() - inicio) * 1000, 2),
        }
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("[TESTES] Erro ao criar pedidos em lote: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Erro ao criar pedidos em lote",
        ) from exc
    finally:
        end_metrics(metrics, "testes_pedidos_lote")
