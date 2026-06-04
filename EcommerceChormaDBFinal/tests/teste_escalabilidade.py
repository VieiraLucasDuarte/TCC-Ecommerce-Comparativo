import csv
import json
import re
import subprocess
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import requests

BASE_URL = "http://127.0.0.1:8000"
CENARIOS = (100, 1000, 10000)
PEDIDOS_NORMAIS = 10
PASTA_METRICAS = Path(__file__).resolve().parents[1] / "metricas"

CSV_COLUMNS = [
    "Tempo de Operação (ms)",
    "CPU Máquina Pico (%)",
    "Memória Processo Pico (MB)",
    "Leitura Disco Processo (MB)",
    "Escrita Disco Processo (MB)",
    "Leitura Disco Máquina (MB)",
    "Escrita Disco Máquina (MB)",
    "CPU Docker (%)",
    "RAM Docker (MB)",
    "I/O Docker (MB)",
    "DataHora",
]
NUMERIC_COLUMNS = CSV_COLUMNS[:-1]

METRIC_MAP = {
    "Tempo de Operação (ms)": ("tempo_ms", "Tempo de Operação (ms)", "Tempo de OperaÃ§Ã£o (ms)"),
    "CPU Máquina Pico (%)": ("cpu_maquina_pico", "CPU Máquina Pico (%)", "CPU MÃ¡quina Pico (%)"),
    "Memória Processo Pico (MB)": (
        "memoria_processo_pico_mb",
        "Memória Processo Pico (MB)",
        "MemÃ³ria Processo Pico (MB)",
    ),
    "Leitura Disco Processo (MB)": (
        "leitura_disco_processo_mb",
        "Leitura Disco Processo (MB)",
        "Leitura Disco Processo (MB)",
    ),
    "Escrita Disco Processo (MB)": (
        "escrita_disco_processo_mb",
        "Escrita Disco Processo (MB)",
        "Escrita Disco Processo (MB)",
    ),
    "Leitura Disco Máquina (MB)": (
        "leitura_disco_maquina_mb",
        "Leitura Disco Máquina (MB)",
        "Leitura Disco MÃ¡quina (MB)",
    ),
    "Escrita Disco Máquina (MB)": (
        "escrita_disco_maquina_mb",
        "Escrita Disco Máquina (MB)",
        "Escrita Disco MÃ¡quina (MB)",
    ),
}


def numero(valor: Any) -> float:
    if valor in (None, ""):
        return 0.0
    if isinstance(valor, (int, float)):
        return max(0.0, float(valor))
    texto = str(valor).strip().replace(",", ".")
    match = re.search(r"-?\d+(?:\.\d+)?", texto)
    if not match:
        return 0.0
    return max(0.0, float(match.group(0)))


def formatar_numero(valor: Any) -> str:
    return f"{numero(valor):.6f}".rstrip("0").rstrip(".") or "0"


def request_api(metodo: str, caminho: str, timeout: int = 120, **kwargs):
    resposta = requests.request(metodo, f"{BASE_URL}{caminho}", timeout=timeout, **kwargs)
    resposta.raise_for_status()
    return resposta


def verificar_api_online() -> None:
    request_api("GET", "/openapi.json", timeout=10)
    print("API online: GET /openapi.json")


def parse_memoria_mb(valor: str) -> float:
    texto = valor.strip()
    match = re.search(r"([\d.,]+)\s*([KMGT]?i?B)", texto, re.IGNORECASE)
    if not match:
        return 0.0
    quantidade = float(match.group(1).replace(",", "."))
    unidade = match.group(2).lower()
    fatores = {
        "b": 1 / 1024 / 1024,
        "kb": 1 / 1024,
        "kib": 1 / 1024,
        "mb": 1,
        "mib": 1,
        "gb": 1024,
        "gib": 1024,
        "tb": 1024 * 1024,
        "tib": 1024 * 1024,
    }
    return quantidade * fatores.get(unidade, 0.0)


def docker_stats() -> dict[str, float]:
    try:
        comando = ["docker", "stats", "--no-stream", "--format", "{{json .}}"]
        resultado = subprocess.run(comando, capture_output=True, text=True, timeout=15, check=False)
    except (FileNotFoundError, subprocess.SubprocessError):
        return {"CPU Docker (%)": 0.0, "RAM Docker (MB)": 0.0, "I/O Docker (MB)": 0.0}

    if resultado.returncode != 0 or not resultado.stdout.strip():
        return {"CPU Docker (%)": 0.0, "RAM Docker (MB)": 0.0, "I/O Docker (MB)": 0.0}

    cpu_pico = 0.0
    ram_pico = 0.0
    io_total = 0.0
    for linha in resultado.stdout.splitlines():
        try:
            item = json.loads(linha)
        except json.JSONDecodeError:
            continue
        cpu_pico = max(cpu_pico, numero(item.get("CPUPerc")))
        ram_pico = max(ram_pico, parse_memoria_mb(str(item.get("MemUsage", "")).split("/")[0]))
        bloco = str(item.get("BlockIO", ""))
        partes = bloco.split("/")
        io_total += sum(parse_memoria_mb(parte) for parte in partes)

    return {"CPU Docker (%)": cpu_pico, "RAM Docker (MB)": ram_pico, "I/O Docker (MB)": io_total}


def extrair_metrica(metricas: dict[str, Any], coluna: str) -> float:
    for chave in METRIC_MAP[coluna]:
        if chave in metricas:
            return numero(metricas[chave])
    return 0.0


def linha_csv(metricas: dict[str, Any], tempo_cliente_ms: float, docker: dict[str, float]) -> dict[str, str]:
    linha = {}
    for coluna in CSV_COLUMNS:
        if coluna == "DataHora":
            linha[coluna] = str(metricas.get("data_hora") or metricas.get("DataHora") or datetime.now().isoformat(timespec="seconds"))
        elif coluna in docker:
            linha[coluna] = formatar_numero(docker[coluna])
        elif coluna == "Tempo de Operação (ms)":
            valor = extrair_metrica(metricas, coluna) or tempo_cliente_ms
            linha[coluna] = formatar_numero(valor)
        else:
            linha[coluna] = formatar_numero(extrair_metrica(metricas, coluna))
    return linha


def adicionar_media(linhas: list[dict[str, str]]) -> list[dict[str, str]]:
    if not linhas:
        return linhas
    media = {"DataHora": "MEDIA"}
    for coluna in NUMERIC_COLUMNS:
        valores = [float(linha[coluna]) for linha in linhas]
        media[coluna] = formatar_numero(sum(valores) / len(valores))
    return [*linhas, media]


def salvar_csv(caminho: Path, linhas: list[dict[str, str]]) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with caminho.open("w", newline="", encoding="utf-8-sig") as arquivo:
        writer = csv.DictWriter(arquivo, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        writer.writerows(adicionar_media(linhas))
    print(f"CSV gerado: {caminho}")


def criar_pedidos_normais(produto_ids: list[str], pessoa_ids: list[str]) -> list[dict[str, str]]:
    if not produto_ids:
        raise RuntimeError("Lote de produtos nao retornou IDs")
    if not pessoa_ids:
        raise RuntimeError("Lote de pedidos nao retornou IDs de pessoas")

    linhas = []
    for indice in range(PEDIDOS_NORMAIS):
        payload = {
            "pessoa_id": pessoa_ids[indice % len(pessoa_ids)],
            "itens": [{"produto_id": produto_ids[indice % len(produto_ids)], "quantidade": 1 + (indice % 5)}],
        }
        inicio = time.perf_counter()
        resposta = request_api("POST", "/pedidos", json=payload, timeout=300)
        tempo_cliente_ms = (time.perf_counter() - inicio) * 1000
        dados = resposta.json()
        metricas = dados.get("metricas") or {}
        linhas.append(linha_csv(metricas, tempo_cliente_ms, docker_stats()))
        print(f"Pedido normal {indice + 1}/10 criado: status {resposta.status_code}")
    print("10 pedidos normais criados")
    return linhas


def executar_cenario(quantidade: int) -> list[dict[str, str]]:
    print(f"\nCenario {quantidade}")

    request_api("POST", "/testes/limpar", timeout=1800)
    print("Base limpa")

    produtos = request_api("POST", f"/testes/produtos/lote?quantidade={quantidade}", timeout=3600).json()
    produto_ids = produtos.get("produto_ids") or []
    print(f"Lote criado: {len(produto_ids)} produtos")

    pedidos = request_api("POST", f"/testes/pedidos/lote?quantidade={quantidade}", timeout=3600).json()
    pessoa_ids = pedidos.get("pessoa_ids") or []
    pedido_ids = pedidos.get("pedido_ids") or []
    print(f"Lote criado: {len(pedido_ids)} pedidos")

    linhas = criar_pedidos_normais(produto_ids, pessoa_ids)
    salvar_csv(PASTA_METRICAS / f"metricas_escalabilidade_{quantidade}.csv", linhas)
    return linhas


def main() -> None:
    verificar_api_online()
    consolidado = []
    for quantidade in CENARIOS:
        consolidado.extend(executar_cenario(quantidade))
    salvar_csv(PASTA_METRICAS / "metricas_escalabilidade_consolidado.csv", consolidado)


if __name__ == "__main__":
    main()
