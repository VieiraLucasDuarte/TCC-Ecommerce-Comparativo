import random
import time
from dataclasses import dataclass
from typing import Any, Callable

import requests


BASE_URL = "http://localhost:8000"
QDRANT_URL = "http://localhost:6333"
QDRANT_CHECK_ENDPOINTS = ("/collections", "/healthz", "/")
TOTAL_PRODUTOS_ESPERADOS = 10000
TOTAL_PESSOAS_ESPERADAS = 10000
TOTAL_PEDIDOS_ESPERADOS = 10000
TOTAL_EXECUCOES = 100
REQUEST_TIMEOUT = 60
POPULAR_TIMEOUT = 1800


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
    Endpoint("criar produto", "POST", "/produtos"),
    Endpoint("atualizar produto", "PUT", "/produtos/{produto_id}"),
    Endpoint("consultar produto", "GET", "/produtos"),
    Endpoint("consulta semantica de produto", "GET", "/produtos/busca/semantica"),
    Endpoint("listar produto", "GET", "/produtos"),
    Endpoint("buscar produto por ID", "GET", "/produtos/{produto_id}"),
    Endpoint("deletar produto", "DELETE", "/produtos/{produto_id}"),
    Endpoint("criar pessoa", "POST", "/pessoas"),
    Endpoint("atualizar pessoa", "PUT", "/pessoas/{pessoa_id}"),
    Endpoint("consultar pessoa", "GET", "/pessoas"),
    Endpoint("listar pessoa", "GET", "/pessoas"),
    Endpoint("buscar pessoa por ID", "GET", "/pessoas/{pessoa_id}"),
    Endpoint("deletar pessoa", "DELETE", "/pessoas/{pessoa_id}"),
    Endpoint("criar pedido", "POST", "/pedidos"),
    Endpoint("atualizar pedido", "PUT", "/pedidos/{pedido_id}"),
    Endpoint("consultar pedido", "GET", "/pedidos"),
    Endpoint("listar pedido", "GET", "/pedidos"),
    Endpoint("buscar pedido por ID", "GET", "/pedidos/{pedido_id}"),
    Endpoint("deletar pedido", "DELETE", "/pedidos/{pedido_id}"),
]


class TesteAutomaticoCompleto:
    def __init__(self) -> None:
        self.session = requests.Session()
        self.rotas_existentes: set[tuple[str, str]] = set()
        self.endpoints_encontrados: list[Endpoint] = []
        self.endpoints_ignorados: list[Endpoint] = []
        self.resultados: list[Resultado] = []
        self.produtos_ids: list[str] = []
        self.pessoas_ids: list[str] = []
        self.pedidos_ids: list[str] = []
        self.produtos_temporarios: list[str] = []
        self.pessoas_temporarias: list[str] = []
        self.pedidos_temporarios: list[str] = []

    def executar(self) -> None:
        if not self.validar_servicos():
            self.imprimir_resumo()
            return

        self.carregar_rotas()
        self.classificar_endpoints()
        self.popular_base()
        self.atualizar_amostras()
        self.executar_fluxo_dirigido()
        self.executar_chamadas_aleatorias()
        self.imprimir_resumo()

    def validar_servicos(self) -> bool:
        api_ok = self.validar_fastapi()
        qdrant_ok = self.validar_qdrant()

        print(f"API FastAPI: {'OK' if api_ok else 'ERRO'}")
        print(f"Qdrant: {'OK' if qdrant_ok else 'ERRO'}")

        if not api_ok:
            print("Teste interrompido: API FastAPI indisponivel.")
            return False

        if not qdrant_ok:
            print("Teste interrompido: Qdrant nao respondeu aos endpoints testados.")
            return False

        return True

    def validar_fastapi(self) -> bool:
        ok, _ = self.validar_endpoint_http(
            f"{BASE_URL}/docs",
            "Verificacao da API FastAPI",
            aceitar_resposta_http=False,
        )
        return ok

    def validar_qdrant(self) -> bool:
        houve_resposta = False

        for endpoint in QDRANT_CHECK_ENDPOINTS:
            url = f"{QDRANT_URL}{endpoint}"
            ok, respondeu = self.validar_endpoint_http(
                url,
                "Verificacao do Qdrant",
                aceitar_resposta_http=True,
            )

            houve_resposta = houve_resposta or respondeu
            if ok:
                return True

            print(f"WARNING: health check do Qdrant falhou em {url}; tentando proximo endpoint.")

        if houve_resposta:
            print("WARNING: Qdrant respondeu HTTP, mas nenhum endpoint de verificacao retornou sucesso claro.")
            return True

        return False

    def validar_endpoint_http(
        self,
        url: str,
        descricao: str,
        *,
        aceitar_resposta_http: bool,
    ) -> tuple[bool, bool]:
        try:
            response = self.session.get(url, timeout=REQUEST_TIMEOUT)
            body_preview = response.text[:500].replace("\n", " ")
            json_valido = self._response_tem_json_valido(response)

            print(f"{descricao} URL: {url}")
            print(f"{descricao} status: {response.status_code}")
            print(f"{descricao} resposta: {body_preview}")

            if response.status_code == 200:
                return True, True

            if json_valido:
                print(f"WARNING: {descricao} retornou JSON valido com status {response.status_code}.")
                return True, True

            if aceitar_resposta_http:
                return False, True

            return False, True
        except requests.RequestException as exc:
            print(f"{descricao} URL: {url}")
            print(f"{descricao} erro: {exc}")
            return False, False

    def _response_tem_json_valido(self, response: requests.Response) -> bool:
        try:
            response.json()
            return True
        except ValueError:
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

        paths = openapi.get("paths", {})
        for path, operations in paths.items():
            if not isinstance(operations, dict):
                continue
            for method in operations:
                method_upper = method.upper()
                if method_upper in {"GET", "POST", "PUT", "DELETE", "PATCH"}:
                    self.rotas_existentes.add((method_upper, path))

    def classificar_endpoints(self) -> None:
        for endpoint in ENDPOINTS_DESEJADOS:
            if self.endpoint_existe(endpoint.method, endpoint.path):
                self.endpoints_encontrados.append(endpoint)
            else:
                self.endpoints_ignorados.append(endpoint)
                print(f"Endpoint não encontrado ou não implementado: {endpoint.nome}")

    def endpoint_existe(self, method: str, path: str) -> bool:
        return (method.upper(), path) in self.rotas_existentes

    def popular_base(self) -> None:
        if not self.endpoint_existe("POST", "/testes/popular"):
            print("Endpoint não encontrado ou não implementado: popular base de testes")
            return

        quantidade = max(
            TOTAL_PRODUTOS_ESPERADOS,
            TOTAL_PESSOAS_ESPERADAS,
            TOTAL_PEDIDOS_ESPERADOS,
        )
        print(f"Populando base com {quantidade} produtos, pessoas e pedidos...")
        resultado = self.request(
            "POST",
            "/testes/popular",
            params={"quantidade": quantidade},
            timeout=POPULAR_TIMEOUT,
            nome="popular base de testes",
        )

        if resultado and resultado.sucesso:
            print("Carga inicial concluida.")
        else:
            print("Carga inicial falhou; o teste seguira com os dados disponiveis.")

    def atualizar_amostras(self) -> None:
        self.produtos_ids = self.ids_de_lista("/produtos")
        self.pessoas_ids = self.ids_de_lista("/pessoas")
        self.pedidos_ids = self.ids_de_lista("/pedidos")

    def ids_de_lista(self, path: str) -> list[str]:
        method = "GET"
        if not self.endpoint_existe(method, path):
            return []

        resultado = self.request(method, path, nome=f"amostrar {path}")
        if resultado is None or not resultado.sucesso:
            return []
        data = self.response_json(resultado)

        if not isinstance(data, list):
            return []

        return [
            item["id"]
            for item in data
            if isinstance(item, dict) and isinstance(item.get("id"), str)
        ]

    def executar_fluxo_dirigido(self) -> None:
        print("Executando endpoints principais em fluxo dirigido...")
        for endpoint in self.endpoints_encontrados:
            self.executar_endpoint(endpoint, indice=0)
            self.atualizar_amostras_se_necessario(endpoint)

    def executar_chamadas_aleatorias(self) -> None:
        if not self.endpoints_encontrados:
            print("Nenhum endpoint principal encontrado para execucao aleatoria.")
            return

        print(f"Executando {TOTAL_EXECUCOES} chamadas aleatorias...")
        for indice in range(1, TOTAL_EXECUCOES + 1):
            endpoint = random.choice(self.endpoints_encontrados)
            print(f"[{indice}/{TOTAL_EXECUCOES}] {endpoint.method} {endpoint.path} - {endpoint.nome}")
            self.executar_endpoint(endpoint, indice=indice)
            self.atualizar_amostras_se_necessario(endpoint)

    def atualizar_amostras_se_necessario(self, endpoint: Endpoint) -> None:
        if endpoint.path.startswith(("/produtos", "/pessoas", "/pedidos")):
            self.atualizar_amostras()

    def executar_endpoint(self, endpoint: Endpoint, indice: int) -> Resultado | None:
        try:
            return {
                ("POST", "/produtos"): self.criar_produto,
                ("PUT", "/produtos/{produto_id}"): self.atualizar_produto,
                ("GET", "/produtos"): self.listar_produtos,
                ("GET", "/produtos/busca/semantica"): self.busca_semantica_produto,
                ("GET", "/produtos/{produto_id}"): self.buscar_produto_por_id,
                ("DELETE", "/produtos/{produto_id}"): self.deletar_produto,
                ("POST", "/pessoas"): self.criar_pessoa,
                ("PUT", "/pessoas/{pessoa_id}"): self.atualizar_pessoa,
                ("GET", "/pessoas"): self.listar_pessoas,
                ("GET", "/pessoas/{pessoa_id}"): self.buscar_pessoa_por_id,
                ("DELETE", "/pessoas/{pessoa_id}"): self.deletar_pessoa,
                ("POST", "/pedidos"): self.criar_pedido,
                ("PUT", "/pedidos/{pedido_id}"): self.atualizar_pedido,
                ("GET", "/pedidos"): self.listar_pedidos,
                ("GET", "/pedidos/{pedido_id}"): self.buscar_pedido_por_id,
                ("DELETE", "/pedidos/{pedido_id}"): self.deletar_pedido,
            }[(endpoint.method, endpoint.path)](indice, endpoint.nome)
        except KeyError:
            print(f"Endpoint não encontrado ou não implementado: {endpoint.nome}")
            return None
        except Exception as exc:
            resultado = Resultado(
                nome=endpoint.nome,
                method=endpoint.method,
                path=endpoint.path,
                status_code="ERRO",
                tempo_ms=0.0,
                sucesso=False,
                erro=str(exc),
            )
            self.resultados.append(resultado)
            print(f"Falha inesperada em {endpoint.nome}: {exc}")
            return resultado

    def criar_produto(self, indice: int, nome: str = "criar produto") -> Resultado:
        payload = self.payload_produto("Produto Teste Automatico", indice)
        resultado = self.request("POST", "/produtos", json=payload, nome=nome)
        data = self.response_json(resultado)
        if isinstance(data, dict) and data.get("id"):
            produto_id = data["id"]
            self.produtos_ids.append(produto_id)
            self.produtos_temporarios.append(produto_id)
        return resultado

    def atualizar_produto(self, indice: int, nome: str = "atualizar produto") -> Resultado:
        produto_id = self.garantir_produto()
        path = f"/produtos/{produto_id}" if produto_id else "/produtos/produto_inexistente"
        payload = self.payload_produto("Produto Atualizado Teste Automatico", indice)
        return self.request("PUT", path, json=payload, nome=nome)

    def listar_produtos(self, indice: int, nome: str = "listar produto") -> Resultado:
        return self.request("GET", "/produtos", nome=nome)

    def busca_semantica_produto(self, indice: int, nome: str = "consulta semantica de produto") -> Resultado:
        return self.request(
            "GET",
            "/produtos/busca/semantica",
            params={"texto": "mouse gamer", "limit": 10},
            nome=nome,
        )

    def buscar_produto_por_id(self, indice: int, nome: str = "buscar produto por ID") -> Resultado:
        produto_id = self.garantir_produto()
        path = f"/produtos/{produto_id}" if produto_id else "/produtos/produto_inexistente"
        return self.request("GET", path, nome=nome)

    def deletar_produto(self, indice: int, nome: str = "deletar produto") -> Resultado:
        produto_id = self.criar_recurso_temporario(self.criar_produto, self.produtos_temporarios)
        path = f"/produtos/{produto_id}" if produto_id else "/produtos/produto_inexistente"
        return self.request("DELETE", path, nome=nome)

    def criar_pessoa(self, indice: int, nome: str = "criar pessoa") -> Resultado:
        payload = {"nome": f"Pessoa Teste Automatico {indice}-{random.randint(1, 999999)}"}
        resultado = self.request("POST", "/pessoas", json=payload, nome=nome)
        data = self.response_json(resultado)
        if isinstance(data, dict) and data.get("id"):
            pessoa_id = data["id"]
            self.pessoas_ids.append(pessoa_id)
            self.pessoas_temporarias.append(pessoa_id)
        return resultado

    def atualizar_pessoa(self, indice: int, nome: str = "atualizar pessoa") -> Resultado:
        pessoa_id = self.garantir_pessoa()
        path = f"/pessoas/{pessoa_id}" if pessoa_id else "/pessoas/pessoa_inexistente"
        payload = {"nome": f"Pessoa Atualizada Teste Automatico {indice}"}
        return self.request("PUT", path, json=payload, nome=nome)

    def listar_pessoas(self, indice: int, nome: str = "listar pessoa") -> Resultado:
        return self.request("GET", "/pessoas", nome=nome)

    def buscar_pessoa_por_id(self, indice: int, nome: str = "buscar pessoa por ID") -> Resultado:
        pessoa_id = self.garantir_pessoa()
        path = f"/pessoas/{pessoa_id}" if pessoa_id else "/pessoas/pessoa_inexistente"
        return self.request("GET", path, nome=nome)

    def deletar_pessoa(self, indice: int, nome: str = "deletar pessoa") -> Resultado:
        pessoa_id = self.criar_recurso_temporario(self.criar_pessoa, self.pessoas_temporarias)
        path = f"/pessoas/{pessoa_id}" if pessoa_id else "/pessoas/pessoa_inexistente"
        return self.request("DELETE", path, nome=nome)

    def criar_pedido(self, indice: int, nome: str = "criar pedido") -> Resultado:
        pessoa_id = self.garantir_pessoa()
        produto_id = self.garantir_produto()
        payload = {
            "id_pessoa": pessoa_id,
            "itens": [{"id_produto": produto_id, "quantidade": 1}],
        }
        resultado = self.request("POST", "/pedidos", json=payload, nome=nome)
        data = self.response_json(resultado)
        if isinstance(data, dict) and data.get("id"):
            pedido_id = data["id"]
            self.pedidos_ids.append(pedido_id)
            self.pedidos_temporarios.append(pedido_id)
        return resultado

    def atualizar_pedido(self, indice: int, nome: str = "atualizar pedido") -> Resultado:
        pedido_id = self.garantir_pedido()
        produto_id = self.garantir_produto()
        path = f"/pedidos/{pedido_id}" if pedido_id else "/pedidos/pedido_inexistente"
        payload = {"itens": [{"id_produto": produto_id, "quantidade": 1}]}
        return self.request("PUT", path, json=payload, nome=nome)

    def listar_pedidos(self, indice: int, nome: str = "listar pedido") -> Resultado:
        return self.request("GET", "/pedidos", nome=nome)

    def buscar_pedido_por_id(self, indice: int, nome: str = "buscar pedido por ID") -> Resultado:
        pedido_id = self.garantir_pedido()
        path = f"/pedidos/{pedido_id}" if pedido_id else "/pedidos/pedido_inexistente"
        return self.request("GET", path, nome=nome)

    def deletar_pedido(self, indice: int, nome: str = "deletar pedido") -> Resultado:
        pedido_id = self.criar_recurso_temporario(self.criar_pedido, self.pedidos_temporarios)
        path = f"/pedidos/{pedido_id}" if pedido_id else "/pedidos/pedido_inexistente"
        return self.request("DELETE", path, nome=nome)

    def criar_recurso_temporario(
        self,
        criador: Callable[[int, str], Resultado],
        lista_temporarios: list[str],
    ) -> str | None:
        antes = set(lista_temporarios)
        criador(random.randint(1, 999999), "setup recurso temporario")
        novos = [item for item in lista_temporarios if item not in antes]
        return novos[-1] if novos else None

    def garantir_produto(self) -> str | None:
        self.produtos_ids = self.produtos_ids or self.ids_de_lista("/produtos")
        if self.produtos_ids:
            return random.choice(self.produtos_ids)
        self.criar_produto(random.randint(1, 999999), "setup produto")
        return self.produtos_ids[-1] if self.produtos_ids else None

    def garantir_pessoa(self) -> str | None:
        self.pessoas_ids = self.pessoas_ids or self.ids_de_lista("/pessoas")
        if self.pessoas_ids:
            return random.choice(self.pessoas_ids)
        self.criar_pessoa(random.randint(1, 999999), "setup pessoa")
        return self.pessoas_ids[-1] if self.pessoas_ids else None

    def garantir_pedido(self) -> str | None:
        self.pedidos_ids = self.pedidos_ids or self.ids_de_lista("/pedidos")
        if self.pedidos_ids:
            return random.choice(self.pedidos_ids)
        self.criar_pedido(random.randint(1, 999999), "setup pedido")
        return self.pedidos_ids[-1] if self.pedidos_ids else None

    def payload_produto(self, prefixo: str, indice: int) -> dict[str, Any]:
        return {
            "nome": f"{prefixo} {indice}-{random.randint(1, 999999)}",
            "descricao": "Mouse gamer RGB criado pelo teste automatico completo",
            "valor": round(random.uniform(50, 1000), 2),
            "quantidade": random.randint(50, 200),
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
        url = f"{BASE_URL}{path}"
        inicio = time.perf_counter()

        try:
            response = self.session.request(
                method,
                url,
                json=json,
                params=params,
                timeout=timeout,
            )
            tempo_ms = (time.perf_counter() - inicio) * 1000
            sucesso = 200 <= response.status_code < 400
            erro = None if sucesso else response.text[:500]
            resultado = Resultado(nome, method, path, response.status_code, tempo_ms, sucesso, erro)
            resultado._response_json = self._try_json(response)  # type: ignore[attr-defined]
        except requests.Timeout as exc:
            tempo_ms = (time.perf_counter() - inicio) * 1000
            resultado = Resultado(nome, method, path, "TIMEOUT", tempo_ms, False, str(exc))
        except requests.RequestException as exc:
            tempo_ms = (time.perf_counter() - inicio) * 1000
            resultado = Resultado(nome, method, path, "ERRO", tempo_ms, False, str(exc))

        self.resultados.append(resultado)
        status = "OK" if resultado.sucesso else "ERRO"
        print(
            f"{status}: {method} {path} | status={resultado.status_code} | "
            f"tempo={resultado.tempo_ms:.2f} ms"
        )
        if resultado.erro:
            print(f"Detalhe: {resultado.erro}")
        return resultado

    def _try_json(self, response: requests.Response) -> Any:
        try:
            return response.json()
        except ValueError:
            return None

    def response_json(self, resultado: Resultado | None) -> Any:
        if resultado is None:
            return None
        return getattr(resultado, "_response_json", None)

    def imprimir_resumo(self) -> None:
        sucessos = [resultado for resultado in self.resultados if resultado.sucesso]
        erros = [resultado for resultado in self.resultados if not resultado.sucesso]
        endpoints_sucesso = sorted({resultado.nome for resultado in sucessos})
        endpoints_erro = sorted({resultado.nome for resultado in erros})

        print("\n==================================")
        print("TESTE AUTOMATICO COMPLETO QDRANT")
        print("==================================")
        print(f"Total de produtos esperados: {TOTAL_PRODUTOS_ESPERADOS}")
        print(f"Total de pessoas esperadas: {TOTAL_PESSOAS_ESPERADAS}")
        print(f"Total de pedidos esperados: {TOTAL_PEDIDOS_ESPERADOS}")
        print(f"Total de execucoes aleatorias configuradas: {TOTAL_EXECUCOES}")
        print(f"Total de chamadas HTTP realizadas: {len(self.resultados)}")
        print(f"Chamadas com sucesso: {len(sucessos)}")
        print(f"Chamadas com erro: {len(erros)}")
        print(f"Endpoints encontrados: {', '.join(endpoint.nome for endpoint in self.endpoints_encontrados) or 'nenhum'}")
        print(f"Endpoints ignorados: {', '.join(endpoint.nome for endpoint in self.endpoints_ignorados) or 'nenhum'}")
        print(f"Endpoints executados com sucesso: {', '.join(endpoints_sucesso) or 'nenhum'}")
        print(f"Endpoints com erro: {', '.join(endpoints_erro) or 'nenhum'}")
        print("Metricas salvas pela API em: metricas/<endpoint>/metricas.xlsx")
        print("==================================")


if __name__ == "__main__":
    TesteAutomaticoCompleto().executar()
