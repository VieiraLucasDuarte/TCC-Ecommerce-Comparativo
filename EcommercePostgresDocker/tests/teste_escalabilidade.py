import csv
import math
import os
import random
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import requests
from sqlalchemy import text


ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.database import SessionLocal  # noqa: E402
from app.utils.metrics import (  # noqa: E402
    CSV_COLUMNS,
    METRICS_DIR as API_METRICS_DIR,
    NUMERIC_COLUMNS,
    sanitize_endpoint_name,
)


BASE_URL = os.getenv("BASE_URL", "http://localhost:8000").rstrip("/")
REQUEST_TIMEOUT = int(os.getenv("REQUEST_TIMEOUT", "120"))
POPULAR_TIMEOUT = int(os.getenv("POPULAR_TIMEOUT", "1800"))
PEDIDOS_POR_CENARIO = int(os.getenv("PEDIDOS_POR_CENARIO", "10"))
PESSOA_PADRAO_NOME = os.getenv("PESSOA_PADRAO_NOME", "Pessoa Escalabilidade")
VOLUMES = tuple(
    int(volume.strip())
    for volume in os.getenv("ESCALABILIDADE_VOLUMES", "100,1000,10000").split(",")
    if volume.strip()
)

ENDPOINT_OPERACAO = {
    "POST /testes/produtos/lote": "Popular produtos",
    "POST /pessoas": "Criar pessoa padrao",
    "POST /pedidos": "Criar pedido",
}

EXTRA_COLUMNS = ["Operacao", "Quantidade de Produtos na Base"]
OUTPUT_COLUMNS = ["Endpoint", *EXTRA_COLUMNS, *[c for c in CSV_COLUMNS if c != "Endpoint"]]
OUTPUT_NUMERIC_COLUMNS = ["Quantidade de Produtos na Base", *NUMERIC_COLUMNS]
DATE_COLUMN_CANDIDATES = ("DataHora", "Data/Hora", "Data Hora", "Data")


class EscalabilidadeError(RuntimeError):
    pass


def resolve_project_path(path_value: str | Path) -> Path:
    path_text = str(path_value).strip()
    if path_text.replace("\\", "/") == "/app/metricas":
        return ROOT_DIR / "metricas"

    path = Path(path_text)
    if path.is_absolute():
        return path
    return ROOT_DIR / path


def resolve_metrics_dir() -> Path:
    candidates = [
        os.getenv("METRICS_DIR"),
        API_METRICS_DIR,
        ROOT_DIR / "metricas",
        Path.cwd() / "metricas",
    ]

    resolved_candidates = []
    for candidate in candidates:
        if not candidate:
            continue
        resolved = resolve_project_path(candidate).resolve()
        if resolved not in resolved_candidates:
            resolved_candidates.append(resolved)

    for candidate in resolved_candidates:
        if candidate.exists():
            candidate.mkdir(parents=True, exist_ok=True)
            return candidate

    metrics_dir = (ROOT_DIR / "metricas").resolve()
    metrics_dir.mkdir(parents=True, exist_ok=True)
    return metrics_dir


METRICS_DIR = resolve_metrics_dir()
OUTPUT_DIR = resolve_project_path(
    os.getenv("ESCALABILIDADE_OUTPUT_DIR", METRICS_DIR)
).resolve()


def request_api(method: str, path: str, **kwargs: Any) -> requests.Response:
    url = f"{BASE_URL}{path}"
    timeout = kwargs.pop("timeout", REQUEST_TIMEOUT)
    try:
        response = requests.request(method, url, timeout=timeout, **kwargs)
        response.raise_for_status()
        return response
    except requests.RequestException as exc:
        body = getattr(exc.response, "text", "") if getattr(exc, "response", None) else ""
        detail = f"{method} {path} falhou: {exc}"
        if body:
            detail = f"{detail}\nResposta: {body[:1000]}"
        raise EscalabilidadeError(detail) from exc


def response_data(response: requests.Response) -> Any:
    payload = response.json()
    if isinstance(payload, dict) and "dados" in payload:
        return payload["dados"]
    return payload


def verificar_api_online() -> None:
    request_api("GET", "/openapi.json", timeout=30)


def limpar_base() -> None:
    db = SessionLocal()
    try:
        db.execute(
            text(
                "TRUNCATE TABLE pedido_itens, pedidos, produtos, pessoas "
                "RESTART IDENTITY CASCADE"
            )
        )
        db.commit()
    except Exception as exc:
        db.rollback()
        raise EscalabilidadeError(f"Falha ao limpar a base com TRUNCATE: {exc}") from exc
    finally:
        db.close()


def criar_pessoa_padrao() -> dict:
    response = request_api("POST", "/pessoas", json={"nome": PESSOA_PADRAO_NOME})
    pessoa = response_data(response)
    if not isinstance(pessoa, dict) or not pessoa.get("id"):
        raise EscalabilidadeError(f"Resposta invalida ao criar pessoa padrao: {pessoa}")
    return pessoa


def popular_produtos(quantidade: int) -> dict:
    response = request_api(
        "POST",
        "/testes/produtos/lote",
        params={"quantidade": quantidade},
        timeout=POPULAR_TIMEOUT,
    )
    dados = response_data(response)
    criados = int(dados.get("quantidade_criada", 0)) if isinstance(dados, dict) else 0
    if criados != quantidade:
        raise EscalabilidadeError(
            f"Quantidade de produtos criada inesperada: esperado={quantidade}, criado={criados}"
        )
    return dados


def montar_pedido(id_pessoa: int, total_produtos: int) -> dict:
    quantidade_itens = random.randint(1, min(4, total_produtos))
    produtos = random.sample(range(1, total_produtos + 1), quantidade_itens)
    return {
        "id_pessoa": id_pessoa,
        "itens": [
            {
                "id_produto": produto_id,
                "quantidade": random.randint(1, 3),
            }
            for produto_id in produtos
        ],
    }


def criar_pedidos(id_pessoa: int, total_produtos: int, quantidade: int) -> int:
    criados = 0
    for indice in range(1, quantidade + 1):
        payload = montar_pedido(id_pessoa, total_produtos)
        response = request_api("POST", "/pedidos", json=payload)
        pedido = response_data(response)
        if not isinstance(pedido, dict) or not pedido.get("id"):
            raise EscalabilidadeError(f"Pedido {indice} retornou resposta invalida: {pedido}")
        criados += 1
        print(f"Pedido criado: {criados}/{quantidade}")
    return criados


def metric_file(endpoint: str) -> Path:
    return METRICS_DIR / sanitize_endpoint_name(endpoint) / "metricas_postgresql.csv"


def metric_files_for_endpoint(endpoint: str) -> list[Path]:
    expected = metric_file(endpoint)
    files = []
    if expected.exists():
        files.append(expected)

    if METRICS_DIR.exists():
        for path in METRICS_DIR.rglob("metricas_postgresql.csv"):
            if path not in files:
                files.append(path)

    return files


def parse_datetime(value: str) -> datetime | None:
    if not value:
        return None
    value = value.strip()
    for fmt in ("%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).replace(tzinfo=None)
    except ValueError:
        return None
    return None


def date_column_name(headers: list[str] | None) -> str | None:
    if not headers:
        return None
    for candidate in DATE_COLUMN_CANDIDATES:
        if candidate in headers:
            return candidate
    return None


def read_metric_rows(endpoint: str) -> list[dict]:
    rows = []
    for path in metric_files_for_endpoint(endpoint):
        with path.open(mode="r", newline="", encoding="utf-8-sig") as csv_file:
            reader = csv.DictReader(csv_file)
            for row in reader:
                if row.get("Endpoint") != endpoint:
                    continue

                rows.append(row)
    return rows


def metric_snapshot() -> dict[str, int]:
    snapshot = {}
    for endpoint in ENDPOINT_OPERACAO:
        snapshot[endpoint] = len(read_metric_rows(endpoint))
    return snapshot


def print_metric_counts(title: str, counts: dict[str, int]) -> None:
    print(title)
    for endpoint in ENDPOINT_OPERACAO:
        print(f"- {endpoint}: {counts.get(endpoint, 0)} linhas")


def new_rows_from_snapshot(snapshot: dict[str, int]) -> dict[str, list[dict]]:
    rows_by_endpoint = {}
    for endpoint in ENDPOINT_OPERACAO:
        rows = read_metric_rows(endpoint)
        start_index = snapshot.get(endpoint, 0)
        rows_by_endpoint[endpoint] = rows[start_index:]
    return rows_by_endpoint


def wait_for_new_metrics(snapshot: dict[str, int]) -> dict[str, list[dict]]:
    deadline = time.perf_counter() + 5
    rows_by_endpoint = new_rows_from_snapshot(snapshot)
    while time.perf_counter() < deadline:
        if any(rows for rows in rows_by_endpoint.values()):
            return rows_by_endpoint
        time.sleep(0.25)
        rows_by_endpoint = new_rows_from_snapshot(snapshot)
    return rows_by_endpoint


def list_metric_files() -> list[str]:
    if not METRICS_DIR.exists():
        return []

    files = []
    for path in sorted(METRICS_DIR.rglob("*")):
        if path.is_file():
            try:
                display_path = path.resolve().relative_to(ROOT_DIR)
            except ValueError:
                display_path = path.resolve()
            files.append(str(display_path))
    return files


def print_metric_diagnostics(
    volume: int,
    started_at: datetime,
    finished_at: datetime,
    snapshot: dict[str, int],
    counts_after: dict[str, int],
) -> None:
    print("\n=== Diagnostico de metricas nao encontradas ===")
    print(f"Cenario: {volume} produtos")
    print(f"METRICS_DIR usado pelo teste: {METRICS_DIR.resolve()}")
    print(f"METRICS_DIR configurado na API/import: {API_METRICS_DIR}")
    print(f"METRICS_DIR do ambiente atual: {os.getenv('METRICS_DIR', '')}")
    print(f"Horario inicial do cenario: {started_at.isoformat(sep=' ')}")
    print(f"Horario final do cenario: {finished_at.isoformat(sep=' ')}")
    print("Endpoints chamados no cenario:")
    for endpoint in ENDPOINT_OPERACAO:
        print(f"- {endpoint}")
        print(f"  caminho esperado: {metric_file(endpoint).resolve()}")
        print(f"  linhas antes: {snapshot.get(endpoint, 0)}")
        print(f"  linhas depois: {counts_after.get(endpoint, 0)}")

    files = list_metric_files()
    print("Arquivos encontrados na pasta de metricas:")
    if files:
        for file_path in files:
            print(f"- {file_path}")
    else:
        print("- nenhum arquivo encontrado")

    print("Amostras dos CSVs de metricas:")
    for endpoint in ENDPOINT_OPERACAO:
        print(f"- Endpoint: {endpoint}")
        for path in metric_files_for_endpoint(endpoint):
            print(f"  arquivo: {path.resolve()}")
            try:
                with path.open(mode="r", newline="", encoding="utf-8-sig") as csv_file:
                    reader = csv.DictReader(csv_file)
                    headers = reader.fieldnames or []
                    first_row = next(reader, None)
                    date_column = date_column_name(headers)
                    raw_date = first_row.get(date_column, "") if first_row and date_column else ""
                    parsed_date = parse_datetime(raw_date) if raw_date else None
                    print(f"  cabecalhos: {headers}")
                    print(f"  primeira linha: {first_row}")
                    print(f"  coluna data/hora: {date_column}")
                    print(f"  valor bruto data/hora: {raw_date}")
                    print(f"  data/hora convertida: {parsed_date}")
            except Exception as exc:
                print(f"  falha ao ler amostra: {exc}")


def to_float(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        number = float(value)
        return number if math.isfinite(number) else None

    text_value = str(value).strip().replace("%", "").replace("MB", "").replace(",", ".")
    if not text_value or text_value.upper() == "N/A":
        return None

    try:
        number = float(text_value)
    except ValueError:
        return None
    return number if math.isfinite(number) else None


def average_row(rows: list[dict]) -> dict:
    media = {column: "" for column in OUTPUT_COLUMNS}
    media["Endpoint"] = "MEDIA"
    media["Operacao"] = "MEDIA"

    for column in OUTPUT_NUMERIC_COLUMNS:
        values = [number for row in rows if (number := to_float(row.get(column))) is not None]
        media[column] = round(sum(values) / len(values), 2) if values else ""

    return media


def salvar_csv_cenario(
    volume: int,
    started_at: datetime,
    finished_at: datetime,
    snapshot: dict[str, int],
) -> Path:
    rows_by_endpoint = wait_for_new_metrics(snapshot)
    counts_after = metric_snapshot()

    print("Contagem de linhas depois do cenario:")
    for endpoint in ENDPOINT_OPERACAO:
        before = snapshot.get(endpoint, 0)
        after = counts_after.get(endpoint, 0)
        new_count = len(rows_by_endpoint.get(endpoint, []))
        print(f"- {endpoint}: antes={before}, depois={after}, novas={new_count}")

    rows = []
    for endpoint, operacao in ENDPOINT_OPERACAO.items():
        for row in rows_by_endpoint.get(endpoint, []):
            output_row = {column: row.get(column, "") for column in OUTPUT_COLUMNS}
            output_row["Endpoint"] = row.get("Endpoint", endpoint)
            output_row["Operacao"] = operacao
            output_row["Quantidade de Produtos na Base"] = volume
            output_row["Banco"] = output_row.get("Banco") or "PostgreSQL"
            rows.append(output_row)

    if not rows:
        print_metric_diagnostics(volume, started_at, finished_at, snapshot, counts_after)
        raise EscalabilidadeError(
            "Nenhuma linha de metrica foi encontrada para o cenario. "
            "Os arquivos existem, mas nenhuma linha nova foi adicionada aos endpoints esperados."
        )

    endpoints_com_metricas = sorted({row["Endpoint"] for row in rows})
    print("Endpoints que contribuiram com metricas:")
    for endpoint in endpoints_com_metricas:
        print(f"- {endpoint}")

    rows.sort(key=lambda row: row.get("DataHora", ""))
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    csv_path = OUTPUT_DIR / f"metricas_escalabilidade_{volume}.csv"
    with csv_path.open(mode="w", newline="", encoding="utf-8-sig") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=OUTPUT_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
        writer.writerow(average_row(rows))

    return csv_path


def executar_cenario(volume: int) -> dict:
    print(f"\n=== Cenario com {volume} produtos ===")
    inicio = time.perf_counter()
    started_at = datetime.now()
    snapshot = metric_snapshot()
    print_metric_counts("Contagem de linhas antes do cenario:", snapshot)

    print("Limpando base...")
    limpar_base()

    print("Criando pessoa padrao via API...")
    pessoa = criar_pessoa_padrao()

    print(f"Populando {volume} produtos via API...")
    popular_produtos(volume)

    print(f"Criando {PEDIDOS_POR_CENARIO} pedidos via API...")
    pedidos_criados = criar_pedidos(
        id_pessoa=int(pessoa["id"]),
        total_produtos=volume,
        quantidade=PEDIDOS_POR_CENARIO,
    )

    finished_at = datetime.now()
    csv_path = salvar_csv_cenario(volume, started_at, finished_at, snapshot)
    tempo_total = round(time.perf_counter() - inicio, 2)

    return {
        "volume": volume,
        "tempo_total_s": tempo_total,
        "csv_path": csv_path,
        "produtos_criados": volume,
        "pedidos_criados": pedidos_criados,
    }


def main() -> None:
    print(f"API alvo: {BASE_URL}")
    print(f"Diretorio de metricas: {METRICS_DIR}")
    print(f"Diretorio de saida: {OUTPUT_DIR}")
    print(f"Volumes: {', '.join(str(volume) for volume in VOLUMES)}")

    print("Verificando se a API esta online...")
    verificar_api_online()

    resultados = []
    try:
        for volume in VOLUMES:
            resultados.append(executar_cenario(volume))
    except Exception as exc:
        raise EscalabilidadeError(f"Teste interrompido: {exc}") from exc

    print("\n=== Resumo final ===")
    for resultado in resultados:
        print(
            f"{resultado['volume']} produtos | "
            f"tempo_total={resultado['tempo_total_s']}s | "
            f"produtos_criados={resultado['produtos_criados']} | "
            f"pedidos_criados={resultado['pedidos_criados']} | "
            f"csv={resultado['csv_path']}"
        )


if __name__ == "__main__":
    main()
