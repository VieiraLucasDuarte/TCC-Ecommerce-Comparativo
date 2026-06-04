from app.routes.produtos import router as produtos_router
from app.routes.pessoas import router as pessoas_router
from app.routes.pedidos import router as pedidos_router
from app.routes.testes import router as testes_router

routers = [
    produtos_router,
    pessoas_router,
    pedidos_router,
    testes_router,
]
