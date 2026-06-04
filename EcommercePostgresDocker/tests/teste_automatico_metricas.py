import os
import random
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from collections.abc import Callable
from typing import Any

import requests
from requests.adapters import HTTPAdapter
from faker import Faker


BASE_URL = os.getenv("BASE_URL", "http://localhost:8000").rstrip("/")
RECRIAR_BASE = os.getenv("RECRIAR_BASE", "false").strip().lower() in {
    "1",
    "true",
    "sim",
    "yes",
}
RECRIAR_PRODUTOS = os.getenv("RECRIAR_PRODUTOS", "false").strip().lower() in {
    "1",
    "true",
    "sim",
    "yes",
}
TOTAL_PRODUTOS = int(os.getenv("TOTAL_PRODUTOS", "10000"))
TOTAL_PESSOAS = int(os.getenv("TOTAL_PESSOAS", "10000"))
TOTAL_PEDIDOS = int(os.getenv("TOTAL_PEDIDOS", "10000"))
TOTAL_EXECUCOES = int(os.getenv("TOTAL_EXECUCOES", "100"))
REQUEST_TIMEOUT = int(os.getenv("REQUEST_TIMEOUT", "120"))
POPULAR_TIMEOUT = int(os.getenv("POPULAR_TIMEOUT", "1800"))
LOG_A_CADA = int(os.getenv("LOG_A_CADA", "1000"))
MAX_WORKERS = int(os.getenv("MAX_WORKERS", "10"))

fake = Faker("pt_BR")
session = requests.Session()
thread_local = threading.local()


def configurar_session(sessao: requests.Session) -> requests.Session:
    pool_size = max(MAX_WORKERS * 2, 10)
    adapter = HTTPAdapter(pool_connections=pool_size, pool_maxsize=pool_size)
    sessao.mount("http://", adapter)
    sessao.mount("https://", adapter)
    return sessao


configurar_session(session)


def get_thread_session() -> requests.Session:
    sessao = getattr(thread_local, "session", None)
    if sessao is None:
        sessao = configurar_session(requests.Session())
        thread_local.session = sessao
    return sessao


def request_api(method: str, path: str, **kwargs: Any) -> requests.Response:
    url = f"{BASE_URL}{path}"
    timeout = kwargs.pop("timeout", REQUEST_TIMEOUT)
    return session.request(method, url, timeout=timeout, **kwargs)


def request_api_thread(method: str, path: str, **kwargs: Any) -> requests.Response:
    url = f"{BASE_URL}{path}"
    return get_thread_session().request(method, url, timeout=REQUEST_TIMEOUT, **kwargs)


def response_data(response: requests.Response) -> Any:
    response.raise_for_status()
    payload = response.json()
    if isinstance(payload, dict) and "dados" in payload:
        return payload["dados"]
    return payload


def endpoint_existe(method: str, path: str) -> bool:
    try:
        response = request_api("GET", "/openapi.json")
        response.raise_for_status()
        paths = response.json().get("paths", {})
        operations = paths.get(path, {})
        return method.lower() in operations
    except Exception as exc:
        print(f"Nao foi possivel verificar OpenAPI para {method} {path}: {exc}")
        return False


def popular_base_lote() -> tuple[list[dict], list[dict], list[dict]] | None:
    print("Populando base via lote...")
    try:
        response = request_api(
            "POST",
            "/testes/popular-lote",
            params={
                "quantidade_produtos": TOTAL_PRODUTOS,
                "quantidade_pessoas": TOTAL_PESSOAS,
                "quantidade_pedidos": TOTAL_PEDIDOS,
                "limpar_base": True,
            },
            timeout=POPULAR_TIMEOUT,
        )
        dados = response_data(response)
        print(f"Base populada com sucesso. Retorno: {dados}")
        return listar_recursos()
    except Exception as exc:
        print(f"Falha ao popular base via lote: {exc}")
        return None


def produto_fake(indice: int | None = None) -> dict:
    categorias = [
        "Notebook",
        "Mouse",
        "Teclado",
        "Monitor",
        "Celular",
        "Headset",
        "Cadeira gamer",
        "Webcam",
    ]
    categoria = random.choice(categorias)
    sufixo = indice if indice is not None else random.randint(1, 999999)

    return {
        "nome": f"{categoria} Teste Automatico {sufixo}",
        "descricao": f"{categoria} para teste de metricas com carga automatica",
        "valor": round(random.uniform(20.0, 9000.0), 2),
        "quantidade": random.randint(500, 2000),
    }


def pessoa_fake(indice: int | None = None) -> dict:
    nome = fake.name()
    if indice is not None:
        nome = f"{nome} Teste Automatico {indice}"
    return {"nome": nome}


def escolher_produtos(produtos: list[dict], quantidade_maxima: int = 3) -> list[dict]:
    disponiveis = [produto for produto in produtos if produto.get("quantidade", 0) > 0]
    if not disponiveis:
        raise RuntimeError("Nao ha produtos com estoque para montar pedidos.")

    quantidade = random.randint(1, min(quantidade_maxima, len(disponiveis)))
    escolhidos = random.sample(disponiveis, quantidade)
    return [
        {
            "id_produto": produto["id"],
            "quantidade": random.randint(1, min(3, produto.get("quantidade", 1))),
        }
        for produto in escolhidos
    ]


def pedido_fake(pessoas: list[dict], produtos: list[dict]) -> dict:
    if not pessoas:
        raise RuntimeError("Nao ha pessoas cadastradas para montar pedidos.")

    pessoa = random.choice(pessoas)
    return {
        "id_pessoa": pessoa["id"],
        "itens": escolher_produtos(produtos),
    }


def atualizar_estoque_local(produtos: list[dict], itens: list[dict]) -> None:
    produtos_por_id = {produto["id"]: produto for produto in produtos}
    for item in itens:
        produto = produtos_por_id.get(item["id_produto"])
        if not produto:
            continue

        produto["quantidade"] = max(
            int(produto.get("quantidade", 0)) - int(item["quantidade"]),
            0,
        )


def listar_recursos() -> tuple[list[dict], list[dict], list[dict]]:
    print("Carregando dados atuais da API...")
    produtos = response_data(request_api("GET", "/produtos"))
    pessoas = response_data(request_api("GET", "/pessoas"))
    pedidos = response_data(request_api("GET", "/pedidos"))
    return produtos, pessoas, pedidos


def log_progresso(tipo: str, atual: int, total: int) -> None:
    if atual == total or atual % LOG_A_CADA == 0:
        if tipo == "produtos":
            print(f"Criando produtos: {atual}/{total}")
        else:
            print(f"Carga {tipo}: {atual}/{total}")


def relatorio_carga_produtos(
    total_criado: int,
    inicio: float,
    gargalo: str,
) -> None:
    tempo_total = time.perf_counter() - inicio
    tempo_medio_ms = (tempo_total / total_criado * 1000) if total_criado else 0
    print("Relatorio da carga de produtos:")
    print(f"- produtos criados: {total_criado}")
    print(f"- tempo total da carga: {tempo_total:.2f}s")
    print(f"- tempo medio por produto: {tempo_medio_ms:.2f}ms")
    print(f"- principal gargalo encontrado: {gargalo}")


def criar_produto_worker(indice: int) -> dict:
    response = request_api_thread("POST", "/produtos", json=produto_fake(indice))
    return response_data(response)


def carregar_produtos(produtos: list[dict], quantidade: int) -> None:
    if quantidade <= 0:
        return

    print(
        f"Criando {quantidade} produtos via POST /produtos "
        f"com {MAX_WORKERS} workers..."
    )
    inicio = time.perf_counter()
    criados = 0
    indice_inicial = len(produtos) + 1

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        proximo_indice = 0
        while proximo_indice < quantidade:
            tamanho_lote = min(MAX_WORKERS * 10, quantidade - proximo_indice)
            futures = [
                executor.submit(criar_produto_worker, indice_inicial + proximo_indice + indice)
                for indice in range(tamanho_lote)
            ]
            proximo_indice += tamanho_lote

            for future in as_completed(futures):
                produto = future.result()
                produtos.append(produto)
                criados += 1
                log_progresso("produtos", criados, quantidade)

    relatorio_carga_produtos(
        total_criado=criados,
        inicio=inicio,
        gargalo=(
            "POST /produtos individual com commit, refresh, serializacao e "
            "metricas a cada produto; nao existe endpoint de lote."
        ),
    )


def garantir_produtos_suficientes(produtos: list[dict]) -> None:
    qtd_produtos = len(produtos)
    print(f"Produtos encontrados: {qtd_produtos}. Alvo: {TOTAL_PRODUTOS}.")

    if RECRIAR_PRODUTOS:
        print(
            "RECRIAR_PRODUTOS=True. Este projeto nao possui estrategia segura "
            "para limpar somente produtos sem quebrar pedidos; criando nova massa "
            "sem apagar produtos existentes."
        )
        carregar_produtos(produtos, TOTAL_PRODUTOS)
        return

    if not RECRIAR_BASE and qtd_produtos >= TOTAL_PRODUTOS:
        print("Produtos suficientes encontrados.")
        print("Pulando carga de produtos.")
        relatorio_carga_produtos(
            total_criado=0,
            inicio=time.perf_counter(),
            gargalo="Nenhum: produtos existentes foram reutilizados.",
        )
        return

    quantidade = TOTAL_PRODUTOS if RECRIAR_BASE else max(TOTAL_PRODUTOS - qtd_produtos, 0)
    carregar_produtos(produtos, quantidade)


def carregar_pessoas(pessoas: list[dict], quantidade: int) -> None:
    if quantidade <= 0:
        return

    print(f"Criando {quantidade} pessoas via POST /pessoas...")
    for indice in range(1, quantidade + 1):
        response = request_api("POST", "/pessoas", json=pessoa_fake(len(pessoas) + 1))
        pessoas.append(response_data(response))
        log_progresso("pessoas", indice, quantidade)


def carregar_pedidos(
    pessoas: list[dict],
    produtos: list[dict],
    pedidos: list[dict],
    quantidade: int,
) -> None:
    if quantidade <= 0:
        return

    print(f"Criando {quantidade} pedidos via POST /pedidos...")
    for indice in range(1, quantidade + 1):
        payload = pedido_fake(pessoas, produtos)
        response = request_api("POST", "/pedidos", json=payload)
        pedidos.append(response_data(response))
        atualizar_estoque_local(produtos, payload["itens"])
        log_progresso("pedidos", indice, quantidade)


def garantir_dados_suficientes() -> tuple[list[dict], list[dict], list[dict]]:
    produtos, pessoas, pedidos = listar_recursos()
    qtd_pessoas = len(pessoas)
    qtd_pedidos = len(pedidos)

    print(
        "Dados encontrados: "
        f"{len(produtos)} produtos, {qtd_pessoas} pessoas, {qtd_pedidos} pedidos."
    )

    base_suficiente = (
        len(produtos) >= TOTAL_PRODUTOS
        and qtd_pessoas >= TOTAL_PESSOAS
        and qtd_pedidos >= TOTAL_PEDIDOS
    )
    deve_recriar = RECRIAR_BASE or RECRIAR_PRODUTOS
    if base_suficiente and not deve_recriar:
        print("Base ja possui dados suficientes. Pulando carga inicial.")
        print("Iniciando testes dos endpoints reais...")
        return produtos, pessoas, pedidos

    if endpoint_existe("POST", "/testes/popular-lote"):
        recursos = popular_base_lote()
        if recursos is not None:
            print("Iniciando testes dos endpoints reais...")
            return recursos

        print("Endpoint de lote falhou; usando fallback com endpoints reais.")

    garantir_produtos_suficientes(produtos)

    if RECRIAR_BASE:
        print("RECRIAR_BASE=True: executando nova carga via endpoints reais da API.")
        faltam_pessoas = TOTAL_PESSOAS
        faltam_pedidos = TOTAL_PEDIDOS
    else:
        if qtd_pessoas >= TOTAL_PESSOAS and qtd_pedidos >= TOTAL_PEDIDOS:
            print("Pessoas e pedidos suficientes encontrados. Pulando carga restante.")
            return produtos, pessoas, pedidos

        faltam_pessoas = max(TOTAL_PESSOAS - qtd_pessoas, 0)
        faltam_pedidos = max(TOTAL_PEDIDOS - qtd_pedidos, 0)

    carregar_pessoas(pessoas, faltam_pessoas)
    carregar_pedidos(pessoas, produtos, pedidos, faltam_pedidos)
    print("Iniciando testes dos endpoints reais...")
    return produtos, pessoas, pedidos


def registrar_resultado(nome_endpoint: str, response: requests.Response, inicio: float) -> None:
    duracao_ms = round((time.perf_counter() - inicio) * 1000, 2)
    print(
        f"{nome_endpoint}: status={response.status_code} "
        f"tempo_requisicao_ms={duracao_ms}"
    )
    response.raise_for_status()


def executar_listar_produtos() -> None:
    inicio = time.perf_counter()
    response = request_api("GET", "/produtos")
    registrar_resultado("listarprodutos", response, inicio)


def executar_consulta_produto(produtos: list[dict]) -> None:
    produto = random.choice(produtos)
    inicio = time.perf_counter()
    response = request_api("GET", f"/produtos/{produto['id']}")
    registrar_resultado("consultaproduto", response, inicio)


def executar_consulta_produto_like(produtos: list[dict]) -> None:
    produto = random.choice(produtos)
    termos = [produto["nome"].split()[0], produto["descricao"].split()[0]]
    termo = random.choice([termo for termo in termos if termo])

    inicio = time.perf_counter()
    response = request_api(
        "GET",
        "/produtos/busca/like",
        params={"texto": termo, "limit": random.randint(1, 10)},
    )
    registrar_resultado("consultaprodutolike", response, inicio)


def executar_create_produto(produtos: list[dict]) -> None:
    inicio = time.perf_counter()
    response = request_api("POST", "/produtos", json=produto_fake())
    registrar_resultado("createproduto", response, inicio)
    produtos.append(response_data(response))


def executar_update_produto(produtos: list[dict]) -> None:
    produto = random.choice(produtos)
    inicio = time.perf_counter()
    response = request_api("PUT", f"/produtos/{produto['id']}", json=produto_fake(produto["id"]))
    registrar_resultado("updateproduto", response, inicio)
    produto.update(response_data(response))


def executar_create_pessoa(pessoas: list[dict]) -> None:
    inicio = time.perf_counter()
    response = request_api("POST", "/pessoas", json=pessoa_fake())
    registrar_resultado("createpessoa", response, inicio)
    pessoas.append(response_data(response))


def executar_update_pessoa(pessoas: list[dict]) -> None:
    pessoa = random.choice(pessoas)
    inicio = time.perf_counter()
    response = request_api("PUT", f"/pessoas/{pessoa['id']}", json=pessoa_fake(pessoa["id"]))
    registrar_resultado("updatepessoa", response, inicio)
    pessoa.update(response_data(response))


def executar_consulta_pessoa(pessoas: list[dict]) -> None:
    pessoa = random.choice(pessoas)
    inicio = time.perf_counter()
    response = request_api("GET", f"/pessoas/{pessoa['id']}")
    registrar_resultado("consultapessoa", response, inicio)


def executar_listar_pessoas() -> None:
    inicio = time.perf_counter()
    response = request_api("GET", "/pessoas")
    registrar_resultado("listarpessoas", response, inicio)


def executar_create_pedido(
    pessoas: list[dict],
    produtos: list[dict],
    pedidos: list[dict],
) -> None:
    inicio = time.perf_counter()
    payload = pedido_fake(pessoas, produtos)
    response = request_api("POST", "/pedidos", json=payload)
    registrar_resultado("createpedido", response, inicio)
    pedidos.append(response_data(response))
    atualizar_estoque_local(produtos, payload["itens"])


def executar_update_pedido(
    produtos: list[dict],
    pedidos: list[dict],
) -> None:
    pedido = random.choice(pedidos)
    payload = {"itens": escolher_produtos(produtos)}
    inicio = time.perf_counter()
    response = request_api(
        "PUT",
        f"/pedidos/{pedido['id']}",
        json=payload,
    )
    registrar_resultado("updatepedido", response, inicio)
    pedido.update(response_data(response))
    atualizar_estoque_local(produtos, payload["itens"])


def executar_consulta_pedido(pedidos: list[dict]) -> None:
    pedido = random.choice(pedidos)
    inicio = time.perf_counter()
    response = request_api("GET", f"/pedidos/{pedido['id']}")
    registrar_resultado("consultapedido", response, inicio)


def executar_listar_pedidos() -> None:
    inicio = time.perf_counter()
    response = request_api("GET", "/pedidos")
    registrar_resultado("listarpedidos", response, inicio)


def executar_com_tolerancia(nome: str, operacao: Callable[[], None]) -> bool:
    try:
        operacao()
        return True
    except Exception as exc:
        print(f"ERRO em {nome}: {exc}")
        return False


def main() -> None:
    print(f"API alvo: {BASE_URL}")
    print(f"RECRIAR_BASE: {RECRIAR_BASE}")
    print(f"RECRIAR_PRODUTOS: {RECRIAR_PRODUTOS}")
    print(f"MAX_WORKERS produtos: {MAX_WORKERS}")
    print(
        "Alvos de massa: "
        f"{TOTAL_PRODUTOS} produtos, {TOTAL_PESSOAS} pessoas, {TOTAL_PEDIDOS} pedidos."
    )
    print(f"Total de execucoes aleatorias: {TOTAL_EXECUCOES}")

    produtos, pessoas, pedidos = garantir_dados_suficientes()

    operacoes: list[tuple[str, Callable[[], None]]] = [
        ("GET /produtos/", executar_listar_produtos),
        ("POST /produtos/", lambda: executar_create_produto(produtos)),
        ("PUT /produtos/{produto_id}", lambda: executar_update_produto(produtos)),
        ("GET /produtos/{produto_id}", lambda: executar_consulta_produto(produtos)),
        ("GET /produtos/busca/like", lambda: executar_consulta_produto_like(produtos)),
        ("POST /pessoas/", lambda: executar_create_pessoa(pessoas)),
        ("PUT /pessoas/{pessoa_id}", lambda: executar_update_pessoa(pessoas)),
        ("GET /pessoas/{pessoa_id}", lambda: executar_consulta_pessoa(pessoas)),
        ("GET /pessoas/", executar_listar_pessoas),
        ("POST /pedidos/", lambda: executar_create_pedido(pessoas, produtos, pedidos)),
        ("PUT /pedidos/{pedido_id}", lambda: executar_update_pedido(produtos, pedidos)),
        ("GET /pedidos/{pedido_id}", lambda: executar_consulta_pedido(pedidos)),
        ("GET /pedidos/", executar_listar_pedidos),
    ]

    sucessos = 0
    erros = 0
    for indice in range(1, TOTAL_EXECUCOES + 1):
        print(f"Execucao {indice}/{TOTAL_EXECUCOES}")
        nome, operacao = random.choice(operacoes)
        if executar_com_tolerancia(nome, operacao):
            sucessos += 1
        else:
            erros += 1

    print(f"Teste automatico finalizado. Sucessos: {sucessos}. Erros: {erros}.")


if __name__ == "__main__":
    main()
