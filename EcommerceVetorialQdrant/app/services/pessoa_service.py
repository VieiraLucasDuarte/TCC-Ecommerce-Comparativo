from typing import List, Optional
from app.repositories.pessoa_repository import PessoaRepository
from app.models.pessoa import Pessoa
import logging

logger = logging.getLogger(__name__)


class PessoaService:

    @staticmethod
    def criar_pessoa(nome: str) -> Pessoa:
        try:
            pessoa_data = {
                'nome': nome
            }
            return PessoaRepository.create(pessoa_data)
        except Exception as e:
            logger.error(f"Error creating pessoa: {str(e)}")
            raise

    @staticmethod
    def obter_pessoa(pessoa_id: str) -> Optional[Pessoa]:
        try:
            logger.info(f"Buscando pessoa pelo payload id: {pessoa_id}")
            pessoa = PessoaRepository.get_by_id(pessoa_id)
            if not pessoa:
                logger.warning(f"Pessoa not found: {pessoa_id}")
            else:
                logger.info(f"Pessoa encontrada: {pessoa.to_dict()}")
            return pessoa
        except Exception as e:
            logger.error(f"Error getting pessoa: {str(e)}")
            raise

    @staticmethod
    def listar_pessoas() -> List[Pessoa]:
        try:
            return PessoaRepository.get_all()
        except Exception as e:
            logger.error(f"Error listing pessoas: {str(e)}")
            raise

    @staticmethod
    def atualizar_pessoa(pessoa_id: str, nome: str = None) -> Optional[Pessoa]:
        try:
            update_data = {}
            if nome is not None:
                update_data['nome'] = nome

            return PessoaRepository.update(pessoa_id, update_data)
        except Exception as e:
            logger.error(f"Error updating pessoa: {str(e)}")
            raise

    @staticmethod
    def deletar_pessoa(pessoa_id: str) -> bool:
        try:
            return PessoaRepository.delete(pessoa_id)
        except Exception as e:
            logger.error(f"Error deleting pessoa: {str(e)}")
            raise

    @staticmethod
    def pessoa_existe(pessoa_id: str) -> bool:
        try:
            return PessoaRepository.exists(pessoa_id)
        except Exception as e:
            logger.error(f"Error checking pessoa existence: {str(e)}")
            raise
