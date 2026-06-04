"""
Teste de escalabilidade para medir somente POST /pedidos normal.

Fluxo por cenario:
1. Verifica API em GET /openapi.json.
2. Limpa a base.
3. Carrega produtos e pedidos em lote.
4. Executa 10 POST /pedidos normais.
5. Grava CSVs contendo apenas essas 10 chamadas normais.

Uso:
    python tests/teste_escalabilidade.py

Variaveis opcionais:
    BASE_URL=http://localhost:8000
"""

from __future__ import annotations

import csv
import os
import re
import statistics
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import requests

try:
    import openpyxl
except ImportError:
    openpyxl = None


BASE_URL = os.getenv("BASE_URL", "http://localhost:8000").rstrip("/")
REQUEST_TIMEOUT = 60
BATCH_TIMEOUT = 3600
NORMAL_PEDIDOS_POR_CENARIO = 10
CENARIOS = (100, 1000, 10000)
METRICAS_DIR = Path("metricas")

COLUNAS_CSV = [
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

COLUNAS_NUMERICAS = [coluna for coluna in COLUNAS_CSV if coluna != "DataHora"]

MAPA_METRICAS = {
    "Tempo de Operação (ms)": (
        "Tempo de Operação (ms)",
        "Tempo de Operacao (ms)",
        "tempo_operacao_ms",
        "operation_time_ms",
    ),
    "CPU Máquina Pico (%)": (
        "CPU Máquina Pico (%)",
        "CPU Maquina Pico (%)",
        "CPU Máquina (%)",
        "CPU Maquina (%)",
        "cpu_maquina_pico_percentual",
        "cpu_maquina_pico_percent",
        "machine_cpu_peak_percent",
        "cpu_maquina_percent",
        "cpu_percent",
        "machine_cpu_percent",
    ),
    "Memória Processo Pico (MB)": (
        "Memória Processo Pico (MB)",
        "Memoria Processo Pico (MB)",
        "Memoria Processo (MB)",
        "Memória Processo (MB)",
        "memoria_processo_pico_mb",
        "process_memory_peak_mb",
        "memoria_processo_mb",
        "memoria_processo",
        "memoria_mb",
        "process_memory_mb",
    ),
    "Leitura Disco Processo (MB)": (
        "Leitura Disco Processo (MB)",
        "leitura_disco_processo_mb",
        "process_disk_read_mb",
    ),
    "Escrita Disco Processo (MB)": (
        "Escrita Disco Processo (MB)",
        "escrita_disco_processo_mb",
        "process_disk_write_mb",
    ),
    "Leitura Disco Máquina (MB)": (
        "Leitura Disco Maquina (MB)",
        "Leitura Disco Máquina (MB)",
        "leitura_disco_maquina_mb",
        "machine_disk_read_mb",
    ),
    "Escrita Disco Máquina (MB)": (
        "Escrita Disco Maquina (MB)",
        "Escrita Disco Máquina (MB)",
        "escrita_disco_maquina_mb",
        "machine_disk_write_mb",
    ),
    "CPU Docker (%)": (
        "CPU Docker (%)",
        "cpu_docker_percentual",
        "cpu_docker_percent",
        "cpu_docker",
        "docker_cpu_percent",
    ),
    "RAM Docker (MB)": (
        "RAM Docker (MB)",
        "ram_docker_mb",
        "memoria_docker_mb",
        "docker_ram_mb",
        "docker_memory_mb",
    ),
    "I/O Docker (MB)": (
        "I/O Docker (MB)",
        "IO Docker (MB)",
        "io_docker_mb",
        "docker_io_mb",
    ),
}


@dataclass(frozen=True)
class CargaContexto:
    produto_ids: list[str]
    pessoa_ids: list[str]


class TesteEscalabilidade:
    def __init__(self) -> None:
        self.session = requests.Session()
        self.openapi_paths: dict[str, Any] = {}
        self.linhas_consolidado: list[dict[str, Any]] = []

    def executar(self) -> None:
        METRICAS_DIR.mkdir(exist_ok=True)
        self.verificar_api_online()

        for quantidade in CENARIOS:
            linhas = self.executar_cenario(quantidade)
            caminho_csv = METRICAS_DIR / f"metricas_escalabilidade_{quantidade}.csv"
            self.gravar_csv(caminho_csv, linhas)
            self.linhas_consolidado.extend(linhas)
            print(f"CSV criado: {caminho_csv}")

        caminho_consolidado = METRICAS_DIR / "metricas_escalabilidade_consolidado.csv"
        self.gravar_csv(caminho_consolidado, self.linhas_consolidado)
        print(f"CSV criado: {caminho_consolidado}")

    def verificar_api_online(self) -> None:
        response = self.session.get(f"{BASE_URL}/openapi.json", timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        openapi = response.json()
        self.openapi_paths = openapi.get("paths", {}) if isinstance(openapi, dict) else {}
        print("API online: GET /openapi.json")

    def executar_cenario(self, quantidade: int) -> list[dict[str, Any]]:
        print(f"\nCenario {quantidade}: iniciando")
        self.limpar_base()
        contexto = self.preparar_base_em_lote(quantidade)
        print("inicio dos 10 pedidos normais")

        linhas: list[dict[str, Any]] = []
        for numero in range(1, NORMAL_PEDIDOS_POR_CENARIO + 1):
            payload = self.montar_payload_pedido_normal(contexto, numero)
            inicio = time.perf_counter()
            response = self.session.post(
                f"{BASE_URL}/pedidos",
                json=payload,
                timeout=REQUEST_TIMEOUT,
            )
            tempo_ms = round((time.perf_counter() - inicio) * 1000, 2)
            data_hora = datetime.now().isoformat(timespec="seconds")
            body = self.json_ou_vazio(response)

            print(f"POST /pedidos normal {numero}: {tempo_ms} ms status {response.status_code}")
            response.raise_for_status()

            metricas = self.extrair_metricas_internas(body)
            if self.metricas_faltantes(metricas):
                metricas_xlsx = self.ler_metricas_api_xlsx()
                for chave, valor in metricas_xlsx.items():
                    metricas.setdefault(chave, valor)

            faltantes = self.metricas_faltantes(metricas)
            for campo in faltantes:
                print(f"metrica nao encontrada para POST /pedidos: {campo}")

            linha = self.normalizar_linha_csv({
                "Tempo de Operação (ms)": tempo_ms,
                "DataHora": data_hora,
                **metricas,
            })
            linhas.append(linha)

        return linhas

    def limpar_base(self) -> None:
        tentativas = [
            ("POST", "/testes/limpar", None),
            ("POST", "/testes/limpar", {}),
            ("POST", "/testes/limpar", {"confirmar": True}),
        ]

        if self.endpoint_existe("DELETE", "/testes/limpar"):
            tentativas.append(("DELETE", "/testes/limpar", None))

        if self.endpoint_existe("POST", "/testes/limpar/forcado"):
            tentativas.extend([
                ("POST", "/testes/limpar/forcado", None),
                ("POST", "/testes/limpar/forcado", {"confirmar": True}),
            ])

        respostas_com_erro: list[requests.Response] = []

        for metodo, endpoint, payload in tentativas:
            url = f"{BASE_URL}{endpoint}"
            try:
                if metodo == "POST":
                    if payload is None:
                        response = self.session.post(url, timeout=REQUEST_TIMEOUT)
                    else:
                        response = self.session.post(url, json=payload, timeout=REQUEST_TIMEOUT)
                elif metodo == "DELETE":
                    response = self.session.delete(url, timeout=REQUEST_TIMEOUT)
                else:
                    raise ValueError(f"Metodo HTTP nao suportado: {metodo}")
            except requests.RequestException as exc:
                print(f"Erro ao chamar limpeza: URL={url} metodo={metodo} erro={exc}")
                continue

            if response.status_code < 400:
                print("base limpa")
                return

            self.imprimir_resposta_erro_limpeza(url, response)
            respostas_com_erro.append(response)

        if respostas_com_erro:
            ultima = respostas_com_erro[-1]
            raise RuntimeError(
                "Falha ao limpar a base antes do cenario. "
                f"Ultimo status={ultima.status_code}; body={ultima.text}"
            )

        raise RuntimeError("Falha ao limpar a base antes do cenario: nenhuma tentativa recebeu resposta HTTP.")

    def imprimir_resposta_erro_limpeza(self, url: str, response: requests.Response) -> None:
        print("Erro ao limpar base:")
        print(f"URL chamada: {url}")
        print(f"status code: {response.status_code}")
        print(f"body completo da resposta: {response.text}")

    def preparar_base_em_lote(self, quantidade: int) -> CargaContexto:
        print(f"carga em lote iniciada: {quantidade} produtos e {quantidade} pedidos")

        produtos_body = self.executar_lote("/testes/produtos/lote", quantidade)
        produto_ids = self.extrair_ids(produtos_body, prefixes=("prod", "produto"))
        if not produto_ids:
            produto_ids = self.buscar_ids_por_get("/produtos", prefixes=("prod", "produto"))
        if not produto_ids:
            produto_ids = [f"prod_teste_{i}" for i in range(1, NORMAL_PEDIDOS_POR_CENARIO + 1)]
        print(f"produtos criados em lote: {self.quantidade_criada(produtos_body, quantidade)}")

        pedidos_body = self.executar_lote("/testes/pedidos/lote", quantidade)
        pessoa_ids = self.extrair_ids(pedidos_body, prefixes=("pes", "pessoa", "cliente"))
        if not pessoa_ids:
            pessoa_ids = self.buscar_ids_por_get("/pessoas", prefixes=("pes", "pessoa", "cliente"))
        if not pessoa_ids:
            pessoa_ids = [f"pes_teste_{i}" for i in range(1, NORMAL_PEDIDOS_POR_CENARIO + 1)]
        print(f"pedidos criados em lote: {self.quantidade_criada(pedidos_body, quantidade)}")

        return CargaContexto(produto_ids=produto_ids, pessoa_ids=pessoa_ids)

    def buscar_ids_por_get(self, endpoint: str, *, prefixes: tuple[str, ...]) -> list[str]:
        if not self.endpoint_existe("GET", endpoint):
            return []

        try:
            response = self.session.get(f"{BASE_URL}{endpoint}", timeout=REQUEST_TIMEOUT)
            if response.status_code >= 400:
                return []
            return self.extrair_ids(self.json_ou_vazio(response), prefixes=prefixes)
        except requests.RequestException:
            return []

    def executar_lote(self, endpoint: str, quantidade: int) -> dict[str, Any]:
        url = f"{BASE_URL}{endpoint}"
        tentativas = (
            {"params": {"quantidade": quantidade}},
            {"json": {"quantidade": quantidade}},
            {"json": {"quantidade_produtos": quantidade, "quantidade_pedidos": quantidade}},
        )

        ultima_response: requests.Response | None = None
        for kwargs in tentativas:
            response = self.session.post(url, timeout=BATCH_TIMEOUT, **kwargs)
            ultima_response = response
            if response.status_code < 400:
                return self.json_ou_vazio(response)
            if response.status_code not in {400, 422}:
                break

        assert ultima_response is not None
        ultima_response.raise_for_status()
        return self.json_ou_vazio(ultima_response)

    def montar_payload_pedido_normal(self, contexto: CargaContexto, numero: int) -> dict[str, Any]:
        produto_id = contexto.produto_ids[(numero - 1) % len(contexto.produto_ids)]
        pessoa_id = contexto.pessoa_ids[(numero - 1) % len(contexto.pessoa_ids)]
        return {
            "id_pessoa": pessoa_id,
            "itens": [
                {
                    "id_produto": produto_id,
                    "quantidade": 1,
                }
            ],
        }

    def extrair_metricas_internas(self, body: Any) -> dict[str, Any]:
        if not isinstance(body, dict):
            return {}

        candidatos = [body]
        for chave in ("metricas", "metrics", "performance", "recursos"):
            valor = body.get(chave)
            if isinstance(valor, dict):
                candidatos.append(valor)

        metricas: dict[str, Any] = {}
        for coluna, aliases in MAPA_METRICAS.items():
            for candidato in candidatos:
                valor = self.buscar_alias(candidato, aliases)
                if valor is not None:
                    metricas[coluna] = valor
                    break

        return metricas

    def metricas_faltantes(self, metricas: dict[str, Any]) -> list[str]:
        return [
            coluna
            for coluna in COLUNAS_NUMERICAS
            if coluna != "Tempo de Operação (ms)" and self.converter_numero(metricas.get(coluna)) is None
        ]

    def ler_metricas_api_xlsx(self) -> dict[str, Any]:
        if openpyxl is None:
            print("metrica nao encontrada: openpyxl indisponivel para ler metricas.xlsx")
            return {}

        caminho = METRICAS_DIR / "POST_pedidos" / "metricas.xlsx"
        if not caminho.exists():
            print(f"metrica nao encontrada: arquivo da API ausente em {caminho}")
            return {}

        try:
            workbook = openpyxl.load_workbook(caminho, data_only=True, read_only=True)
            worksheet = workbook.active
            linhas = list(worksheet.iter_rows(values_only=True))
        except Exception as exc:
            print(f"metrica nao encontrada: falha ao ler {caminho}: {exc}")
            return {}

        for row in reversed(linhas[1:]):
            if not row:
                continue
            primeira_coluna = str(row[0] or "").upper()
            if primeira_coluna in {"MEDIA", "MÉDIA", "MÃ‰DIA"}:
                continue
            if primeira_coluna and primeira_coluna != "POST /PEDIDOS":
                continue

            valores = {
                "Tempo de Operação (ms)": self.valor_row(row, 2),
                "CPU Máquina Pico (%)": self.valor_row(row, 3),
                "Memória Processo Pico (MB)": self.valor_row(row, 4),
                "Leitura Disco Processo (MB)": self.valor_row(row, 5),
                "Escrita Disco Processo (MB)": self.valor_row(row, 6),
                "Leitura Disco Máquina (MB)": self.valor_row(row, 7),
                "Escrita Disco Máquina (MB)": self.valor_row(row, 8),
                "CPU Docker (%)": self.valor_row(row, 9),
                "RAM Docker (MB)": self.valor_row(row, 10),
                "I/O Docker (MB)": self.valor_row(row, 11),
            }
            return {
                coluna: valor
                for coluna, valor in valores.items()
                if self.converter_numero(valor) is not None
            }

        print(f"metrica nao encontrada: nenhuma linha POST /pedidos encontrada em {caminho}")
        return {}

    def valor_row(self, row: tuple[Any, ...], index: int) -> Any:
        return row[index] if len(row) > index else None

    def normalizar_linha_csv(self, linha: dict[str, Any]) -> dict[str, Any]:
        linha_normalizada: dict[str, Any] = {}

        for coluna in COLUNAS_NUMERICAS:
            valor = self.converter_numero(linha.get(coluna))
            linha_normalizada[coluna] = round(valor, 2) if valor is not None else ""

        linha_normalizada["DataHora"] = str(linha.get("DataHora") or "")
        return linha_normalizada

    def extrair_ids(self, body: Any, *, prefixes: tuple[str, ...]) -> list[str]:
        ids: list[str] = []

        def visitar(valor: Any, chave: str = "") -> None:
            if isinstance(valor, dict):
                for k, v in valor.items():
                    visitar(v, k)
                return
            if isinstance(valor, list):
                for item in valor:
                    visitar(item, chave)
                return
            if not isinstance(valor, str):
                return

            chave_normalizada = chave.lower()
            valor_normalizado = valor.lower()
            if "id" in chave_normalizada or any(valor_normalizado.startswith(prefix) for prefix in prefixes):
                if any(prefix in valor_normalizado for prefix in prefixes):
                    ids.append(valor)

        visitar(body)
        return list(dict.fromkeys(ids))

    def quantidade_criada(self, body: Any, padrao: int) -> Any:
        if isinstance(body, dict):
            for chave in ("quantidade_criada", "quantidade", "criados", "total", "pedidos_criados", "produtos_criados"):
                if chave in body:
                    return body[chave]
        return padrao

    def endpoint_existe(self, method: str, path: str) -> bool:
        operacoes = self.openapi_paths.get(path, {})
        return isinstance(operacoes, dict) and method.lower() in operacoes

    def json_ou_vazio(self, response: requests.Response) -> Any:
        try:
            return response.json()
        except ValueError:
            return {}

    def buscar_alias(self, dados: dict[str, Any], aliases: tuple[str, ...]) -> Any:
        for alias in aliases:
            if alias in dados:
                return dados[alias]

        dados_normalizados = {self.normalizar_chave(k): v for k, v in dados.items()}
        for alias in aliases:
            valor = dados_normalizados.get(self.normalizar_chave(alias))
            if valor is not None:
                return valor

        return None

    def normalizar_chave(self, chave: str) -> str:
        return (
            chave.lower()
            .replace("ã", "a")
            .replace("á", "a")
            .replace("â", "a")
            .replace("é", "e")
            .replace("í", "i")
            .replace("ó", "o")
            .replace("õ", "o")
            .replace("ú", "u")
            .replace("ç", "c")
            .replace(" ", "_")
            .replace("%", "percent")
        )

    def gravar_csv(self, caminho: Path, linhas: list[dict[str, Any]]) -> None:
        linhas_com_media = list(linhas)
        if linhas:
            linhas_com_media.append(self.linha_media(linhas))

        with caminho.open("w", newline="", encoding="utf-8-sig") as arquivo:
            writer = csv.DictWriter(arquivo, fieldnames=COLUNAS_CSV, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(linhas_com_media)

    def linha_media(self, linhas: list[dict[str, Any]]) -> dict[str, Any]:
        media = {coluna: "" for coluna in COLUNAS_CSV}
        media["DataHora"] = "MEDIA"

        for coluna in COLUNAS_NUMERICAS:
            valores = [self.converter_numero(linha.get(coluna)) for linha in linhas]
            valores_numericos = [valor for valor in valores if valor is not None]
            if valores_numericos:
                media[coluna] = round(statistics.fmean(valores_numericos), 2)

        return media

    def converter_numero(self, valor: Any) -> float | None:
        if isinstance(valor, bool):
            return None
        if isinstance(valor, (int, float)):
            return float(valor)
        if isinstance(valor, str):
            texto = valor.strip().replace(",", ".")
            if not texto or texto.upper() in {"N/A", "NONE", "NULL"}:
                return None
            match = re.search(r"-?\d+(?:\.\d+)?", texto)
            if not match:
                return None
            try:
                return float(match.group(0))
            except ValueError:
                return None
        return None


if __name__ == "__main__":
    TesteEscalabilidade().executar()
