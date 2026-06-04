import random
import time

import requests


BASE_URL = "http://localhost:8000"
TOTAL_EXECUCOES = 10
SLEEP_ENTRE_CHAMADAS = 1
REQUEST_TIMEOUT = 30

produtos_criados_ids = []
pedidos_criados_ids = []


def endpoint_from_url(url):
    return url.replace(BASE_URL, "")


def imprimir_erro(method, url, status_code, response_text):
    print(f"Erro: {method} {endpoint_from_url(url)}")
    print(f"Status code: {status_code}")
    print(f"Response text: {response_text}")


def executar_request(method, url, payload=None):
    inicio = time.perf_counter()
    response = None

    try:
        if method == "GET":
            response = requests.get(url, timeout=REQUEST_TIMEOUT)
        elif method == "POST":
            response = requests.post(url, json=payload, timeout=REQUEST_TIMEOUT)
        elif method == "PUT":
            response = requests.put(url, json=payload, timeout=REQUEST_TIMEOUT)
        else:
            raise ValueError(f"Metodo nao suportado: {method}")

        tempo_ms = (time.perf_counter() - inicio) * 1000
        print(f"Status: {response.status_code}")
        print(f"Tempo script: {tempo_ms:.2f} ms")

        if response.status_code >= 400:
            imprimir_erro(method, url, response.status_code, response.text)

        return response

    except requests.RequestException as exc:
        tempo_ms = (time.perf_counter() - inicio) * 1000
        print("Status: ERRO")
        print(f"Tempo script: {tempo_ms:.2f} ms")
        imprimir_erro(method, url, "N/A", str(exc))
        return None


def request_get(url):
    return executar_request("GET", url)


def request_post(url, payload):
    return executar_request("POST", url, payload)


def request_put(url, payload):
    return executar_request("PUT", url, payload)


def response_json(response, fallback):
    if response is None or response.status_code >= 400:
        return fallback

    try:
        return response.json()
    except ValueError:
        return fallback


def buscar_produtos():
    response = request_get(f"{BASE_URL}/produtos")
    produtos = response_json(response, [])
    return produtos if isinstance(produtos, list) else []


def buscar_pessoas():
    response = request_get(f"{BASE_URL}/pessoas")
    pessoas = response_json(response, [])
    return pessoas if isinstance(pessoas, list) else []


def buscar_pedidos():
    response = request_get(f"{BASE_URL}/pedidos")
    pedidos = response_json(response, [])
    return pedidos if isinstance(pedidos, list) else []


def criar_pessoa_setup():
    payload = {"nome": "Pessoa Benchmark"}
    response = request_post(f"{BASE_URL}/pessoas", payload)
    pessoa = response_json(response, {})
    return pessoa.get("id") if isinstance(pessoa, dict) else None


def criar_produto_benchmark(i):
    payload = {
        "nome": f"Mouse Gamer Benchmark {i}",
        "descricao": "Mouse gamer RGB criado para teste de benchmark no Qdrant",
        "valor": round(random.uniform(50, 1000), 2),
        "quantidade": random.randint(50, 200),
    }

    response = request_post(f"{BASE_URL}/produtos", payload)
    produto = response_json(response, {})

    if isinstance(produto, dict) and produto.get("id"):
        produtos_criados_ids.append(produto["id"])

    return produto


def atualizar_produto_benchmark(i, produto_id):
    payload = {
        "nome": f"Mouse Gamer Atualizado Benchmark {i}",
        "descricao": "Produto atualizado automaticamente durante benchmark Qdrant",
        "valor": round(random.uniform(50, 1000), 2),
        "quantidade": random.randint(50, 200),
    }

    response = request_put(f"{BASE_URL}/produtos/{produto_id}", payload)
    return response_json(response, {})


def listar_produtos_benchmark(i):
    return buscar_produtos()


def buscar_semantica_benchmark(i):
    response = request_get(f"{BASE_URL}/produtos/busca/semantica?texto=mouse%20gamer&limit=10")
    return response_json(response, [])


def produto_com_estoque(produtos):
    produtos_com_estoque = [
        produto
        for produto in produtos
        if isinstance(produto, dict) and produto.get("id") and produto.get("quantidade", 0) > 5
    ]

    if not produtos_com_estoque:
        produtos_com_estoque = [
            produto
            for produto in produtos
            if isinstance(produto, dict) and produto.get("id") and produto.get("quantidade", 0) > 0
        ]

    if not produtos_com_estoque:
        return None

    return random.choice(produtos_com_estoque)


def garantir_produtos_minimos():
    produtos = buscar_produtos()

    if produtos:
        return produtos

    for i in range(1, 6):
        print(f"[SETUP] POST /produtos")
        criar_produto_benchmark(i)
        time.sleep(SLEEP_ENTRE_CHAMADAS)

    return buscar_produtos()


def garantir_pessoa():
    pessoas = buscar_pessoas()
    if pessoas:
        return random.choice(pessoas).get("id")

    print("[SETUP] POST /pessoas")
    pessoa_id = criar_pessoa_setup()
    time.sleep(SLEEP_ENTRE_CHAMADAS)
    return pessoa_id


def criar_pedido_benchmark(i):
    pessoa_id = garantir_pessoa()
    produtos = garantir_produtos_minimos()
    produto = produto_com_estoque(produtos)

    if not pessoa_id or not produto:
        print("Nao foi possivel criar pedido: pessoa ou produto valido nao encontrado.")
        return {}

    payload = {
        "id_pessoa": pessoa_id,
        "itens": [
            {
                "id_produto": produto["id"],
                "quantidade": 1,
            }
        ],
    }

    response = request_post(f"{BASE_URL}/pedidos", payload)
    pedido = response_json(response, {})

    if isinstance(pedido, dict) and pedido.get("id"):
        pedidos_criados_ids.append(pedido["id"])

    return pedido


def atualizar_pedido_benchmark(i, pedido_id):
    produtos = garantir_produtos_minimos()
    produto = produto_com_estoque(produtos)

    if not produto:
        print("Nao foi possivel atualizar pedido: produto valido nao encontrado.")
        return {}

    payload = {
        "itens": [
            {
                "id_produto": produto["id"],
                "quantidade": 1,
            }
        ],
    }

    response = request_put(f"{BASE_URL}/pedidos/{pedido_id}", payload)
    return response_json(response, {})


def validar_api_online():
    try:
        response = requests.get(f"{BASE_URL}/", timeout=REQUEST_TIMEOUT)
        if response.status_code >= 400:
            print(f"API nao esta online em {BASE_URL}")
            return False
        return True
    except requests.RequestException:
        print(f"API nao esta online em {BASE_URL}")
        return False


def sleep_entre_chamadas():
    time.sleep(SLEEP_ENTRE_CHAMADAS)


def ids_produtos_disponiveis():
    produtos = buscar_produtos()
    ids = [produto.get("id") for produto in produtos if isinstance(produto, dict) and produto.get("id")]
    ids.extend(produtos_criados_ids)
    return list(dict.fromkeys(ids))


def ids_pedidos_disponiveis():
    pedidos = buscar_pedidos()
    ids = [pedido.get("id") for pedido in pedidos if isinstance(pedido, dict) and pedido.get("id")]
    ids.extend(pedidos_criados_ids)
    return list(dict.fromkeys(ids))


def executar_criar_produtos():
    for i in range(1, TOTAL_EXECUCOES + 1):
        print(f"[{i}/{TOTAL_EXECUCOES}] POST /produtos")
        criar_produto_benchmark(i)
        sleep_entre_chamadas()


def executar_atualizar_produtos():
    produto_ids = ids_produtos_disponiveis()

    for i in range(1, TOTAL_EXECUCOES + 1):
        if not produto_ids:
            print(f"[{i}/{TOTAL_EXECUCOES}] PUT /produtos/{{produto_id}}")
            print("Nenhum produto disponivel para atualizar.")
            sleep_entre_chamadas()
            produto_ids = ids_produtos_disponiveis()
            continue

        produto_id = random.choice(produto_ids)
        print(f"[{i}/{TOTAL_EXECUCOES}] PUT /produtos/{produto_id}")
        atualizar_produto_benchmark(i, produto_id)
        sleep_entre_chamadas()


def executar_listar_produtos():
    for i in range(1, TOTAL_EXECUCOES + 1):
        print(f"[{i}/{TOTAL_EXECUCOES}] GET /produtos")
        listar_produtos_benchmark(i)
        sleep_entre_chamadas()


def executar_busca_semantica():
    for i in range(1, TOTAL_EXECUCOES + 1):
        print(f"[{i}/{TOTAL_EXECUCOES}] GET /produtos/busca/semantica?texto=mouse gamer&limit=10")
        buscar_semantica_benchmark(i)
        sleep_entre_chamadas()


def executar_criar_pedidos():
    garantir_pessoa()
    garantir_produtos_minimos()

    for i in range(1, TOTAL_EXECUCOES + 1):
        print(f"[{i}/{TOTAL_EXECUCOES}] POST /pedidos")
        criar_pedido_benchmark(i)
        sleep_entre_chamadas()


def executar_atualizar_pedidos():
    pedido_ids = ids_pedidos_disponiveis()

    if not pedido_ids:
        print("[SETUP] POST /pedidos")
        criar_pedido_benchmark(1)
        sleep_entre_chamadas()
        pedido_ids = ids_pedidos_disponiveis()

    for i in range(1, TOTAL_EXECUCOES + 1):
        if not pedido_ids:
            print(f"[{i}/{TOTAL_EXECUCOES}] PUT /pedidos/{{pedido_id}}")
            print("Nenhum pedido disponivel para atualizar.")
            sleep_entre_chamadas()
            pedido_ids = ids_pedidos_disponiveis()
            continue

        pedido_id = random.choice(pedido_ids)
        print(f"[{i}/{TOTAL_EXECUCOES}] PUT /pedidos/{pedido_id}")
        atualizar_pedido_benchmark(i, pedido_id)
        sleep_entre_chamadas()


def imprimir_resumo():
    print("==================================")
    print("BENCHMARK QDRANT FINALIZADO")
    print(f"Criar Produto: {TOTAL_EXECUCOES} execucoes")
    print(f"Atualizar Produto: {TOTAL_EXECUCOES} execucoes")
    print(f"Listar Produtos: {TOTAL_EXECUCOES} execucoes")
    print(f"Busca Semantica: {TOTAL_EXECUCOES} execucoes")
    print(f"Criar Pedido: {TOTAL_EXECUCOES} execucoes")
    print(f"Atualizar Pedido: {TOTAL_EXECUCOES} execucoes")
    print("==================================")


def main():
    if not validar_api_online():
        return

    executar_criar_produtos()
    executar_atualizar_produtos()
    executar_listar_produtos()
    executar_busca_semantica()
    executar_criar_pedidos()
    executar_atualizar_pedidos()
    imprimir_resumo()


if __name__ == "__main__":
    main()
