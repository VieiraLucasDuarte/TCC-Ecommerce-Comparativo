import random
import time

import requests


BASE_URL = "http://localhost:8000"
TOTAL_EXECUCOES = 10
TIMEOUT = 30


resumo = {
    "CRIAR PRODUTO": 0,
    "ATUALIZAR PRODUTO": 0,
    "LISTAR PRODUTOS": 0,
    "BUSCA SEMÂNTICA": 0,
    "CRIAR PEDIDO": 0,
    "ATUALIZAR PEDIDO": 0,
}


def main():
    produtos_ids = buscar_ids("/produtos/", "produtos")
    pedidos_ids = buscar_ids("/pedidos/", "pedidos")
    pessoas_ids = buscar_ids("/pessoas/", "pessoas")

    if not pessoas_ids:
        pessoa = executar_requisicao(
            "SETUP",
            1,
            "POST",
            "/pessoas/",
            json={"nome": "Pessoa Benchmark"},
            pausar=False,
        )
        pessoa_id = extrair_id(pessoa)
        if pessoa_id:
            pessoas_ids.append(pessoa_id)

    for i in range(1, TOTAL_EXECUCOES + 1):
        resposta = criar_produto(i)
        produto_id = extrair_id(resposta)
        if produto_id:
            produtos_ids.append(produto_id)
            resumo["CRIAR PRODUTO"] += 1

    for i in range(1, TOTAL_EXECUCOES + 1):
        if not produtos_ids:
            print("Sem produtos para atualizar.")
            break
        produto_id = random.choice(produtos_ids)
        resposta = atualizar_produto(i, produto_id)
        if resposta is not None and resposta.ok:
            resumo["ATUALIZAR PRODUTO"] += 1

    for i in range(1, TOTAL_EXECUCOES + 1):
        resposta = executar_requisicao("GET /produtos", i, "GET", "/produtos/")
        if resposta is not None and resposta.ok:
            resumo["LISTAR PRODUTOS"] += 1

    for i in range(1, TOTAL_EXECUCOES + 1):
        resposta = buscar_produtos(i)
        if resposta is not None and resposta.ok:
            resumo["BUSCA SEMÂNTICA"] += 1

    for i in range(1, TOTAL_EXECUCOES + 1):
        if not pessoas_ids or not produtos_ids:
            print("Sem pessoa ou produto para criar pedido.")
            break
        resposta = criar_pedido(i, random.choice(pessoas_ids), random.choice(produtos_ids))
        pedido_id = extrair_id(resposta)
        if pedido_id:
            pedidos_ids.append(pedido_id)
            resumo["CRIAR PEDIDO"] += 1

    for i in range(1, TOTAL_EXECUCOES + 1):
        if not pedidos_ids or not produtos_ids:
            print("Sem pedido ou produto para atualizar pedido.")
            break
        resposta = atualizar_pedido(i, random.choice(pedidos_ids), random.choice(produtos_ids))
        if resposta is not None and resposta.ok:
            resumo["ATUALIZAR PEDIDO"] += 1

    imprimir_resumo()


def criar_produto(i):
    payloads = [
        {
            "nome": f"Produto Benchmark {i}",
            "descricao": "Produto criado para benchmark",
            "valor": round(random.uniform(10, 1000), 2),
            "quantidade": random.randint(10, 100),
        },
        {
            "nome": f"Produto Benchmark {i}",
            "descricao": "Produto criado para benchmark",
            "preco": round(random.uniform(10, 1000), 2),
            "estoque": random.randint(10, 100),
        },
    ]
    return executar_com_payloads("POST /produtos", i, "POST", "/produtos/", payloads)


def atualizar_produto(i, produto_id):
    payloads = [
        {
            "nome": f"Produto Atualizado {i}",
            "descricao": "Atualizado benchmark",
            "valor": round(random.uniform(10, 1000), 2),
            "quantidade": random.randint(10, 100),
        },
        {
            "nome": f"Produto Atualizado {i}",
            "descricao": "Atualizado benchmark",
            "preco": round(random.uniform(10, 1000), 2),
            "estoque": random.randint(10, 100),
        },
    ]
    return executar_com_payloads(
        f"PUT /produtos/{produto_id}",
        i,
        "PUT",
        f"/produtos/{produto_id}",
        payloads,
    )


def buscar_produtos(i):
    resposta = executar_requisicao(
        "GET /produtos/busca/semantica",
        i,
        "GET",
        "/produtos/busca/semantica",
        params={"texto": "mouse"},
        pausar=False,
    )
    if resposta is not None and resposta.status_code not in (404, 405):
        time.sleep(1)
        return resposta

    return executar_requisicao(
        "GET /produtos/busca/like",
        i,
        "GET",
        "/produtos/busca/like",
        params={"termo": "mouse"},
    )


def criar_pedido(i, pessoa_id, produto_id):
    payloads = [
        {
            "id_pessoa": pessoa_id,
            "itens": [{"id_produto": produto_id, "quantidade": 1}],
        },
        {
            "pessoa_id": pessoa_id,
            "itens": [{"produto_id": produto_id, "quantidade": 1}],
        },
        {
            "id_pessoa": pessoa_id,
            "produtos": [{"id_produto": produto_id, "quantidade": 1}],
        },
    ]
    return executar_com_payloads("POST /pedidos", i, "POST", "/pedidos/", payloads)


def atualizar_pedido(i, pedido_id, produto_id):
    payloads = [
        {"itens": [{"id_produto": produto_id, "quantidade": random.randint(1, 3)}]},
        {"itens": [{"produto_id": produto_id, "quantidade": random.randint(1, 3)}]},
        {"produtos": [{"id_produto": produto_id, "quantidade": random.randint(1, 3)}]},
    ]
    return executar_com_payloads(
        f"PUT /pedidos/{pedido_id}",
        i,
        "PUT",
        f"/pedidos/{pedido_id}",
        payloads,
    )


def buscar_ids(endpoint, nome):
    try:
        resposta = requests.get(f"{BASE_URL}{endpoint}", timeout=TIMEOUT)
        if not resposta.ok:
            print(f"Não foi possível buscar {nome}. Status: {resposta.status_code}")
            return []

        dados = resposta.json()
        if not isinstance(dados, list):
            return []

        ids = [item["id"] for item in dados if isinstance(item, dict) and item.get("id")]
        print(f"{nome.capitalize()} encontrados: {len(ids)}")
        return ids
    except requests.RequestException as exc:
        print(f"Erro ao buscar {nome}: {exc}")
        return []


def executar_com_payloads(nome, i, metodo, endpoint, payloads):
    ultima_resposta = None
    for payload in payloads:
        resposta = executar_requisicao(
            nome,
            i,
            metodo,
            endpoint,
            json=payload,
            pausar=False,
        )
        ultima_resposta = resposta
        if resposta is not None and resposta.status_code not in (400, 404, 405, 422):
            time.sleep(1)
            return resposta

    time.sleep(1)
    return ultima_resposta


def executar_requisicao(nome, i, metodo, endpoint, json=None, params=None, pausar=True):
    url = f"{BASE_URL}{endpoint}"
    inicio = time.perf_counter()

    try:
        resposta = requests.request(
            metodo,
            url,
            json=json,
            params=params,
            timeout=TIMEOUT,
        )
        tempo_ms = (time.perf_counter() - inicio) * 1000
        print(f"[{i}/{TOTAL_EXECUCOES}] {nome}")
        print(f"Status: {resposta.status_code}")
        print(f"Tempo: {tempo_ms:.2f} ms")
        print()
    except requests.RequestException as exc:
        tempo_ms = (time.perf_counter() - inicio) * 1000
        print(f"[{i}/{TOTAL_EXECUCOES}] {nome}")
        print(f"Erro: {exc}")
        print(f"Tempo: {tempo_ms:.2f} ms")
        print()
        resposta = None

    if pausar:
        time.sleep(1)

    return resposta


def extrair_id(resposta):
    if resposta is None or not resposta.ok:
        return None

    try:
        dados = resposta.json()
    except ValueError:
        return None

    if isinstance(dados, dict):
        return dados.get("id")

    return None


def imprimir_resumo():
    print("==================================")
    print(f"CRIAR PRODUTO: {resumo['CRIAR PRODUTO']} execuções")
    print(f"ATUALIZAR PRODUTO: {resumo['ATUALIZAR PRODUTO']} execuções")
    print(f"LISTAR PRODUTOS: {resumo['LISTAR PRODUTOS']} execuções")
    print(f"BUSCA SEMÂNTICA: {resumo['BUSCA SEMÂNTICA']} execuções")
    print(f"CRIAR PEDIDO: {resumo['CRIAR PEDIDO']} execuções")
    print(f"ATUALIZAR PEDIDO: {resumo['ATUALIZAR PEDIDO']} execuções")
    print("==================================")


if __name__ == "__main__":
    main()
