import logging

from fastapi import HTTPException, status
from sqlalchemy.orm import Session, selectinload

from app.models.pedido import Pedido
from app.models.pedido_item import PedidoItem
from app.models.pessoa import Pessoa
from app.models.produto import Produto
from app.schemas.pedido import PedidoCreate, PedidoItemCreate


logger = logging.getLogger(__name__)


def criar_pedido(db: Session, pedido_schema: PedidoCreate) -> Pedido:
    try:
        pessoa = db.query(Pessoa).filter(Pessoa.id == pedido_schema.id_pessoa).first()
        if not pessoa:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Pessoa nao encontrada",
            )

        quantidades_por_produto = {}
        for item_schema in pedido_schema.itens:
            quantidades_por_produto[item_schema.id_produto] = (
                quantidades_por_produto.get(item_schema.id_produto, 0)
                + item_schema.quantidade
            )

        produtos_por_id = {}
        valor_total = 0.0

        for id_produto, quantidade_total in quantidades_por_produto.items():
            produto = (
                db.query(Produto)
                .filter(Produto.id == id_produto)
                .with_for_update()
                .first()
            )
            if not produto:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Produto {id_produto} nao encontrado",
                )

            if produto.quantidade < quantidade_total:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Estoque insuficiente para o produto {produto.id}",
                )

            produtos_por_id[produto.id] = produto
            valor_total += produto.valor * quantidade_total

        pedido = Pedido(
            id_pessoa=pedido_schema.id_pessoa,
            valor_legacy=round(valor_total, 2),
            valor_total=round(valor_total, 2),
        )
        db.add(pedido)
        db.flush()

        for id_produto, quantidade_total in quantidades_por_produto.items():
            produto = produtos_por_id[id_produto]
            valor_total_item = round(produto.valor * quantidade_total, 2)
            produto.quantidade -= quantidade_total

            item = PedidoItem(
                id_pedido=pedido.id,
                id_produto=produto.id,
                quantidade=quantidade_total,
                valor_unitario=produto.valor,
                valor_total_item=valor_total_item,
                nome_produto_historico=produto.nome,
            )
            db.add(item)

        db.commit()
    except Exception:
        db.rollback()
        raise

    return buscar_pedido_por_id(db, pedido.id)


def listar_pedidos(db: Session) -> list[Pedido]:
    return (
        db.query(Pedido)
        .options(selectinload(Pedido.itens))
        .order_by(Pedido.id)
        .all()
    )


def buscar_pedido_por_id(db: Session, pedido_id: int) -> Pedido:
    pedido = (
        db.query(Pedido)
        .options(selectinload(Pedido.itens))
        .filter(Pedido.id == pedido_id)
        .first()
    )
    if not pedido:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Pedido nao encontrado",
        )
    return pedido


def atualizar_pedido(
    pedido_id: int,
    itens_data: list[PedidoItemCreate],
    db: Session,
) -> Pedido:
    pedido = (
        db.query(Pedido)
        .options(selectinload(Pedido.itens))
        .filter(Pedido.id == pedido_id)
        .first()
    )
    if not pedido:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Pedido nao encontrado",
        )

    logger.info("Pedido encontrado: %s", pedido.id)
    logger.info(
        "Itens antigos: %s",
        [
            {"id_produto": item.id_produto, "quantidade": item.quantidade}
            for item in pedido.itens
        ],
    )
    logger.info(
        "Itens novos: %s",
        [
            {"id_produto": item.id_produto, "quantidade": item.quantidade}
            for item in itens_data
        ],
    )

    try:
        for item_antigo in pedido.itens:
            produto = db.query(Produto).filter(Produto.id == item_antigo.id_produto).first()
            if produto:
                produto.quantidade += item_antigo.quantidade

        db.flush()

        quantidades_por_produto = {}
        for item_schema in itens_data:
            quantidades_por_produto[item_schema.id_produto] = (
                quantidades_por_produto.get(item_schema.id_produto, 0)
                + item_schema.quantidade
            )

        produtos_por_id = {}
        valor_total = 0.0

        for id_produto, quantidade_total in quantidades_por_produto.items():
            produto = (
                db.query(Produto)
                .filter(Produto.id == id_produto)
                .with_for_update()
                .first()
            )
            if not produto:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Produto {id_produto} nao encontrado",
                )

            if produto.quantidade < quantidade_total:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Estoque insuficiente para o produto {produto.id}",
                )

            produtos_por_id[produto.id] = produto
            valor_total += produto.valor * quantidade_total

        db.query(PedidoItem).filter(PedidoItem.id_pedido == pedido.id).delete(
            synchronize_session=False
        )
        db.flush()

        for id_produto, quantidade_total in quantidades_por_produto.items():
            produto = produtos_por_id[id_produto]
            valor_total_item = round(produto.valor * quantidade_total, 2)
            produto.quantidade -= quantidade_total

            novo_item = PedidoItem(
                id_pedido=pedido.id,
                id_produto=produto.id,
                quantidade=quantidade_total,
                valor_unitario=produto.valor,
                valor_total_item=valor_total_item,
                nome_produto_historico=produto.nome,
            )
            db.add(novo_item)

        pedido.valor_legacy = round(valor_total, 2)
        pedido.valor_total = round(valor_total, 2)
        logger.info("Valor total recalculado: %s", pedido.valor_total)

        db.commit()
    except Exception:
        db.rollback()
        raise

    return buscar_pedido_por_id(db, pedido.id)
