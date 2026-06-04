import logging

from sqlalchemy.orm import Session
from app.models.pedido import Pedido
from app.models.pedido_item import PedidoItem
from app.models.produto import Produto
from app.models.pessoa import Pessoa
from app.schemas.pedido import PedidoCreate, PedidoResponse, PedidoUpdate
from app.schemas.pedido_item import PedidoItemResponse
from fastapi import HTTPException, status


logger = logging.getLogger(__name__)


class PedidoService:

    @staticmethod
    def criar_pedido(db: Session, pedido_create: PedidoCreate) -> PedidoResponse:
        pessoa = db.query(Pessoa).filter(Pessoa.id == pedido_create.id_pessoa).first()
        if not pessoa:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Pessoa com ID {pedido_create.id_pessoa} nao encontrada"
            )

        valor_total = 0.0
        produtos_pedido = []

        for item in pedido_create.itens:
            produto = db.query(Produto).filter(Produto.id == item.id_produto).first()
            if not produto:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Produto com ID {item.id_produto} nao encontrado"
                )

            if produto.quantidade < item.quantidade:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Estoque insuficiente para {produto.nome}. Disponivel: {produto.quantidade}"
                )

            valor_total += produto.valor * item.quantidade
            produtos_pedido.append((produto, item.quantidade))

        novo_pedido = Pedido(
            id_pessoa=pedido_create.id_pessoa,
            valor=valor_total
        )
        db.add(novo_pedido)
        db.flush()

        for produto, quantidade in produtos_pedido:
            item_pedido = PedidoItem(
                id_pedido=novo_pedido.id,
                id_produto=produto.id,
                quantidade=quantidade
            )
            db.add(item_pedido)

            produto.quantidade -= quantidade

        db.commit()
        db.refresh(novo_pedido)

        return PedidoService._pedido_para_response(db, novo_pedido)

    @staticmethod
    def obter_pedido(db: Session, pedido_id: int) -> PedidoResponse:
        pedido = db.query(Pedido).filter(Pedido.id == pedido_id).first()
        if not pedido:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Pedido com ID {pedido_id} nao encontrado"
            )
        return PedidoService._pedido_para_response(db, pedido)

    @staticmethod
    def listar_pedidos(db: Session) -> list:
        pedidos = db.query(Pedido).all()
        return [PedidoService._pedido_para_response(db, pedido) for pedido in pedidos]

    @staticmethod
    def atualizar_pedido(pedido_id: int, pedido_data: PedidoUpdate, db: Session) -> PedidoResponse:
        try:
            pedido = db.query(Pedido).filter(Pedido.id == pedido_id).first()
            if not pedido:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Pedido com ID {pedido_id} nao encontrado"
                )

            itens_antigos = db.query(PedidoItem).filter(PedidoItem.id_pedido == pedido_id).all()
            for item_antigo in itens_antigos:
                produto_antigo = db.query(Produto).filter(Produto.id == item_antigo.id_produto).first()
                if produto_antigo:
                    produto_antigo.quantidade += item_antigo.quantidade

            db.query(PedidoItem).filter(PedidoItem.id_pedido == pedido_id).delete()
            db.flush()

            valor_total = 0.0
            novos_itens = []

            for item in pedido_data.itens:
                produto = db.query(Produto).filter(Produto.id == item.id_produto).first()
                if not produto:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail=f"Produto com ID {item.id_produto} nao encontrado"
                    )

                if produto.quantidade < item.quantidade:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Estoque insuficiente para {produto.nome}. Disponivel: {produto.quantidade}"
                    )

                produto.quantidade -= item.quantidade
                valor_total += produto.valor * item.quantidade
                novos_itens.append(
                    PedidoItem(
                        id_pedido=pedido.id,
                        id_produto=produto.id,
                        quantidade=item.quantidade,
                    )
                )

            pedido.valor = round(valor_total, 2)
            db.add_all(novos_itens)
            db.commit()
            db.refresh(pedido)

            logger.info(
                "[PEDIDOS] Pedido atualizado | id=%s | valor_total=%.2f | itens=%s",
                pedido.id,
                pedido.valor,
                len(novos_itens),
            )
            return PedidoService._pedido_para_response(db, pedido)
        except Exception:
            db.rollback()
            logger.exception("[PEDIDOS] Erro ao atualizar pedido | id=%s", pedido_id)
            raise

    @staticmethod
    def deletar_pedido(db: Session, pedido_id: int) -> dict:
        pedido = db.query(Pedido).filter(Pedido.id == pedido_id).first()
        if not pedido:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Pedido com ID {pedido_id} nao encontrado"
            )

        itens = db.query(PedidoItem).filter(PedidoItem.id_pedido == pedido_id).all()
        for item in itens:
            produto = db.query(Produto).filter(Produto.id == item.id_produto).first()
            if produto:
                produto.quantidade += item.quantidade

        db.query(PedidoItem).filter(PedidoItem.id_pedido == pedido_id).delete()

        db.delete(pedido)
        db.commit()

        return {"message": f"Pedido {pedido_id} deletado com sucesso"}

    @staticmethod
    def _pedido_para_response(db: Session, pedido: Pedido) -> PedidoResponse:
        itens = db.query(PedidoItem).filter(PedidoItem.id_pedido == pedido.id).all()
        itens_response = [
            PedidoItemResponse(
                id=item.id,
                id_pedido=item.id_pedido,
                id_produto=item.id_produto,
                quantidade=item.quantidade
            )
            for item in itens
        ]
        return PedidoResponse(
            id=pedido.id,
            id_pessoa=pedido.id_pessoa,
            valor=pedido.valor,
            itens=itens_response
        )

