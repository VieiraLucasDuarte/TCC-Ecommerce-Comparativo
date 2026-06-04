import random
import sys
import time
from dataclasses import dataclass
from os import getenv
from pathlib import Path
from typing import Any, Callable

import requests


ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))


BASE_URL = getenv("BASE_URL", "http://localhost:8000").rstrip("/")
TOTAL_PRODUTOS_ESPERADOS = int(getenv("TOTAL_PRODUTOS_ESPERADOS", "10000"))
TOTAL_PESSOAS_ESPERADAS = int(getenv("TOTAL_PESSOAS_ESPERADAS", "10000"))
TOTAL_PEDIDOS_ESPERADOS = int(getenv("TOTAL_PEDIDOS_ESPERADOS", "10000"))
TOTAL_EXECUCOES = int(getenv("TOTAL_EXECUCOES", "100"))
REQUEST_TIMEOUT = int(getenv("REQUEST_TIMEOUT", "60"))
CREATE_TIMEOUT = int(getenv("CREATE_TIMEOUT", "120"))
POPULAR_TIMEOUT = int(getenv("POPULAR_TIMEOUT", "1800"))
RECRIAR_BASE = getenv("RECRIAR_BASE", "false").strip().lower() in {"1", "true", "sim", "yes"}
METRICAS_PADRAO = "metricas/<endpoint>/metricas.xlsx"


@dataclass(frozen=True)
class Endpoint:
    nome: str
    method: str
    path: str


@dataclass
class Resultado:
    nome: str
    method: str
    path: str
    status_code: int | str
    tempo_ms: float
    sucesso: bool
    erro: str | None = None


ENDPOINTS_DESEJADOS = [
    Endpoint("createproduto", "POST", "/produtos/"),
    Endpoint("updateproduto", "PUT", "/produtos/{produto_id}"),
    Endpoint("consultaproduto", "GET", "/produtos/"),
    Endpoint("consultaprodutosemantico", "GET", "/produtos/busca/like"),
    Endpoint("createpessoa", "POST", "/pessoas/"),
    Endpoint("updatepessoa", "PUT", "/pessoas/{pessoa_id}"),
    Endpoint("consultapessoa", "GET", "/pessoas/"),
    Endpoint("createpedido", "POST", "/pedidos/"),
    Endpoint("updatepedido", "PUT", "/pedidos/{pedido_id}"),
    Endpoint("consultapedido", "GET", "/pedidos/"),
]


class TesteAutomaticoCompleto:
    def __init__(self) -> None:
        self.session = requests.Session()
        self.rotas_existentes: set[tuple[str, str]] = set()
        self.endpoints_encontrados: list[Endpoint] = []
        self.endpoints_ignorados: list[Endpoint] = []
        self.resultados: list[Resultado] = []
        self.produtos_ids: list[int] = []
        self.pessoas_ids: list[int] = []
        self.pedidos_ids: list[int] = []
        self.produtos_com_estoque: list[int] = []
        self.tempos_preparacao: dict[str, float] = {}
        self.relatorio_preparacao: list[str] = []
        self.api_ok = False
        self.banco_ok = False

    def executar(self) -> None:
        self.validar_servicos()
        print(f"API: {'OK' if self.api_ok else 'ERRO'}")
        print(f"Banco SQL local: {'OK' if self.banco_ok else 'ERRO'}")

        if not self.api_ok or not self.banco_ok:
            self.imprimir_resumo()
            return

        self.carregar_rotas()
        self.classificar_endpoints()
        self.garantir_dados()
        self.imprimir_relatorio_preparacao()
        self.executar_fluxo_dirigido()
        self.executar_chamadas_aleatorias()
        self.imprimir_resumo()

    def validar_servicos(self) -> None:
        self.api_ok = self.validar_api()
        self.banco_ok = self.validar_banco_sql_local()

    def validar_api(self) -> bool:
        url = f"{BASE_URL}/docs"
        try:
            response = self.session.get(url, timeout=REQUEST_TIMEOUT)
            return response.status_code == 200
        except requests.RequestException as exc:
            print(f"Falha ao validar API em {url}: {exc}")
            return False

    def validar_banco_sql_local(self) -> bool:
        if self.validar_banco_pela_api():
            return True

        try:
            from app.database import test_connection

            return bool(test_connection())
        except Exception as exc:
            print(f"Falha ao validar banco SQL local pela string de conexao do projeto: {exc}")
            return False

    def validar_banco_pela_api(self) -> bool:
        try:
            response = self.session.get(f"{BASE_URL}/health", timeout=REQUEST_TIMEOUT)
            if response.status_code != 200:
                return False
            data = response.json()
            return data.get("status") == "ok" and data.get("database") == "conectado"
        except (requests.RequestException, ValueError):
            return False

    def carregar_rotas(self) -> None:
        try:
            response = self.session.get(f"{BASE_URL}/openapi.json", timeout=REQUEST_TIMEOUT)
            response.raise_for_status()
            openapi = response.json()
        except requests.RequestException as exc:
            print(f"Nao foi possivel carregar /openapi.json: {exc}")
            return
        except ValueError as exc:
            print(f"Resposta invalida em /openapi.json: {exc}")
            return

        for path, operations in openapi.get("paths", {}).items():
            if not isinstance(operations, dict):
                continue
            for method in operations:
                method_upper = method.upper()
                if method_upper in {"GET", "POST", "PUT", "PATCH", "DELETE"}:
                    self.rotas_existentes.add((method_upper, path))

    def classificar_endpoints(self) -> None:
        for endpoint in ENDPOINTS_DESEJADOS:
            if self.endpoint_existe(endpoint.method, endpoint.path):
                self.endpoints_encontrados.append(endpoint)
            else:
                self.endpoints_ignorados.append(endpoint)
                print(f"Endpoint não encontrado ou não implementado: {endpoint.nome}")

        print(
            "Endpoints encontrados: "
            f"{', '.join(endpoint.nome for endpoint in self.endpoints_encontrados) or 'nenhum'}"
        )

    def endpoint_existe(self, method: str, path: str) -> bool:
        return (method.upper(), path) in self.rotas_existentes

    def garantir_dados(self) -> None:
        inicio_total = time.perf_counter()
        contagens = self.medir_etapa("contagem inicial", self.contar_registros_sql_local)

        print(f"produtos esperados: {TOTAL_PRODUTOS_ESPERADOS} | existentes: {contagens.get('produtos', 0)}")
        print(f"pessoas esperadas: {TOTAL_PESSOAS_ESPERADAS} | existentes: {contagens.get('pessoas', 0)}")
        print(f"pedidos esperados: {TOTAL_PEDIDOS_ESPERADOS} | existentes: {contagens.get('pedidos', 0)}")

        if self.base_suficiente(contagens) and not RECRIAR_BASE:
            print("Carga já existente. Pulando população.")
            self.relatorio_preparacao.append("Carga já existente. População pulada por cache.")
            self.medir_etapa("amostragem de ids", self.atualizar_amostras_rapida)
            self.tempos_preparacao["total"] = (time.perf_counter() - inicio_total) * 1000
            return

        if RECRIAR_BASE:
            print("RECRIAR_BASE=True. Recriando massa de dados.")
            if self.carga_em_lote_disponivel():
                self.medir_etapa("limpeza da base", self.limpar_base_por_endpoint)
                self.medir_etapa("carga em lote", self.popular_base_por_endpoint)
            else:
                self.medir_etapa("carga sequencial", self.garantir_dados_sequencial)
            self.medir_etapa("amostragem de ids", self.atualizar_amostras_rapida)
            self.tempos_preparacao["total"] = (time.perf_counter() - inicio_total) * 1000
            return

        if self.carga_em_lote_disponivel():
            print("Base insuficiente. Para manter 10.000 registros por entidade, recriando em lote.")
            self.medir_etapa("limpeza da base", self.limpar_base_por_endpoint)
            self.medir_etapa("carga em lote", self.popular_base_por_endpoint)
            self.medir_etapa("amostragem de ids", self.atualizar_amostras_rapida)
            self.tempos_preparacao["total"] = (time.perf_counter() - inicio_total) * 1000
            return

        print("Endpoint não encontrado ou não implementado: seed_incluir_tudo")
        self.relatorio_preparacao.append("Fallback sequencial usado porque a carga em lote nao esta disponivel.")
        self.medir_etapa("carga sequencial", self.garantir_dados_sequencial)
        self.medir_etapa("amostragem de ids", self.atualizar_amostras_rapida)
        self.tempos_preparacao["total"] = (time.perf_counter() - inicio_total) * 1000

    def base_suficiente(self, contagens: dict[str, int]) -> bool:
        return (
            contagens.get("produtos", 0) >= TOTAL_PRODUTOS_ESPERADOS
            and contagens.get("pessoas", 0) >= TOTAL_PESSOAS_ESPERADAS
            and contagens.get("pedidos", 0) >= TOTAL_PEDIDOS_ESPERADOS
        )

    def carga_em_lote_disponivel(self) -> bool:
        return self.endpoint_existe("POST", "/seed/incluir-tudo/{quantidade}")

    def medir_etapa(self, nome: str, funcao: Callable[[], Any]) -> Any:
        inicio = time.perf_counter()
        resultado = funcao()
        self.tempos_preparacao[nome] = (time.perf_counter() - inicio) * 1000
        return resultado

    def contar_registros_sql_local(self) -> dict[str, int]:
        try:
            from app.database import SessionLocal
            from app.models.pedido import Pedido
            from app.models.pessoa import Pessoa
            from app.models.produto import Produto

            db = SessionLocal()
            try:
                return {
                    "produtos": db.query(Produto.id).count(),
                    "pessoas": db.query(Pessoa.id).count(),
                    "pedidos": db.query(Pedido.id).count(),
                }
            finally:
                db.close()
        except Exception as exc:
            print(f"Falha ao contar registros via SQL local: {exc}")
            return {"produtos": 0, "pessoas": 0, "pedidos": 0}

    def limpar_base_por_endpoint(self) -> None:
        if not self.endpoint_existe("DELETE", "/seed/limpar"):
            print("Endpoint não encontrado ou não implementado: seed_limpar")
            return

        resultado = self.request_setup("DELETE", "/seed/limpar", nome="seed_limpar", timeout=POPULAR_TIMEOUT)
        if not resultado.sucesso:
            print("Limpeza da base falhou; o teste seguirá tentando popular a base.")

    def popular_base_por_endpoint(self) -> None:
        quantidade = max(TOTAL_PRODUTOS_ESPERADOS, TOTAL_PESSOAS_ESPERADAS, TOTAL_PEDIDOS_ESPERADOS)
        resultado = self.request_setup(
            "POST",
            f"/seed/incluir-tudo/{quantidade}",
            nome="seed_incluir_tudo",
            timeout=POPULAR_TIMEOUT,
        )
        if resultado.sucesso:
            self.relatorio_preparacao.append(
                f"Carga em lote executada via /seed/incluir-tudo/{quantidade}."
            )
        else:
            self.relatorio_preparacao.append("Carga em lote falhou; verificar detalhes no console.")

    def garantir_dados_sequencial(self) -> None:
        self.atualizar_amostras_rapida()
        self.garantir_quantidade(
            nome="produtos",
            esperado=TOTAL_PRODUTOS_ESPERADOS,
            ids=self.produtos_ids,
            endpoint=Endpoint("createproduto", "POST", "/produtos/"),
            criador=self.criar_produto,
        )
        self.garantir_quantidade(
            nome="pessoas",
            esperado=TOTAL_PESSOAS_ESPERADAS,
            ids=self.pessoas_ids,
            endpoint=Endpoint("createpessoa", "POST", "/pessoas/"),
            criador=self.criar_pessoa,
        )
        self.garantir_quantidade(
            nome="pedidos",
            esperado=TOTAL_PEDIDOS_ESPERADOS,
            ids=self.pedidos_ids,
            endpoint=Endpoint("createpedido", "POST", "/pedidos/"),
            criador=self.criar_pedido,
        )

    def garantir_quantidade(
        self,
        *,
        nome: str,
        esperado: int,
        ids: list[int],
        endpoint: Endpoint,
        criador: Callable[[int, str], Resultado],
    ) -> None:
        faltantes = max(esperado - len(ids), 0)
        if faltantes == 0:
            print(f"{nome}: OK ({len(ids)}/{esperado})")
            return

        if not self.endpoint_existe(endpoint.method, endpoint.path):
            print(f"Endpoint não encontrado ou não implementado: {endpoint.nome}")
            print(f"{nome}: carga nao executada ({len(ids)}/{esperado})")
            return

        print(f"{nome}: criando {faltantes} registros por fallback sequencial")
        for indice in range(1, faltantes + 1):
            try:
                resultado = criador(indice, f"garantir {nome}")
                if not resultado.sucesso:
                    print(f"{nome}: erro ao criar registro {indice}/{faltantes}; seguindo")
            except Exception as exc:
                self.resultados.append(
                    Resultado(
                        nome=f"garantir {nome}",
                        method=endpoint.method,
                        path=endpoint.path,
                        status_code="ERRO",
                        tempo_ms=0.0,
                        sucesso=False,
                        erro=str(exc),
                    )
                )
                print(f"{nome}: falha inesperada no registro {indice}/{faltantes}: {exc}")

            if indice % 500 == 0 or indice == faltantes:
                print(f"{nome}: {len(ids)}/{esperado} garantidos")

    def atualizar_amostras(self) -> None:
        self.atualizar_amostras_rapida()

    def atualizar_amostras_rapida(self) -> None:
        if self.atualizar_amostras_sql_local():
            return

        produtos = self.lista_json("/produtos/")
        pessoas = self.lista_json("/pessoas/")
        pedidos = self.lista_json("/pedidos/")

        self.produtos_ids = self.ids_de_lista(produtos)
        self.pessoas_ids = self.ids_de_lista(pessoas)
        self.pedidos_ids = self.ids_de_lista(pedidos)
        self.produtos_com_estoque = [
            item["id"]
            for item in produtos
            if isinstance(item, dict)
            and isinstance(item.get("id"), int)
            and isinstance(item.get("quantidade"), int)
            and item["quantidade"] > 0
        ]

    def atualizar_amostras_sql_local(self) -> bool:
        try:
            from app.database import SessionLocal
            from app.models.pedido import Pedido
            from app.models.pessoa import Pessoa
            from app.models.produto import Produto

            db = SessionLocal()
            try:
                self.produtos_ids = [item[0] for item in db.query(Produto.id).all()]
                self.pessoas_ids = [item[0] for item in db.query(Pessoa.id).all()]
                self.pedidos_ids = [item[0] for item in db.query(Pedido.id).all()]
                self.produtos_com_estoque = [
                    item[0]
                    for item in db.query(Produto.id).filter(Produto.quantidade > 0).all()
                ]
                return True
            finally:
                db.close()
        except Exception as exc:
            print(f"Falha ao amostrar IDs via SQL local; usando API como fallback: {exc}")
            return False

    def lista_json(self, path: str) -> list[dict[str, Any]]:
        if not self.endpoint_existe("GET", path):
            return []
        resultado = self.request("GET", path, nome=f"amostrar {path}")
        data = self.response_json(resultado)
        return data if isinstance(data, list) else []

    def ids_de_lista(self, data: list[dict[str, Any]]) -> list[int]:
        return [
            item["id"]
            for item in data
            if isinstance(item, dict) and isinstance(item.get("id"), int)
        ]

    def executar_fluxo_dirigido(self) -> None:
        print("Executando endpoints principais")
        for endpoint in self.endpoints_encontrados:
            self.executar_endpoint(endpoint, indice=0)

    def executar_chamadas_aleatorias(self) -> None:
        if not self.endpoints_encontrados:
            print("Nenhum endpoint principal encontrado para execucao aleatoria")
            return

        print(f"Executando {TOTAL_EXECUCOES} chamadas aleatorias")
        for indice in range(1, TOTAL_EXECUCOES + 1):
            endpoint = random.choice(self.endpoints_encontrados)
            print(f"[{indice}/{TOTAL_EXECUCOES}] {endpoint.method} {endpoint.path} - {endpoint.nome}")
            self.executar_endpoint(endpoint, indice=indice)

    def executar_endpoint(self, endpoint: Endpoint, indice: int) -> Resultado | None:
        mapa = {
            ("POST", "/produtos/"): self.criar_produto,
            ("PUT", "/produtos/{produto_id}"): self.atualizar_produto,
            ("GET", "/produtos/"): self.listar_produtos,
            ("GET", "/produtos/busca/like"): self.buscar_produtos_like,
            ("POST", "/pessoas/"): self.criar_pessoa,
            ("PUT", "/pessoas/{pessoa_id}"): self.atualizar_pessoa,
            ("GET", "/pessoas/"): self.listar_pessoas,
            ("POST", "/pedidos/"): self.criar_pedido,
            ("PUT", "/pedidos/{pedido_id}"): self.atualizar_pedido,
            ("GET", "/pedidos/"): self.listar_pedidos,
        }

        try:
            return mapa[(endpoint.method, endpoint.path)](indice, endpoint.nome)
        except KeyError:
            print(f"Endpoint não encontrado ou não implementado: {endpoint.nome}")
            return None
        except Exception as exc:
            resultado = Resultado(endpoint.nome, endpoint.method, endpoint.path, "ERRO", 0.0, False, str(exc))
            self.resultados.append(resultado)
            print(f"Falha inesperada em {endpoint.nome}: {exc}")
            return resultado

    def criar_produto(self, indice: int, nome: str = "createproduto") -> Resultado:
        resultado = self.request(
            "POST",
            "/produtos/",
            json=self.payload_produto("Produto Teste Automatico SQL", indice),
            timeout=CREATE_TIMEOUT,
            nome=nome,
        )
        data = self.response_json(resultado)
        if isinstance(data, dict) and isinstance(data.get("id"), int):
            self.produtos_ids.append(data["id"])
            if data.get("quantidade", 0) > 0:
                self.produtos_com_estoque.append(data["id"])
        return resultado

    def atualizar_produto(self, indice: int, nome: str = "updateproduto") -> Resultado:
        produto_id = self.garantir_produto()
        path = f"/produtos/{produto_id}" if produto_id else "/produtos/0"
        return self.request(
            "PUT",
            path,
            json=self.payload_produto("Produto Atualizado Teste Automatico SQL", indice),
            nome=nome,
        )

    def listar_produtos(self, indice: int, nome: str = "consultaproduto") -> Resultado:
        return self.request("GET", "/produtos/", nome=nome)

    def buscar_produtos_like(self, indice: int, nome: str = "consultaprodutosemantico") -> Resultado:
        return self.request(
            "GET",
            "/produtos/busca/like",
            params={"termo": "Produto", "limit": 10},
            nome=nome,
        )

    def criar_pessoa(self, indice: int, nome: str = "createpessoa") -> Resultado:
        resultado = self.request(
            "POST",
            "/pessoas/",
            json={"nome": f"Pessoa Teste Automatico SQL {indice}-{random.randint(1, 999999)}"},
            timeout=CREATE_TIMEOUT,
            nome=nome,
        )
        data = self.response_json(resultado)
        if isinstance(data, dict) and isinstance(data.get("id"), int):
            self.pessoas_ids.append(data["id"])
        return resultado

    def atualizar_pessoa(self, indice: int, nome: str = "updatepessoa") -> Resultado:
        pessoa_id = self.garantir_pessoa()
        path = f"/pessoas/{pessoa_id}" if pessoa_id else "/pessoas/0"
        return self.request(
            "PUT",
            path,
            json={"nome": f"Pessoa Atualizada Teste Automatico SQL {indice}"},
            nome=nome,
        )

    def listar_pessoas(self, indice: int, nome: str = "consultapessoa") -> Resultado:
        return self.request("GET", "/pessoas/", nome=nome)

    def criar_pedido(self, indice: int, nome: str = "createpedido") -> Resultado:
        pessoa_id = self.garantir_pessoa()
        produto_id = self.garantir_produto_com_estoque()
        resultado = self.request(
            "POST",
            "/pedidos/",
            json={
                "id_pessoa": pessoa_id,
                "itens": [{"id_produto": produto_id, "quantidade": 1}],
            },
            timeout=CREATE_TIMEOUT,
            nome=nome,
        )
        data = self.response_json(resultado)
        if isinstance(data, dict) and isinstance(data.get("id"), int):
            self.pedidos_ids.append(data["id"])
        return resultado

    def atualizar_pedido(self, indice: int, nome: str = "updatepedido") -> Resultado:
        pedido_id = self.garantir_pedido()
        produto_id = self.garantir_produto_com_estoque()
        path = f"/pedidos/{pedido_id}" if pedido_id else "/pedidos/0"
        return self.request(
            "PUT",
            path,
            json={"itens": [{"id_produto": produto_id, "quantidade": 1}]},
            nome=nome,
        )

    def listar_pedidos(self, indice: int, nome: str = "consultapedido") -> Resultado:
        return self.request("GET", "/pedidos/", nome=nome)

    def garantir_produto(self) -> int | None:
        if self.produtos_ids:
            return random.choice(self.produtos_ids)
        self.atualizar_amostras_rapida()
        if self.produtos_ids:
            return random.choice(self.produtos_ids)
        self.criar_produto(random.randint(1, 999999), "setup produto")
        return self.produtos_ids[-1] if self.produtos_ids else None

    def garantir_produto_com_estoque(self) -> int | None:
        if self.produtos_com_estoque:
            return random.choice(self.produtos_com_estoque)
        self.criar_produto(random.randint(1, 999999), "setup produto com estoque")
        return self.produtos_com_estoque[-1] if self.produtos_com_estoque else self.garantir_produto()

    def garantir_pessoa(self) -> int | None:
        if self.pessoas_ids:
            return random.choice(self.pessoas_ids)
        self.atualizar_amostras_rapida()
        if self.pessoas_ids:
            return random.choice(self.pessoas_ids)
        self.criar_pessoa(random.randint(1, 999999), "setup pessoa")
        return self.pessoas_ids[-1] if self.pessoas_ids else None

    def garantir_pedido(self) -> int | None:
        if self.pedidos_ids:
            return random.choice(self.pedidos_ids)
        self.atualizar_amostras_rapida()
        if self.pedidos_ids:
            return random.choice(self.pedidos_ids)
        self.criar_pedido(random.randint(1, 999999), "setup pedido")
        return self.pedidos_ids[-1] if self.pedidos_ids else None

    def payload_produto(self, prefixo: str, indice: int) -> dict[str, Any]:
        return {
            "nome": f"{prefixo} {indice}-{random.randint(1, 999999)}",
            "descricao": "Produto criado pelo teste automatico completo SQL local com busca LIKE",
            "valor": round(random.uniform(50, 1000), 2),
            "quantidade": random.randint(10000, 20000),
        }

    def request(
        self,
        method: str,
        path: str,
        *,
        json: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
        timeout: int = REQUEST_TIMEOUT,
        nome: str,
    ) -> Resultado:
        resultado = self._request(method, path, json=json, params=params, timeout=timeout, nome=nome)
        self.resultados.append(resultado)
        self.imprimir_resultado(resultado)
        return resultado

    def request_setup(
        self,
        method: str,
        path: str,
        *,
        json: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
        timeout: int = REQUEST_TIMEOUT,
        nome: str,
    ) -> Resultado:
        resultado = self._request(method, path, json=json, params=params, timeout=timeout, nome=nome)
        self.imprimir_resultado(resultado)
        return resultado

    def _request(
        self,
        method: str,
        path: str,
        *,
        json: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
        timeout: int,
        nome: str,
    ) -> Resultado:
        url = f"{BASE_URL}{path}"
        inicio = time.perf_counter()
        try:
            response = self.session.request(method, url, json=json, params=params, timeout=timeout)
            tempo_ms = (time.perf_counter() - inicio) * 1000
            sucesso = 200 <= response.status_code < 400
            resultado = Resultado(
                nome=nome,
                method=method,
                path=path,
                status_code=response.status_code,
                tempo_ms=tempo_ms,
                sucesso=sucesso,
                erro=None if sucesso else response.text[:500],
            )
            resultado._response_json = self._try_json(response)  # type: ignore[attr-defined]
            return resultado
        except requests.Timeout as exc:
            tempo_ms = (time.perf_counter() - inicio) * 1000
            return Resultado(nome, method, path, "TIMEOUT", tempo_ms, False, str(exc))
        except requests.RequestException as exc:
            tempo_ms = (time.perf_counter() - inicio) * 1000
            return Resultado(nome, method, path, "ERRO", tempo_ms, False, str(exc))

    def imprimir_resultado(self, resultado: Resultado) -> None:
        status_texto = "OK" if resultado.sucesso else "ERRO"
        print(
            f"{status_texto}: {resultado.method} {resultado.path} | "
            f"status={resultado.status_code} | tempo={resultado.tempo_ms:.2f} ms"
        )
        if resultado.erro:
            print(f"Detalhe: {resultado.erro}")

    def _try_json(self, response: requests.Response) -> Any:
        try:
            return response.json()
        except ValueError:
            return None

    def response_json(self, resultado: Resultado | None) -> Any:
        if resultado is None:
            return None
        return getattr(resultado, "_response_json", None)

    def imprimir_relatorio_preparacao(self) -> None:
        print("\n==================================")
        print("RELATORIO DE PREPARACAO DA BASE")
        print("==================================")
        for nome, tempo_ms in self.tempos_preparacao.items():
            print(f"{nome}: {tempo_ms:.2f} ms")
        print("Principal gargalo antes da refatoracao: chamadas HTTP sequenciais com commit e metricas por registro.")
        print("Otimizacao aplicada: cache de base existente e carga em lote via endpoint real /seed/incluir-tudo/{quantidade}.")
        print("Estimativa de ganho: com cache, a carga cai para 0 chamadas; recriando, cai de ~30.000 chamadas para 1 carga e 1 limpeza.")
        for item in self.relatorio_preparacao:
            print(item)
        print("==================================")

    def imprimir_resumo(self) -> None:
        sucessos = [resultado for resultado in self.resultados if resultado.sucesso]
        erros = [resultado for resultado in self.resultados if not resultado.sucesso]
        endpoints_sucesso = sorted({resultado.nome for resultado in sucessos})
        endpoints_erro = sorted({resultado.nome for resultado in erros})

        print("\n==================================")
        print("TESTE AUTOMATICO COMPLETO SQL LOCAL")
        print("==================================")
        print(f"API: {'OK' if self.api_ok else 'ERRO'}")
        print(f"Banco SQL local: {'OK' if self.banco_ok else 'ERRO'}")
        print(f"produtos esperados: {TOTAL_PRODUTOS_ESPERADOS}")
        print(f"pessoas esperadas: {TOTAL_PESSOAS_ESPERADAS}")
        print(f"pedidos esperados: {TOTAL_PEDIDOS_ESPERADOS}")
        print(f"RECRIAR_BASE: {RECRIAR_BASE}")
        print(f"execucoes aleatorias configuradas: {TOTAL_EXECUCOES}")
        print(f"chamadas realizadas: {len(self.resultados)}")
        print(f"chamadas com sucesso: {len(sucessos)}")
        print(f"chamadas com erro: {len(erros)}")
        print(f"endpoints encontrados: {', '.join(endpoint.nome for endpoint in self.endpoints_encontrados) or 'nenhum'}")
        print(f"endpoints ignorados: {', '.join(endpoint.nome for endpoint in self.endpoints_ignorados) or 'nenhum'}")
        print(f"endpoints executados com sucesso: {', '.join(endpoints_sucesso) or 'nenhum'}")
        print(f"endpoints com erro: {', '.join(endpoints_erro) or 'nenhum'}")
        print(f"metricas geradas: {METRICAS_PADRAO}")
        print("==================================")


if __name__ == "__main__":
    TesteAutomaticoCompleto().executar()
