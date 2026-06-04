import logging
import random
import threading
import traceback
import time
from datetime import datetime
from typing import Any

import psutil
from faker import Faker
from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import insert, text
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models.pedido import Pedido
from app.models.pedido_item import PedidoItem
from app.models.pessoa import Pessoa
from app.models.produto import Produto
from app.utils.metrics import end_metrics, start_metrics


router = APIRouter(prefix="/testes", tags=["Testes"])
fake = Faker("pt_BR")
logger = logging.getLogger(__name__)
BATCH_SIZE = 1000

NOMES_PRODUTOS = [
    "Celular",
    "Computador",
    "Mouse",
    "Teclado",
    "Monitor",
    "Notebook",
    "Headset",
    "Webcam",
    "Cadeira gamer",
    "SSD",
]


def tempo_ms(inicio: float) -> float:
    return round((time.perf_counter() - inicio) * 1000, 2)


def consumir_cpu_por_2s() -> None:
    fim = time.perf_counter() + 2
    acumulador = 0
    while time.perf_counter() < fim:
        acumulador += sum(numero * numero for numero in range(5000))


@router.get("/cpu-debug")
def cpu_debug():
    psutil.cpu_percent(interval=None)
    worker = threading.Thread(target=consumir_cpu_por_2s, daemon=True)
    worker.start()

    amostras_cpu = []
    while worker.is_alive():
        amostra = float(psutil.cpu_percent(interval=0.1))
        if amostra >= 0:
            amostras_cpu.append(round(amostra, 2))

    worker.join()
    cpu_pico = round(max(amostras_cpu), 2) if amostras_cpu else 0.0
    logger.info(
        "CPU debug | amostras=%s | cpu_pico=%s",
        amostras_cpu,
        cpu_pico,
    )
    print("===== CPU DEBUG =====", flush=True)
    print(f"Amostras CPU: {amostras_cpu}", flush=True)
    print(f"CPU pico: {cpu_pico}", flush=True)
    return {
        "amostras_cpu": amostras_cpu,
        "cpu_pico": cpu_pico,
    }


def limpar_base_tcc(db: Session) -> None:
    logger.info("Etapa limpeza da base iniciada")
    print("Limpando base existente...", flush=True)
    try:
        db.execute(
            text(
                "TRUNCATE TABLE pedido_itens, pedidos, produtos, pessoas "
                "RESTART IDENTITY CASCADE"
            )
        )
        db.commit()
    except Exception:
        logger.exception("Falha no TRUNCATE; tentando DELETE ordenado")
        db.rollback()
        db.query(PedidoItem).delete(synchronize_session=False)
        db.query(Pedido).delete(synchronize_session=False)
        db.query(Produto).delete(synchronize_session=False)
        db.query(Pessoa).delete(synchronize_session=False)
        db.commit()
    logger.info("Etapa limpeza da base concluida")
    print("Base limpa.", flush=True)


def falha_etapa(etapa: str, exc: Exception) -> HTTPException:
    logger.exception("Falha na etapa %s", etapa)
    return HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail={
            "etapa": etapa,
            "erro": str(exc),
            "tipo": exc.__class__.__name__,
            "traceback": traceback.format_exc(),
        },
    )


def gerar_produtos(quantidade: int) -> list[dict[str, Any]]:
    produtos = []
    for indice in range(1, quantidade + 1):
        nome_base = random.choice(NOMES_PRODUTOS)
        produtos.append(
            {
                "nome": f"{nome_base} TCC {indice}",
                "descricao": fake.sentence(nb_words=10),
                "valor": round(random.uniform(20.0, 8000.0), 2),
                "quantidade": random.randint(10000, 20000),
            }
        )
    return produtos


def gerar_pessoas(quantidade: int) -> list[dict[str, Any]]:
    return [{"nome": f"{fake.name()} TCC {indice}"} for indice in range(1, quantidade + 1)]


def inserir_produtos(db: Session, quantidade: int) -> tuple[list[dict[str, Any]], float]:
    logger.info("Etapa criacao de produtos iniciada: quantidade=%s", quantidade)
    print("Criando produtos...", flush=True)
    inicio = time.perf_counter()
    dados = gerar_produtos(quantidade)

    if not dados:
        print("Produtos concluidos.", flush=True)
        return [], tempo_ms(inicio)

    produtos = []
    for inicio_lote in range(0, len(dados), BATCH_SIZE):
        lote = dados[inicio_lote : inicio_lote + BATCH_SIZE]
        produtos_lote = db.execute(
            insert(Produto).returning(
                Produto.id,
                Produto.nome,
                Produto.valor,
                Produto.quantidade,
            ),
            lote,
        ).mappings().all()
        produtos.extend(dict(produto) for produto in produtos_lote)
        db.commit()
        logger.info(
            "Produtos criados: %s/%s",
            min(inicio_lote + len(lote), len(dados)),
            len(dados),
        )

    logger.info("Etapa criacao de produtos concluida")
    print("Produtos concluidos.", flush=True)
    return produtos, tempo_ms(inicio)


def inserir_pessoas(db: Session, quantidade: int) -> tuple[list[int], float]:
    logger.info("Etapa criacao de pessoas iniciada: quantidade=%s", quantidade)
    print("Criando pessoas...", flush=True)
    inicio = time.perf_counter()
    dados = gerar_pessoas(quantidade)

    if not dados:
        print("Pessoas concluidas.", flush=True)
        return [], tempo_ms(inicio)

    pessoas_ids = []
    for inicio_lote in range(0, len(dados), BATCH_SIZE):
        lote = dados[inicio_lote : inicio_lote + BATCH_SIZE]
        pessoas_ids_lote = db.execute(
            insert(Pessoa).returning(Pessoa.id),
            lote,
        ).scalars().all()
        pessoas_ids.extend(pessoas_ids_lote)
        db.commit()
        logger.info(
            "Pessoas criadas: %s/%s",
            min(inicio_lote + len(lote), len(dados)),
            len(dados),
        )

    logger.info("Etapa criacao de pessoas concluida")
    print("Pessoas concluidas.", flush=True)
    return list(pessoas_ids), tempo_ms(inicio)


def montar_pedidos(
    quantidade: int,
    produtos: list[dict[str, Any]],
    pessoas_ids: list[int],
) -> tuple[list[dict[str, Any]], list[list[dict[str, Any]]], dict[int, int]]:
    pedidos = []
    itens_por_pedido = []
    estoque_por_produto = {produto["id"]: int(produto["quantidade"]) for produto in produtos}

    for _ in range(quantidade):
        pessoa_id = random.choice(pessoas_ids)
        produtos_do_pedido = random.sample(produtos, random.randint(1, min(4, len(produtos))))
        itens = []
        valor_total = 0.0

        for produto in produtos_do_pedido:
            produto_id = produto["id"]
            estoque_atual = estoque_por_produto[produto_id]
            if estoque_atual <= 0:
                continue

            quantidade_item = random.randint(1, min(3, estoque_atual))
            estoque_por_produto[produto_id] -= quantidade_item
            valor_total_item = round(float(produto["valor"]) * quantidade_item, 2)
            valor_total += valor_total_item
            itens.append(
                {
                    "id_produto": produto_id,
                    "quantidade": quantidade_item,
                    "valor_unitario": produto["valor"],
                    "valor_total_item": valor_total_item,
                    "nome_produto_historico": produto["nome"],
                }
            )

        if not itens:
            continue

        pedidos.append(
            {
                "id_pessoa": pessoa_id,
                "valor_legacy": round(valor_total, 2),
                "valor_total": round(valor_total, 2),
                "data_criacao": datetime.utcnow(),
            }
        )
        itens_por_pedido.append(itens)

    return pedidos, itens_por_pedido, estoque_por_produto


def inserir_pedidos(
    db: Session,
    quantidade: int,
    produtos: list[dict[str, Any]],
    pessoas_ids: list[int],
) -> tuple[int, int, float]:
    print("Criando pedidos...", flush=True)
    inicio = time.perf_counter()

    if quantidade <= 0:
        print("Pedidos concluidos.", flush=True)
        return 0, 0, tempo_ms(inicio)

    if not produtos:
        raise ValueError("Nao existem produtos carregados para gerar pedidos.")

    if not pessoas_ids:
        raise ValueError("Nao existem pessoas carregadas para gerar pedidos.")

    logger.info(
        "Etapa criacao de pedidos iniciada: quantidade=%s produtos=%s pessoas=%s",
        quantidade,
        len(produtos),
        len(pessoas_ids),
    )

    pedidos, itens_por_pedido, estoque_por_produto = montar_pedidos(
        quantidade,
        produtos,
        pessoas_ids,
    )

    if not pedidos:
        print("Pedidos concluidos.", flush=True)
        return 0, 0, tempo_ms(inicio)

    itens_criados = 0
    pedidos_criados = 0
    for inicio_lote in range(0, len(pedidos), BATCH_SIZE):
        pedidos_lote = pedidos[inicio_lote : inicio_lote + BATCH_SIZE]
        itens_lote_por_pedido = itens_por_pedido[inicio_lote : inicio_lote + BATCH_SIZE]
        logger.info(
            "Etapa criacao de pedidos: inserindo lote %s-%s de %s",
            inicio_lote + 1,
            inicio_lote + len(pedidos_lote),
            len(pedidos),
        )

        pedidos_ids = db.execute(
            insert(Pedido).returning(Pedido.id),
            pedidos_lote,
        ).scalars().all()

        itens = []
        for pedido_id, itens_do_pedido in zip(pedidos_ids, itens_lote_por_pedido, strict=False):
            if pedido_id is None:
                raise ValueError("Pedido inserido sem ID valido.")
            for item in itens_do_pedido:
                if not item.get("id_produto"):
                    raise ValueError("Item de pedido sem id_produto valido.")
                itens.append({"id_pedido": pedido_id, **item})

        logger.info("Etapa criacao de itens do pedido: inserindo %s itens", len(itens))
        if itens:
            db.execute(insert(PedidoItem), itens)

        db.commit()
        pedidos_criados += len(pedidos_ids)
        itens_criados += len(itens)
        logger.info("Pedidos criados: %s/%s", pedidos_criados, len(pedidos))

    db.bulk_update_mappings(
        Produto,
        [
            {"id": produto_id, "quantidade": quantidade_restante}
            for produto_id, quantidade_restante in estoque_por_produto.items()
        ],
    )
    db.commit()

    logger.info("Etapa criacao de pedidos concluida")
    print("Pedidos concluidos.", flush=True)
    return pedidos_criados, itens_criados, tempo_ms(inicio)


def buscar_produtos_para_pedidos(db: Session) -> list[dict[str, Any]]:
    return [
        {
            "id": produto.id,
            "nome": produto.nome,
            "valor": produto.valor,
            "quantidade": produto.quantidade,
        }
        for produto in db.query(
            Produto.id,
            Produto.nome,
            Produto.valor,
            Produto.quantidade,
        ).all()
    ]


def buscar_pessoas_ids(db: Session) -> list[int]:
    return [pessoa_id for (pessoa_id,) in db.query(Pessoa.id).all()]


@router.post("/produtos/lote", status_code=status.HTTP_201_CREATED)
def popular_produtos_lote(quantidade: int = Query(..., ge=1)):
    metrics = start_metrics()
    inicio_total = time.perf_counter()
    db: Session = SessionLocal()

    etapa = "criacao de produtos"
    try:
        produtos, _ = inserir_produtos(db, quantidade)
        etapa = "commit final"
        logger.info("Etapa commit final iniciada")
        db.commit()
        logger.info("Etapa commit final concluida")

        print("ENDPOINT EXECUTADO", flush=True)
        return {
            "quantidade_criada": len(produtos),
            "tempo_total_ms": tempo_ms(inicio_total),
        }
    except Exception as exc:
        db.rollback()
        raise falha_etapa(etapa, exc) from exc
    finally:
        db.close()
        end_metrics(metrics, "POST /testes/produtos/lote", banco="PostgreSQL Docker")


@router.post("/pessoas/lote", status_code=status.HTTP_201_CREATED)
def popular_pessoas_lote(quantidade: int = Query(..., ge=1)):
    metrics = start_metrics()
    inicio_total = time.perf_counter()
    db: Session = SessionLocal()

    etapa = "criacao de pessoas"
    try:
        pessoas_ids, _ = inserir_pessoas(db, quantidade)
        etapa = "commit final"
        logger.info("Etapa commit final iniciada")
        db.commit()
        logger.info("Etapa commit final concluida")

        print("ENDPOINT EXECUTADO", flush=True)
        return {
            "quantidade_criada": len(pessoas_ids),
            "tempo_total_ms": tempo_ms(inicio_total),
        }
    except Exception as exc:
        db.rollback()
        raise falha_etapa(etapa, exc) from exc
    finally:
        db.close()
        end_metrics(metrics, "POST /testes/pessoas/lote", banco="PostgreSQL Docker")


@router.post("/pedidos/lote", status_code=status.HTTP_201_CREATED)
def popular_pedidos_lote(quantidade: int = Query(..., ge=1)):
    metrics = start_metrics()
    inicio_total = time.perf_counter()
    db: Session = SessionLocal()

    etapa = "carregamento de produtos e pessoas"
    try:
        produtos = buscar_produtos_para_pedidos(db)
        pessoas_ids = buscar_pessoas_ids(db)
        if not produtos:
            raise ValueError("Nao existem produtos cadastrados para criar pedidos.")
        if not pessoas_ids:
            raise ValueError("Nao existem pessoas cadastradas para criar pedidos.")

        etapa = "criacao de pedidos"
        pedidos_criados, itens_criados, _ = inserir_pedidos(
            db,
            quantidade,
            produtos,
            pessoas_ids,
        )
        etapa = "commit final"
        logger.info("Etapa commit final iniciada")
        db.commit()
        logger.info("Etapa commit final concluida")

        print("ENDPOINT EXECUTADO", flush=True)
        return {
            "quantidade_criada": pedidos_criados,
            "itens_criados": itens_criados,
            "tempo_total_ms": tempo_ms(inicio_total),
        }
    except Exception as exc:
        db.rollback()
        raise falha_etapa(etapa, exc) from exc
    finally:
        db.close()
        end_metrics(metrics, "POST /testes/pedidos/lote", banco="PostgreSQL Docker")


@router.post("/popular-lote", status_code=status.HTTP_201_CREATED)
def popular_base_lote(
    quantidade_produtos: int = Query(default=1000, ge=1),
    quantidade_pessoas: int = Query(default=1000, ge=1),
    quantidade_pedidos: int = Query(default=1000, ge=1),
    limpar_base: bool = Query(default=True),
):
    metrics = start_metrics()
    inicio_total = time.perf_counter()
    db: Session = SessionLocal()

    etapa = "limpeza da base"
    try:
        if limpar_base:
            limpar_base_tcc(db)

        etapa = "criacao de produtos"
        produtos, tempo_produtos = inserir_produtos(db, quantidade_produtos)
        if not produtos:
            raise ValueError("Nenhum produto foi criado para popular a base.")

        etapa = "criacao de pessoas"
        pessoas_ids, tempo_pessoas = inserir_pessoas(db, quantidade_pessoas)
        if not pessoas_ids:
            raise ValueError("Nenhuma pessoa foi criada para popular a base.")

        if not produtos:
            produtos = buscar_produtos_para_pedidos(db)
        if not pessoas_ids:
            pessoas_ids = buscar_pessoas_ids(db)

        etapa = "criacao de pedidos"
        pedidos_criados, _, tempo_pedidos = inserir_pedidos(
            db,
            quantidade_pedidos,
            produtos,
            pessoas_ids,
        )

        etapa = "commit final"
        logger.info("Etapa commit final iniciada")
        db.commit()
        logger.info("Etapa commit final concluida")

        print("ENDPOINT EXECUTADO", flush=True)
        return {
            "produtos_criados": len(produtos) if quantidade_produtos else 0,
            "pessoas_criadas": len(pessoas_ids) if quantidade_pessoas else 0,
            "pedidos_criados": pedidos_criados,
            "tempo_produtos_ms": tempo_produtos,
            "tempo_pessoas_ms": tempo_pessoas,
            "tempo_pedidos_ms": tempo_pedidos,
            "tempo_total_ms": tempo_ms(inicio_total),
        }
    except Exception as exc:
        db.rollback()
        raise falha_etapa(etapa, exc) from exc
    finally:
        db.close()
        end_metrics(metrics, "POST /testes/popular-lote", banco="PostgreSQL Docker")


@router.post("/popular", status_code=status.HTTP_201_CREATED)
def popular_base(
    quantidade_produtos: int = Query(default=1000, ge=1),
    quantidade_pessoas: int = Query(default=100, ge=1),
    quantidade_pedidos: int = Query(default=1000, ge=1),
):
    metrics = start_metrics()
    inicio_total = time.perf_counter()
    db: Session = SessionLocal()

    etapa = "limpeza da base"
    try:
        logger.info(
            "POST /testes/popular iniciado: produtos=%s pessoas=%s pedidos=%s",
            quantidade_produtos,
            quantidade_pessoas,
            quantidade_pedidos,
        )

        limpar_base_tcc(db)

        etapa = "criacao de produtos"
        produtos, tempo_produtos = inserir_produtos(db, quantidade_produtos)
        if not produtos:
            raise ValueError("Nenhum produto foi criado para gerar pedidos.")

        etapa = "criacao de pessoas"
        pessoas_ids, tempo_pessoas = inserir_pessoas(db, quantidade_pessoas)
        if not pessoas_ids:
            raise ValueError("Nenhuma pessoa foi criada para gerar pedidos.")

        if quantidade_pedidos > 0 and (len(produtos) == 0 or len(pessoas_ids) == 0):
            raise ValueError(
                "Produtos e pessoas precisam existir antes da criacao de pedidos."
            )

        etapa = "criacao de pedidos"
        pedidos_criados, itens_criados, tempo_pedidos = inserir_pedidos(
            db,
            quantidade_pedidos,
            produtos,
            pessoas_ids,
        )

        etapa = "commit final"
        logger.info("Etapa commit final iniciada")
        db.commit()
        logger.info("Etapa commit final concluida")
        tempo_total = tempo_ms(inicio_total)

        print("ENDPOINT EXECUTADO", flush=True)
        return {
            "produtos_criados": len(produtos),
            "pessoas_criadas": len(pessoas_ids),
            "pedidos_criados": pedidos_criados,
            "tempo_produtos_ms": tempo_produtos,
            "tempo_pessoas_ms": tempo_pessoas,
            "tempo_pedidos_ms": tempo_pedidos,
            "tempo_total_ms": tempo_total,
        }
    except Exception as exc:
        db.rollback()
        raise falha_etapa(etapa, exc) from exc
    finally:
        db.close()
        end_metrics(metrics, "POST /testes/popular", banco="PostgreSQL Docker")


@router.delete("/limpar")
def limpar_base():
    metrics = start_metrics()
    db: Session = SessionLocal()

    try:
        pedido_itens_removidos = db.query(PedidoItem).delete()
        pedidos_removidos = db.query(Pedido).delete()
        produtos_removidos = db.query(Produto).delete()
        pessoas_removidas = db.query(Pessoa).delete()
        db.commit()

        print("ENDPOINT EXECUTADO", flush=True)
        return {
            "mensagem": "Base limpa com sucesso",
            "pedido_itens_removidos": pedido_itens_removidos,
            "pedidos_removidos": pedidos_removidos,
            "produtos_removidos": produtos_removidos,
            "pessoas_removidas": pessoas_removidas,
        }
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
        end_metrics(metrics, "DELETE /testes/limpar", banco="PostgreSQL Docker")
