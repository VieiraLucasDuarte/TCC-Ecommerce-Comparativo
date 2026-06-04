from app.routes import produto, pessoa, pedido

routers = [
    produto.router,
    pessoa.router,
    pedido.router,
]

__all__ = ["routers", "produto", "pessoa", "pedido"]
