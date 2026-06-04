from typing import List, Optional
from qdrant_client.models import PointStruct
from app.database import get_client, create_embedding, COLLECTION_PEDIDOS
from app.models.pedido import Pedido
from app.models.pedido_item import PedidoItem
import uuid
import logging

logger = logging.getLogger(__name__)


class PedidoRepository:

    @staticmethod
    def create(pedido_data: dict) -> Pedido:
        try:
            pedido_id = f"ped_{uuid.uuid4().hex[:8]}"

            itens = []
            for item_data in pedido_data.get('itens', []):
                item = PedidoItem(
                    id_produto=item_data['id_produto'],
                    quantidade=item_data['quantidade']
                )
                item.validate()
                itens.append(item)

            pedido = Pedido(
                id=pedido_id,
                id_pessoa=pedido_data['id_pessoa'],
                valor=pedido_data['valor'],
                itens=itens
            )

            pedido.validate()

            text = pedido.get_search_text()
            embedding = create_embedding(text)

            client = get_client()
            point = PointStruct(
                id=hash(pedido_id) % (10 ** 8),
                vector=embedding,
                payload=pedido.to_dict()
            )
            client.upsert(
                collection_name=COLLECTION_PEDIDOS,
                points=[point]
            )

            logger.info(f"Pedido created: {pedido_id}")
            return pedido
        except Exception as e:
            logger.error(f"Error creating pedido: {str(e)}")
            raise

    @staticmethod
    def get_by_id(pedido_id: str) -> Optional[Pedido]:
        try:
            client = get_client()
            point_id = hash(pedido_id) % (10 ** 8)

            # Try to retrieve the point
            points = client.retrieve(
                collection_name=COLLECTION_PEDIDOS,
                ids=[point_id]
            )

            if points and len(points) > 0:
                payload = points[0].payload
                return Pedido.from_dict(payload)

            return None
        except Exception as e:
            logger.error(f"Error getting pedido {pedido_id}: {str(e)}")
            return None

    @staticmethod
    def get_all() -> List[Pedido]:
        try:
            client = get_client()

            # Retrieve all points (paginated)
            points, _ = client.scroll(
                collection_name=COLLECTION_PEDIDOS,
                limit=100
            )

            pedidos = []
            for point in points:
                pedidos.append(Pedido.from_dict(point.payload))

            return pedidos
        except Exception as e:
            logger.error(f"Error getting all pedidos: {str(e)}")
            return []

    @staticmethod
    def get_by_pessoa_id(pessoa_id: str) -> List[Pedido]:
        try:
            all_pedidos = PedidoRepository.get_all()
            pessoa_pedidos = [p for p in all_pedidos if p.id_pessoa == pessoa_id]
            return pessoa_pedidos
        except Exception as e:
            logger.error(f"Error getting pedidos for pessoa {pessoa_id}: {str(e)}")
            return []

    @staticmethod
    def update(pedido_id: str, pedido_data: dict) -> Optional[Pedido]:
        """Atualizar pedido."""
        try:
            existing = PedidoRepository.get_by_id(pedido_id)
            if not existing:
                return None

            itens = []
            for item_data in pedido_data.get('itens', []):
                item = PedidoItem(
                    id_produto=item_data['id_produto'],
                    quantidade=item_data['quantidade']
                )
                item.validate()
                itens.append(item)

            pedido = Pedido(
                id=pedido_id,
                id_pessoa=existing.id_pessoa,  # id_pessoa não muda
                valor=pedido_data['valor'],
                itens=itens
            )

            pedido.validate()

            text = pedido.get_search_text()
            embedding = create_embedding(text)

            client = get_client()
            point = PointStruct(
                id=hash(pedido_id) % (10 ** 8),
                vector=embedding,
                payload=pedido.to_dict()
            )
            client.upsert(
                collection_name=COLLECTION_PEDIDOS,
                points=[point]
            )

            logger.info(f"Pedido updated: {pedido_id}")
            return pedido
        except Exception as e:
            logger.error(f"Error updating pedido {pedido_id}: {str(e)}")
            raise

    @staticmethod
    def delete(pedido_id: str) -> bool:
        try:
            client = get_client()
            point_id = hash(pedido_id) % (10 ** 8)

            client.delete(
                collection_name=COLLECTION_PEDIDOS,
                points_selector=[point_id]
            )

            logger.info(f"Pedido deleted: {pedido_id}")
            return True
        except Exception as e:
            logger.error(f"Error deleting pedido {pedido_id}: {str(e)}")
            return False

