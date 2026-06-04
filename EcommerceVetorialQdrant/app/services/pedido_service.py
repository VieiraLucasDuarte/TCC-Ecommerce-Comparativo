from typing import List, Optional
from app.repositories.pedido_repository import PedidoRepository
from app.repositories.pessoa_repository import PessoaRepository
from app.repositories.produto_repository import ProdutoRepository
from app.database import COLLECTION_PESSOAS, COLLECTION_PRODUTOS, get_client
from app.models.pedido import Pedido
from app.models.pedido_item import PedidoItem
from app.services.pessoa_service import PessoaService
from app.services.produto_service import ProdutoService
import logging

logger = logging.getLogger(__name__)


class PedidoService:

    @staticmethod
    def criar_pedido(id_pessoa: str, itens_data: List[dict]) -> Pedido:
        try:
            logger.info(f"id_pessoa recebido: {id_pessoa}")
            logger.info(f"Collection de pessoas usada: {COLLECTION_PESSOAS}")

            client = get_client()
            count_pessoas = client.count(collection_name=COLLECTION_PESSOAS)
            logger.info(f"Quantidade de pessoas na collection: {count_pessoas.count}")

            pessoa = PessoaService.obter_pessoa(id_pessoa)
            logger.info(f"Resultado ao buscar pessoa: {pessoa.to_dict() if pessoa else None}")

            if not pessoa:
                raise ValueError(
                    "Pessoa não encontrada no Qdrant.\n"
                    f"id_pessoa recebido: {id_pessoa}\n"
                    "Verifique se esse ID existe em GET /pessoas"
                )

            itens = []
            valor_total = 0.0

            for item_data in itens_data:
                produto_id = item_data['id_produto']
                quantidade = item_data['quantidade']

                logger.info(f"id_produto recebido: {produto_id}")
                logger.info(f"Collection de produtos usada: {COLLECTION_PRODUTOS}")

                client = get_client()
                count = client.count(collection_name=COLLECTION_PRODUTOS)
                logger.info(f"Quantidade de produtos na collection: {count.count}")

                produto = ProdutoService.obter_produto(produto_id)
                logger.info(f"Resultado ao buscar produto: {produto.to_dict() if produto else None}")

                if not produto:
                    raise ValueError(
                        "Produto não encontrado no Qdrant.\n"
                        f"id_produto recebido: {produto_id}\n"
                        "Verifique se esse ID existe em GET /produtos"
                    )

                if produto.quantidade < quantidade:
                    raise ValueError(f"Insufficient stock for produto {produto_id}. Available: {produto.quantidade}, Requested: {quantidade}")

                item = PedidoItem(
                    id_produto=produto_id,
                    quantidade=quantidade
                )
                item.validate()
                itens.append(item)

                valor_total += produto.valor * quantidade

            pedido_data = {
                'id_pessoa': id_pessoa,
                'valor': valor_total,
                'itens': [item.to_dict() for item in itens]
            }

            pedido = PedidoRepository.create(pedido_data)

            for item in itens:
                estoque_baixado = ProdutoService.baixar_estoque(item.id_produto, item.quantidade)
                if not estoque_baixado:
                    raise ValueError(f"Não foi possível baixar estoque do produto {item.id_produto}")

            logger.info(f"Pedido created: {pedido.id}")
            return pedido
        except Exception as e:
            logger.error(f"Error creating pedido: {str(e)}")
            raise

    @staticmethod
    def obter_pedido(pedido_id: str) -> Optional[Pedido]:
        try:
            pedido = PedidoRepository.get_by_id(pedido_id)
            if not pedido:
                logger.warning(f"Pedido not found: {pedido_id}")
            return pedido
        except Exception as e:
            logger.error(f"Error getting pedido: {str(e)}")
            raise

    @staticmethod
    def listar_pedidos() -> List[Pedido]:
        try:
            return PedidoRepository.get_all()
        except Exception as e:
            logger.error(f"Error listing pedidos: {str(e)}")
            raise

    @staticmethod
    def listar_pedidos_pessoa(pessoa_id: str) -> List[Pedido]:
        try:
            pessoa = PessoaRepository.get_by_id(pessoa_id)
            if not pessoa:
                raise ValueError(f"Pessoa {pessoa_id} not found")

            return PedidoRepository.get_by_pessoa_id(pessoa_id)
        except Exception as e:
            logger.error(f"Error listing pedidos for pessoa: {str(e)}")
            raise

    @staticmethod
    def atualizar_pedido(pedido_id: str, itens_data: List[dict]) -> Optional[Pedido]:
        try:
            pedido_antigo = PedidoRepository.get_by_id(pedido_id)
            if not pedido_antigo:
                raise ValueError(f"Pedido {pedido_id} not found")

            for item in pedido_antigo.itens:
                produto = ProdutoRepository.get_by_id(item.id_produto)
                if produto:
                    produto.quantidade += item.quantidade
                    from qdrant_client.models import PointStruct
                    from app.database import get_client, create_embedding, COLLECTION_PRODUTOS

                    text = produto.get_search_text()
                    embedding = create_embedding(text)
                    client = get_client()
                    point = PointStruct(
                        id=hash(produto.id) % (10 ** 8),
                        vector=embedding,
                        payload=produto.to_dict()
                    )
                    client.upsert(
                        collection_name=COLLECTION_PRODUTOS,
                        points=[point]
                    )

            itens = []
            valor_total = 0.0

            for item_data in itens_data:
                produto_id = item_data['id_produto']
                quantidade = item_data['quantidade']

                produto = ProdutoRepository.get_by_id(produto_id)
                if not produto:
                    raise ValueError(f"Produto {produto_id} not found")

                if produto.quantidade < quantidade:
                    raise ValueError(f"Insufficient stock for produto {produto_id}. Available: {produto.quantidade}, Requested: {quantidade}")

                item = PedidoItem(
                    id_produto=produto_id,
                    quantidade=quantidade
                )
                item.validate()
                itens.append(item)

                valor_total += produto.valor * quantidade

            pedido_data = {
                'id_pessoa': pedido_antigo.id_pessoa,
                'valor': valor_total,
                'itens': [item.to_dict() for item in itens]
            }

            pedido = PedidoRepository.update(pedido_id, pedido_data)

            for item in itens:
                ProdutoRepository.decrease_quantity(item.id_produto, item.quantidade)

            logger.info(f"Pedido updated: {pedido_id}")
            return pedido
        except Exception as e:
            logger.error(f"Error updating pedido: {str(e)}")
            raise

    @staticmethod
    def deletar_pedido(pedido_id: str) -> bool:
        try:
            pedido = PedidoRepository.get_by_id(pedido_id)
            if not pedido:
                return False

            for item in pedido.itens:
                produto = ProdutoRepository.get_by_id(item.id_produto)
                if produto:
                    produto.quantidade += item.quantidade
                    from qdrant_client.models import PointStruct
                    from app.database import get_client, create_embedding, COLLECTION_PRODUTOS

                    text = produto.get_search_text()
                    embedding = create_embedding(text)
                    client = get_client()
                    point = PointStruct(
                        id=hash(produto.id) % (10 ** 8),
                        vector=embedding,
                        payload=produto.to_dict()
                    )
                    client.upsert(
                        collection_name=COLLECTION_PRODUTOS,
                        points=[point]
                    )

            result = PedidoRepository.delete(pedido_id)
            if result:
                logger.info(f"Pedido deleted and stock restored: {pedido_id}")
            return result
        except Exception as e:
            logger.error(f"Error deleting pedido: {str(e)}")
            raise

    @staticmethod
    def calcular_valor_total(itens_data: List[dict]) -> float:
        try:
            valor_total = 0.0
            for item_data in itens_data:
                produto_id = item_data['id_produto']
                quantidade = item_data['quantidade']

                produto = ProdutoRepository.get_by_id(produto_id)
                if not produto:
                    raise ValueError(f"Produto {produto_id} not found")

                valor_total += produto.valor * quantidade

            return valor_total
        except Exception as e:
            logger.error(f"Error calculating total value: {str(e)}")
            raise

