from sqlalchemy import text
from sqlalchemy.orm import Session


class ProdutoService:

    @staticmethod
    def buscar_produtos_like(termo: str, limit: int, db: Session) -> list[dict]:
        termo_normalizado = termo.strip()
        sql = text(
            """
            SELECT TOP (:limit)
                id,
                nome,
                descricao,
                valor,
                quantidade
            FROM produtos
            WHERE nome LIKE '%' + :termo + '%'
               OR descricao LIKE '%' + :termo + '%'
            ORDER BY
                CASE
                    WHEN nome LIKE '%' + :termo + '%' THEN 0
                    WHEN descricao LIKE '%' + :termo + '%' THEN 1
                    ELSE 2
                END,
                nome
            """
        )

        resultado = db.execute(sql, {"termo": termo_normalizado, "limit": limit})
        return [dict(produto) for produto in resultado.mappings().all()]
