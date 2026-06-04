from typing import List, Optional
from app.repositories.produto_repository import ProdutoRepository
from app.models.produto import Produto
import logging

logger = logging.getLogger(__name__)


class ProdutoService:

    @staticmethod
    def criar_produto(nome: str, descricao: str, valor: float, quantidade: int) -> Produto:
        try:
            produto_data = {
                'nome': nome,
                'descricao': descricao,
                'valor': valor,
                'quantidade': quantidade
            }
            return ProdutoRepository.create(produto_data)
        except Exception as e:
            logger.error(f"Error creating produto: {str(e)}")
            raise

    @staticmethod
    def obter_produto(produto_id: str) -> Optional[Produto]:
        try:
            logger.info(f"Buscando produto pelo payload id: {produto_id}")
            produto = ProdutoRepository.get_by_id(produto_id)
            if not produto:
                logger.warning(f"Produto not found: {produto_id}")
            else:
                logger.info(f"Produto encontrado: {produto.to_dict()}")
            return produto
        except Exception as e:
            logger.error(f"Error getting produto: {str(e)}")
            raise

    @staticmethod
    def listar_produtos() -> List[Produto]:
        try:
            return ProdutoRepository.get_all()
        except Exception as e:
            logger.error(f"Error listing produtos: {str(e)}")
            raise

    @staticmethod
    def atualizar_produto(produto_id: str, nome: str = None, descricao: str = None,
                         valor: float = None, quantidade: int = None) -> Optional[Produto]:
        try:
            update_data = {}
            if nome is not None:
                update_data['nome'] = nome
            if descricao is not None:
                update_data['descricao'] = descricao
            if valor is not None:
                update_data['valor'] = valor
            if quantidade is not None:
                update_data['quantidade'] = quantidade

            return ProdutoRepository.update(produto_id, update_data)
        except Exception as e:
            logger.error(f"Error updating produto: {str(e)}")
            raise

    @staticmethod
    def deletar_produto(produto_id: str) -> bool:
        try:
            return ProdutoRepository.delete(produto_id)
        except Exception as e:
            logger.error(f"Error deleting produto: {str(e)}")
            raise

    @staticmethod
    def buscar_produtos(texto: str, limit: int = 10) -> List[dict]:
        try:
            return ProdutoRepository.search_semantic(texto, limit)
        except Exception as e:
            logger.error(f"Error searching produtos: {str(e)}")
            raise

    @staticmethod
    def verificar_estoque(produto_id: str, quantidade: int) -> bool:
        try:
            produto = ProdutoService.obter_produto(produto_id)
            if not produto:
                logger.warning(f"Produto not found: {produto_id}")
                return False

            if produto.quantidade < quantidade:
                logger.warning(f"Insufficient stock for produto {produto_id}")
                return False

            return True
        except Exception as e:
            logger.error(f"Error checking stock: {str(e)}")
            raise

    @staticmethod
    def baixar_estoque(produto_id: str, quantidade: int) -> bool:
        try:
            if not ProdutoService.verificar_estoque(produto_id, quantidade):
                return False

            return ProdutoRepository.decrease_quantity(produto_id, quantidade)
        except Exception as e:
            logger.error(f"Error decreasing stock: {str(e)}")
            raise
