from sqlalchemy import case, or_
from sqlalchemy.orm import Session

from app.models.produto import Produto


def buscar_produtos_semantica(db: Session, texto: str, limit: int = 10) -> list[dict]:
    texto_limpo = texto.strip()
    limite = max(limit, 1)
    texto_inicio = f"{texto_limpo}%"
    texto_meio = f"%{texto_limpo}%"

    relevancia = case(
        (Produto.nome.ilike(texto_inicio), 1),
        (Produto.nome.ilike(texto_meio), 2),
        (Produto.descricao.ilike(texto_meio), 3),
        else_=4,
    )

    produtos = (
        db.query(Produto)
        .filter(
            or_(
                Produto.nome.ilike(texto_meio),
                Produto.descricao.ilike(texto_meio),
            )
        )
        .order_by(relevancia, Produto.nome.asc(), Produto.id.asc())
        .limit(limite)
        .all()
    )

    texto_lower = texto_limpo.lower()
    resultados = []
    for produto in produtos:
        nome_lower = produto.nome.lower()
        descricao_lower = produto.descricao.lower()
        if texto_lower in nome_lower:
            score = 1.0
        elif texto_lower in descricao_lower:
            score = 0.8
        else:
            score = 0.5

        resultados.append(
            {
                "id": produto.id,
                "nome": produto.nome,
                "descricao": produto.descricao,
                "valor": produto.valor,
                "quantidade": produto.quantidade,
                "score": score,
            }
        )

    return resultados
