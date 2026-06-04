import statistics
import time
from collections import defaultdict
from pathlib import Path

import requests

BASE_URL = "http://127.0.0.1:8000"
EXECUCOES_POR_ENDPOINT = 10
PASTA_METRICAS = Path(__file__).resolve().parents[1] / "metricas"


def chamar(metodo, caminho, **kwargs):
    inicio = time.perf_counter()
    resposta = requests.request(metodo, f"{BASE_URL}{caminho}", timeout=120, **kwargs)
    tempo_cliente = (time.perf_counter() - inicio) * 1000
    tempo_api = resposta.headers.get("X-Tempo-Operacao-ms")
    return resposta, float(tempo_api) if tempo_api else tempo_cliente


def imprimir(endpoint, execucao, resposta, tempo):
    print(f"{endpoint} | execução {execucao} | status {resposta.status_code} | tempo {tempo:.3f} ms")


def main():
    health = requests.get(f"{BASE_URL}/health", timeout=10)
    health.raise_for_status()
    print("API online")

    contagem = requests.get(f"{BASE_URL}/testes/contagem", timeout=120)
    contagem.raise_for_status()
    contagem_json = contagem.json()
    print(f"Contagem atual: {contagem_json}")

    if contagem_json.get("base_com_10000_ou_mais"):
        print("Base ja possui 10000 ou mais itens em produtos, pessoas e pedidos. Pulando popular.")
    else:
        print("Populando base com 10000 produtos, 10000 pessoas e 10000 pedidos")
        popular = requests.post(
            f"{BASE_URL}/testes/popular",
            json={
                "quantidade_produtos": 10000,
                "quantidade_pessoas": 10000,
                "quantidade_pedidos": 10000,
            },
            timeout=1800,
        )
        popular.raise_for_status()
        print(popular.json())

    requests.get(f"{BASE_URL}/produtos", timeout=120)
    requests.get(f"{BASE_URL}/pessoas", timeout=120)
    requests.get(f"{BASE_URL}/pedidos", timeout=120)
    requests.get(f"{BASE_URL}/produtos/busca", params={"termo": "notebook"}, timeout=120)

    produto_payload = {
        "nome": "Produto Benchmark",
        "descricao": "Produto criado durante benchmark automatico",
        "preco": 199.9,
        "categoria": "benchmark",
        "estoque": 100,
    }
    pessoa_payload = {
        "nome": "Pessoa Benchmark",
        "email": "pessoa.benchmark@email.com",
        "documento": "99999999999",
    }

    produto_base = requests.post(f"{BASE_URL}/produtos", json=produto_payload, timeout=120).json()
    pessoa_base = requests.post(f"{BASE_URL}/pessoas", json=pessoa_payload, timeout=120).json()
    pedido_payload = {
        "pessoa_id": pessoa_base["id"],
        "itens": [{"produto_id": produto_base["id"], "quantidade": 1}],
    }
    pedido_base = requests.post(f"{BASE_URL}/pedidos", json=pedido_payload, timeout=120).json()

    cenarios = [
        ("POST /produtos", "POST", "/produtos", {"json": produto_payload}),
        (
            "PUT /produtos/{id}",
            "PUT",
            f"/produtos/{produto_base['id']}",
            {"json": {**produto_payload, "preco": 209.9}},
        ),
        ("GET /produtos", "GET", "/produtos", {}),
        ("GET /produtos/{id}", "GET", f"/produtos/{produto_base['id']}", {}),
        ("GET /produtos/busca", "GET", "/produtos/busca", {"params": {"termo": "produto benchmark"}}),
        ("POST /pessoas", "POST", "/pessoas", {"json": pessoa_payload}),
        ("GET /pessoas", "GET", "/pessoas", {}),
        ("GET /pessoas/{id}", "GET", f"/pessoas/{pessoa_base['id']}", {}),
        ("POST /pedidos", "POST", "/pedidos", {"json": pedido_payload}),
        (
            "PUT /pedidos/{id}",
            "PUT",
            f"/pedidos/{pedido_base['id']}",
            {"json": {"itens": [{"produto_id": produto_base["id"], "quantidade": 2}]}},
        ),
        ("GET /pedidos", "GET", "/pedidos", {}),
        ("GET /pedidos/{id}", "GET", f"/pedidos/{pedido_base['id']}", {}),
    ]

    tempos = defaultdict(list)
    for endpoint, metodo, caminho, kwargs in cenarios:
        for execucao in range(1, EXECUCOES_POR_ENDPOINT + 1):
            resposta, tempo = chamar(metodo, caminho, **kwargs)
            imprimir(endpoint, execucao, resposta, tempo)
            resposta.raise_for_status()
            tempos[endpoint].append(tempo)

    print("\nResumo de medias")
    for endpoint, valores in tempos.items():
        print(f"{endpoint}: {statistics.mean(valores):.3f} ms")

    if not PASTA_METRICAS.exists():
        raise FileNotFoundError(f"ERRO: pasta de metricas nao foi criada: {PASTA_METRICAS}")

    arquivos_csv = sorted(PASTA_METRICAS.glob("*/metricas.csv"))
    if not arquivos_csv:
        raise FileNotFoundError(f"ERRO: nenhum arquivo metricas.csv foi criado em: {PASTA_METRICAS}")

    total_linhas_dados = 0
    print(f"\nPasta de metricas: {PASTA_METRICAS}")
    for arquivo_csv in arquivos_csv:
        with arquivo_csv.open("r", encoding="utf-8-sig") as arquivo:
            linhas = list(arquivo)
        linhas_dados = max(0, len(linhas) - 2)
        total_linhas_dados += linhas_dados
        print(f"{arquivo_csv}: {linhas_dados} linhas de dados")

    print(f"Total de linhas de dados gravadas: {total_linhas_dados}")


if __name__ == "__main__":
    main()
