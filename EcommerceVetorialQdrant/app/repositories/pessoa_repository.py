from typing import List, Optional
from qdrant_client.models import FieldCondition, Filter, MatchValue, PointStruct
from app.database import get_client, create_embedding, COLLECTION_PESSOAS
from app.models.pessoa import Pessoa
import uuid
import logging

logger = logging.getLogger(__name__)


def _pessoa_payload(pessoa: Pessoa) -> dict:
    return {
        "id": pessoa.id,
        "nome": pessoa.nome,
    }


def _pessoa_id_filter(pessoa_id: str) -> Filter:
    return Filter(
        must=[
            FieldCondition(
                key="id",
                match=MatchValue(value=pessoa_id),
            )
        ]
    )


def _find_pessoa_point(pessoa_id: str):
    client = get_client()
    points, _ = client.scroll(
        collection_name=COLLECTION_PESSOAS,
        scroll_filter=_pessoa_id_filter(pessoa_id),
        limit=1,
        with_payload=True,
    )

    if not points:
        return None

    return points[0]


class PessoaRepository:

    @staticmethod
    def create(pessoa_data: dict) -> Pessoa:
        try:
            pessoa_id = f"pes_{uuid.uuid4().hex[:8]}"
            pessoa = Pessoa(
                id=pessoa_id,
                nome=pessoa_data["nome"],
            )

            pessoa.validate()

            text = pessoa.get_search_text()
            embedding = create_embedding(text)

            client = get_client()
            point = PointStruct(
                id=str(uuid.uuid4()),
                vector=embedding,
                payload=_pessoa_payload(pessoa),
            )
            client.upsert(
                collection_name=COLLECTION_PESSOAS,
                points=[point],
            )

            logger.info(f"Pessoa created: {pessoa_id}")
            return pessoa
        except Exception as e:
            logger.error(f"Error creating pessoa: {str(e)}")
            raise

    @staticmethod
    def get_by_id(pessoa_id: str) -> Optional[Pessoa]:
        try:
            point = _find_pessoa_point(pessoa_id)
            if point:
                return Pessoa.from_dict(point.payload)

            return None
        except Exception as e:
            logger.exception(f"Error getting pessoa {pessoa_id}: {str(e)}")
            raise

    @staticmethod
    def get_all() -> List[Pessoa]:
        try:
            client = get_client()
            points, _ = client.scroll(
                collection_name=COLLECTION_PESSOAS,
                limit=100,
                with_payload=True,
            )

            pessoas = []
            for point in points:
                pessoas.append(Pessoa.from_dict(point.payload))

            return pessoas
        except Exception as e:
            logger.error(f"Error getting all pessoas: {str(e)}")
            return []

    @staticmethod
    def update(pessoa_id: str, pessoa_data: dict) -> Optional[Pessoa]:
        try:
            existing = PessoaRepository.get_by_id(pessoa_id)
            if not existing:
                return None

            pessoa = Pessoa(
                id=pessoa_id,
                nome=pessoa_data.get("nome", existing.nome),
            )

            pessoa.validate()

            text = pessoa.get_search_text()
            embedding = create_embedding(text)

            existing_point = _find_pessoa_point(pessoa_id)
            if not existing_point:
                return None

            client = get_client()
            point = PointStruct(
                id=existing_point.id,
                vector=embedding,
                payload=_pessoa_payload(pessoa),
            )
            client.upsert(
                collection_name=COLLECTION_PESSOAS,
                points=[point],
            )

            logger.info(f"Pessoa updated: {pessoa_id}")
            return pessoa
        except Exception as e:
            logger.error(f"Error updating pessoa {pessoa_id}: {str(e)}")
            raise

    @staticmethod
    def delete(pessoa_id: str) -> bool:
        try:
            point = _find_pessoa_point(pessoa_id)
            if not point:
                return False

            client = get_client()
            client.delete(
                collection_name=COLLECTION_PESSOAS,
                points_selector=[point.id],
            )

            logger.info(f"Pessoa deleted: {pessoa_id}")
            return True
        except Exception as e:
            logger.error(f"Error deleting pessoa {pessoa_id}: {str(e)}")
            return False

    @staticmethod
    def exists(pessoa_id: str) -> bool:
        return PessoaRepository.get_by_id(pessoa_id) is not None
