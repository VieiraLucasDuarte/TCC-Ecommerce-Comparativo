import logging
import random
import time
from datetime import datetime
from uuid import uuid4

from faker import Faker
from sqlalchemy.orm import Session

from app.models.pedido import Pedido
from app.models.pedido_item import PedidoItem
from app.models.pessoa import Pessoa
from app.models.produto import Produto


logger = logging.getLogger(__name__)
fake = Faker("pt_BR")

PRODUCT_NAMES = [
    "Notebook Gamer",
    "Mouse RGB",
    "Teclado Mecanico",
    "Monitor UltraWide",
    "Headset Bluetooth",
    "Webcam Full HD",
    "SSD NVMe",
    "Cadeira Ergonomica",
    "Smartphone Pro",
    "Tablet Educacional",
    "Impressora Multifuncional",
    "Roteador Wi-Fi",
]

CATEGORIES = [
    "Informatica",
    "Perifericos",
    "Monitores",
    "Audio",
    "Armazenamento",
    "Moveis",
    "Telefonia",
    "Rede",
]

CHUNK_SIZE = 1000


class SeedService:
    @staticmethod
    def gerar_produtos(db: Session, qtd: int, seed_id: str | None = None) -> list[dict]:
        seed_id = seed_id or _new_seed_id()
        seed_marker = _seed_marker(seed_id)
        logger.info("[SEED] Criando %s produtos...", qtd)
        started_at = time.perf_counter()

        produtos = []
        for index in range(1, qtd + 1):
            nome_base = random.choice(PRODUCT_NAMES)
            categoria = random.choice(CATEGORIES)
            sku = f"{seed_id}-P{index:05d}"
            produtos.append(
                {
                    "nome": f"{nome_base} {index}",
                    "descricao": (
                        f"{seed_marker} Categoria: {categoria}; SKU: {sku}; "
                        f"{fake.sentence(nb_words=10)}"
                    )[:500],
                    "valor": round(random.uniform(25.0, 8500.0), 2),
                    "quantidade": random.randint(100, 1000),
                }
            )

        db.bulk_insert_mappings(Produto, produtos)
        db.commit()

        produtos_criados = _produtos_do_seed(db, seed_id)
        elapsed = time.perf_counter() - started_at
        logger.info("[SEED] Produtos finalizados em %.2fs", elapsed)
        return produtos_criados

    @staticmethod
    def gerar_pessoas(db: Session, qtd: int, seed_id: str | None = None) -> list[int]:
        seed_id = seed_id or _new_seed_id()
        seed_marker = _seed_marker(seed_id)
        logger.info("[SEED] Criando %s pessoas...", qtd)
        started_at = time.perf_counter()

        pessoas = []
        for index in range(1, qtd + 1):
            nome = fake.name()
            email = fake.unique.email()
            documento = fake.cpf()
            telefone = fake.phone_number()
            cidade = fake.city()
            pessoas.append(
                {
                    "nome": (
                        f"{seed_marker} {nome} | {email} | {documento} | "
                        f"{telefone} | {cidade}"
                    )[:255]
                }
            )

        fake.unique.clear()
        db.bulk_insert_mappings(Pessoa, pessoas)
        db.commit()

        pessoas_criadas = _pessoas_do_seed(db, seed_id)
        elapsed = time.perf_counter() - started_at
        logger.info("[SEED] Pessoas finalizadas em %.2fs", elapsed)
        return pessoas_criadas

    @staticmethod
    def gerar_pedidos(
        db: Session,
        qtd: int,
        pessoas_ids: list[int] | None = None,
        produtos: list[dict] | None = None,
    ) -> dict:
        logger.info("[SEED] Criando %s pedidos...", qtd)
        started_at = time.perf_counter()

        pessoas_ids = pessoas_ids or [pessoa.id for pessoa in db.query(Pessoa.id).all()]
        produtos = produtos or [
            {"id": produto.id, "valor": produto.valor}
            for produto in db.query(Produto.id, Produto.valor).all()
        ]

        if not pessoas_ids:
            raise ValueError("Nao existem pessoas cadastradas para gerar pedidos")
        if not produtos:
            raise ValueError("Nao existem produtos cadastrados para gerar pedidos")

        pedidos_criados = 0
        itens_criados = 0

        for offset in range(0, qtd, CHUNK_SIZE):
            chunk_qtd = min(CHUNK_SIZE, qtd - offset)
            pedido_specs = []
            pedidos = []

            for _ in range(chunk_qtd):
                quantidade_itens = random.randint(1, min(5, len(produtos)))
                produtos_pedido = random.sample(produtos, quantidade_itens)
                itens = []
                valor_total = 0.0

                for produto in produtos_pedido:
                    quantidade = random.randint(1, 5)
                    valor_total += produto["valor"] * quantidade
                    itens.append(
                        {
                            "id_produto": produto["id"],
                            "quantidade": quantidade,
                        }
                    )

                pedido_specs.append(itens)
                pedidos.append(
                    Pedido(
                        id_pessoa=random.choice(pessoas_ids),
                        valor=round(valor_total, 2),
                    )
                )

            db.add_all(pedidos)
            db.flush()

            item_mappings = []
            for pedido, itens in zip(pedidos, pedido_specs):
                for item in itens:
                    item_mappings.append(
                        {
                            "id_pedido": pedido.id,
                            "id_produto": item["id_produto"],
                            "quantidade": item["quantidade"],
                        }
                    )

            db.bulk_insert_mappings(PedidoItem, item_mappings)
            db.commit()

            pedidos_criados += chunk_qtd
            itens_criados += len(item_mappings)
            logger.info("[SEED] Pedidos criados: %s/%s", pedidos_criados, qtd)

        elapsed = time.perf_counter() - started_at
        logger.info("[SEED] Pedidos finalizados em %.2fs", elapsed)
        return {
            "pedidos": pedidos_criados,
            "itens_pedido": itens_criados,
            "tempo_segundos": round(elapsed, 2),
        }

    @staticmethod
    def incluir_tudo(db: Session, qtd: int) -> dict:
        seed_id = _new_seed_id()
        started_at = time.perf_counter()
        logger.info("[SEED] Iniciando carga com %s registros por entidade | seed_id=%s", qtd, seed_id)

        try:
            produtos = SeedService.gerar_produtos(db, qtd, seed_id)
            pessoas_ids = SeedService.gerar_pessoas(db, qtd, seed_id)
            pedidos_result = SeedService.gerar_pedidos(db, qtd, pessoas_ids, produtos)
        except Exception:
            db.rollback()
            logger.exception("[SEED] Erro ao executar carga | seed_id=%s", seed_id)
            raise

        elapsed = time.perf_counter() - started_at
        logger.info("[SEED] Carga %s finalizada em %.2fs", qtd, elapsed)

        return {
            "status": "success",
            "banco": "SQL Server",
            "quantidade": qtd,
            "produtos_criados": len(produtos),
            "pessoas_criadas": len(pessoas_ids),
            "pedidos_criados": pedidos_result["pedidos"],
            "tempo_total_segundos": round(elapsed, 2),
        }

    @staticmethod
    def limpar_base(db: Session) -> dict:
        logger.info("[SEED] Limpando base de benchmark...")
        started_at = time.perf_counter()

        try:
            itens_removidos = db.query(PedidoItem).delete(synchronize_session=False)
            pedidos_removidos = db.query(Pedido).delete(synchronize_session=False)
            pessoas_removidas = db.query(Pessoa).delete(synchronize_session=False)
            produtos_removidos = db.query(Produto).delete(synchronize_session=False)
            db.commit()
        except Exception:
            db.rollback()
            logger.exception("[SEED] Erro ao limpar base de benchmark")
            raise

        elapsed = time.perf_counter() - started_at
        logger.info("[SEED] Base limpa em %.2fs", elapsed)
        return {
            "status": "success",
            "banco": "SQL Server",
            "mensagem": "Dados de teste removidos com sucesso",
            "tempo_total_segundos": round(elapsed, 2),
        }


def gerar_produtos(db: Session, qtd: int) -> list[dict]:
    return SeedService.gerar_produtos(db, qtd)


def gerar_pessoas(db: Session, qtd: int) -> list[int]:
    return SeedService.gerar_pessoas(db, qtd)


def gerar_pedidos(db: Session, qtd: int) -> dict:
    return SeedService.gerar_pedidos(db, qtd)


def _produtos_do_seed(db: Session, seed_id: str) -> list[dict]:
    produtos = (
        db.query(Produto.id, Produto.valor)
        .filter(Produto.descricao.like(f"{_seed_marker(seed_id)}%"))
        .all()
    )
    return [{"id": produto.id, "valor": produto.valor} for produto in produtos]


def _pessoas_do_seed(db: Session, seed_id: str) -> list[int]:
    pessoas = db.query(Pessoa.id).filter(Pessoa.nome.like(f"{_seed_marker(seed_id)}%")).all()
    return [pessoa.id for pessoa in pessoas]


def _new_seed_id() -> str:
    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
    return f"{timestamp}-{uuid4().hex[:8]}"


def _seed_marker(seed_id: str) -> str:
    return f"SEED_ID={seed_id};"
