from typing import List, Optional
from qdrant_client.models import FieldCondition, Filter, MatchValue, PointStruct
from app.database import get_client, create_embedding, COLLECTION_PRODUTOS
from app.models.produto import Produto
import uuid
import logging

logger = logging.getLogger(__name__)

EMBEDDING_TIPO_REAL = "real"
EMBEDDING_TIPO_BENCHMARK = "benchmark"


def _produto_payload(
    produto: Produto,
    *,
    texto_embedding: str | None = None,
    embedding_tipo: str = EMBEDDING_TIPO_REAL,
) -> dict:
    return {
        "id": produto.id,
        "nome": produto.nome,
        "descricao": produto.descricao,
        "valor": produto.valor,
        "quantidade": produto.quantidade,
        "texto_embedding": texto_embedding or produto.get_search_text(),
        "embedding_tipo": embedding_tipo,
    }


def _produto_id_filter(produto_id: str) -> Filter:
    return Filter(
        must=[
            FieldCondition(
                key="id",
                match=MatchValue(value=produto_id),
            )
        ]
    )


def _semantic_search_filter() -> Filter:
    return Filter(
        must_not=[
            FieldCondition(
                key="embedding_tipo",
                match=MatchValue(value=EMBEDDING_TIPO_BENCHMARK),
            )
        ]
    )


def _is_benchmark_payload(payload: dict) -> bool:
    produto_id = str(payload.get("id") or "")
    embedding_tipo = payload.get("embedding_tipo")
    texto_embedding = str(payload.get("texto_embedding") or payload.get("descricao") or "")

    return (
        embedding_tipo == EMBEDDING_TIPO_BENCHMARK
        or produto_id.startswith("prod_teste_")
        and "teste de escalabilidade" in texto_embedding.lower()
    )


def _find_produto_point(produto_id: str):
    client = get_client()
    points, _ = client.scroll(
        collection_name=COLLECTION_PRODUTOS,
        scroll_filter=_produto_id_filter(produto_id),
        limit=1,
        with_payload=True,
    )

    if not points:
        return None

    return points[0]


class ProdutoRepository:

    @staticmethod
    def create(produto_data: dict) -> Produto:
        try:
            produto_id = f"prod_{uuid.uuid4().hex[:8]}"
            produto = Produto(
                id=produto_id,
                nome=produto_data["nome"],
                descricao=produto_data["descricao"],
                valor=produto_data["valor"],
                quantidade=produto_data["quantidade"],
            )

            produto.validate()

            text = produto.get_search_text()
            embedding = create_embedding(text)

            client = get_client()
            point = PointStruct(
                id=str(uuid.uuid4()),
                vector=embedding,
                payload=_produto_payload(produto, texto_embedding=text),
            )
            client.upsert(
                collection_name=COLLECTION_PRODUTOS,
                points=[point],
            )

            logger.info(f"Produto created: {produto_id}")
            return produto
        except Exception as e:
            logger.error(f"Error creating produto: {str(e)}")
            raise

    @staticmethod
    def get_by_id(produto_id: str) -> Optional[Produto]:
        try:
            point = _find_produto_point(produto_id)
            if point:
                return Produto.from_dict(point.payload)

            return None
        except Exception as e:
            logger.exception(f"Error getting produto {produto_id}: {str(e)}")
            raise

    @staticmethod
    def get_all() -> List[Produto]:
        try:
            client = get_client()

            points, _ = client.scroll(
                collection_name=COLLECTION_PRODUTOS,
                limit=100,
            )

            produtos = []
            for point in points:
                produtos.append(Produto.from_dict(point.payload))

            return produtos
        except Exception as e:
            logger.error(f"Error getting all produtos: {str(e)}")
            return []

    @staticmethod
    def update(produto_id: str, produto_data: dict) -> Optional[Produto]:
        try:
            existing = ProdutoRepository.get_by_id(produto_id)
            if not existing:
                return None

            nome = produto_data.get("nome", existing.nome)
            descricao = produto_data.get("descricao", existing.descricao)
            valor = produto_data.get("valor", existing.valor)
            quantidade = produto_data.get("quantidade", existing.quantidade)

            produto = Produto(
                id=produto_id,
                nome=nome,
                descricao=descricao,
                valor=valor,
                quantidade=quantidade,
            )

            produto.validate()

            text = produto.get_search_text()
            embedding = create_embedding(text)

            point_id = _find_produto_point(produto_id).id

            client = get_client()
            point = PointStruct(
                id=point_id,
                vector=embedding,
                payload=_produto_payload(produto, texto_embedding=text),
            )
            client.upsert(
                collection_name=COLLECTION_PRODUTOS,
                points=[point],
            )

            logger.info(f"Produto updated: {produto_id}")
            return produto
        except Exception as e:
            logger.error(f"Error updating produto {produto_id}: {str(e)}")
            raise

    @staticmethod
    def delete(produto_id: str) -> bool:
        try:
            point = _find_produto_point(produto_id)
            if not point:
                return False

            client = get_client()

            client.delete(
                collection_name=COLLECTION_PRODUTOS,
                points_selector=[point.id],
            )

            logger.info(f"Produto deleted: {produto_id}")
            return True
        except Exception as e:
            logger.error(f"Error deleting produto {produto_id}: {str(e)}")
            return False

    @staticmethod
    def search_semantic(text: str, limit: int = 10) -> List[dict]:
        try:
            texto_busca = text.strip()
            if not texto_busca:
                logger.warning("Texto da busca semantica esta vazio")
                return []

            query_embedding = create_embedding(texto_busca)

            print("Texto buscado:", texto_busca)
            print("Tamanho embedding query:", len(query_embedding))
            print("Primeiros valores embedding:", query_embedding[:5])
            logger.info("Texto buscado: %s", texto_busca)
            logger.info("Tamanho embedding query: %s", len(query_embedding))
            logger.info("Primeiros valores embedding: %s", query_embedding[:5])

            if not query_embedding:
                logger.error("Embedding da busca esta vazio")
                return []

            client = get_client()

            count = client.count(collection_name=COLLECTION_PRODUTOS)
            logger.info(f"Total de produtos na collection: {count.count}")

            try:
                results = client.search(
                    collection_name=COLLECTION_PRODUTOS,
                    query_vector=query_embedding,
                    query_filter=_semantic_search_filter(),
                    limit=max(limit * 5, limit),
                    with_payload=True,
                )
            except (AttributeError, TypeError):
                query_response = client.query_points(
                    collection_name=COLLECTION_PRODUTOS,
                    query=query_embedding,
                    query_filter=_semantic_search_filter(),
                    limit=max(limit * 5, limit),
                    with_payload=True,
                )
                results = query_response.points

            produtos_encontrados = []
            for result in results:
                payload = result.payload or {}
                if _is_benchmark_payload(payload):
                    continue

                produtos_encontrados.append({
                    "id": payload.get("id"),
                    "nome": payload.get("nome"),
                    "descricao": payload.get("descricao"),
                    "valor": payload.get("valor"),
                    "quantidade": payload.get("quantidade"),
                    "score": result.score,
                })
                if len(produtos_encontrados) >= limit:
                    break

            logger.info(f"Semantic search completed with {len(produtos_encontrados)} results")
            return produtos_encontrados
        except Exception:
            logger.exception("Erro real na busca semantica")
            raise

    @staticmethod
    def decrease_quantity(produto_id: str, quantity: int) -> bool:
        try:
            produto = ProdutoRepository.get_by_id(produto_id)
            if not produto:
                logger.warning(f"Produto not found: {produto_id}")
                return False

            if produto.quantidade < quantity:
                logger.warning(f"Insufficient quantity for produto {produto_id}")
                return False

            produto.quantidade = produto.quantidade - quantity

            text = produto.get_search_text()
            embedding = create_embedding(text)

            point_id = _find_produto_point(produto_id).id

            client = get_client()
            point = PointStruct(
                id=point_id,
                vector=embedding,
                payload=_produto_payload(produto, texto_embedding=text),
            )
            client.upsert(
                collection_name=COLLECTION_PRODUTOS,
                points=[point],
            )

            logger.info(f"Produto quantity decreased: {produto_id}")
            return True
        except Exception as e:
            logger.error(f"Error decreasing produto quantity: {str(e)}")
            return False
