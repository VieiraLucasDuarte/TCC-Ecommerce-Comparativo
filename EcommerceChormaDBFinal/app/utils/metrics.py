import csv
import os
import re
import time
import traceback
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from threading import Event, Lock, Thread

import psutil

BASE_DIR = Path(__file__).resolve().parents[2]
METRICS_DIR = BASE_DIR / "metricas"
BANCO = "ChromaDB"
SAMPLE_INTERVAL_SECONDS = 0.01

CSV_COLUMNS = [
    "Endpoint",
    "Banco",
    "Tempo de Operação (ms)",
    "CPU Máquina Pico (%)",
    "Memória Processo Pico (MB)",
    "Leitura Disco Processo (MB)",
    "Escrita Disco Processo (MB)",
    "Leitura Disco Máquina (MB)",
    "Escrita Disco Máquina (MB)",
    "DataHora",
]

NUMERIC_COLUMNS = CSV_COLUMNS[2:9]
METRIC_ALIAS_COLUMNS = {
    "tempo_ms": CSV_COLUMNS[2],
    "cpu_maquina_pico": CSV_COLUMNS[3],
    "memoria_processo_pico_mb": CSV_COLUMNS[4],
    "leitura_disco_processo_mb": CSV_COLUMNS[5],
    "escrita_disco_processo_mb": CSV_COLUMNS[6],
    "leitura_disco_maquina_mb": CSV_COLUMNS[7],
    "escrita_disco_maquina_mb": CSV_COLUMNS[8],
}

ENDPOINT_FOLDERS = {
    "POST /produtos": "criar_produto",
    "PUT /produtos/{id}": "atualizar_produto",
    "GET /produtos": "listar_produtos",
    "GET /produtos/busca": "busca_semantica",
    "GET /produtos/{id}": "obter_produto",
    "POST /pessoas": "criar_pessoa",
    "GET /pessoas": "listar_pessoas",
    "GET /pessoas/{id}": "obter_pessoa",
    "POST /pedidos": "criar_pedido",
    "PUT /pedidos/{id}": "atualizar_pedido",
    "GET /pedidos": "listar_pedidos",
    "GET /pedidos/{id}": "obter_pedido",
    "Teste Métricas": "teste_metricas",
}

_csv_lock = Lock()


def _endpoint_folder(endpoint: str) -> str:
    if endpoint in ENDPOINT_FOLDERS:
        return ENDPOINT_FOLDERS[endpoint]
    slug = endpoint.lower().replace("{id}", "id")
    slug = re.sub(r"[^a-z0-9]+", "_", slug).strip("_")
    return slug or "endpoint_desconhecido"


def metrics_path(endpoint: str | None = None) -> Path:
    if endpoint is None:
        return METRICS_DIR
    return METRICS_DIR / _endpoint_folder(endpoint) / "metricas.csv"


def print_metrics_path() -> None:
    print(f"Arquivo de métricas será salvo em: {METRICS_DIR.resolve()}")


def _non_negative(value: float) -> float:
    return max(0.0, float(value))


def _mb(bytes_value: int | float) -> float:
    return float(bytes_value) / 1024 / 1024


def _process_disk_mb(process: psutil.Process) -> tuple[float, float]:
    try:
        counters = process.io_counters()
        return _mb(counters.read_bytes), _mb(counters.write_bytes)
    except (AttributeError, psutil.Error):
        return 0.0, 0.0


def _machine_disk_mb() -> tuple[float, float]:
    counters = psutil.disk_io_counters()
    if counters is None:
        return 0.0, 0.0
    return _mb(counters.read_bytes), _mb(counters.write_bytes)


def ensure_metrics_file(endpoint: str | None = None) -> None:
    METRICS_DIR.mkdir(parents=True, exist_ok=True)
    if endpoint is None:
        return

    csv_path = metrics_path(endpoint)
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    if not csv_path.exists() or csv_path.stat().st_size == 0:
        with csv_path.open("a", newline="", encoding="utf-8-sig") as file:
            writer = csv.writer(file)
            writer.writerow(CSV_COLUMNS)


def _read_data_rows(csv_path: Path) -> list[dict[str, str]]:
    if not csv_path.exists() or csv_path.stat().st_size == 0:
        return []

    with csv_path.open("r", newline="", encoding="utf-8-sig") as file:
        reader = csv.DictReader(file)
        return [row for row in reader if (row.get("Endpoint") or "").strip().upper() != "MÉDIA"]


def _rewrite_with_average(csv_path: Path, rows: list[dict[str, str]]) -> None:
    with csv_path.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)

        if not rows:
            return

        media = {
            "Endpoint": "MÉDIA",
            "Banco": BANCO,
            "DataHora": datetime.now().isoformat(timespec="seconds"),
        }
        for column in NUMERIC_COLUMNS:
            values = [float(row[column]) for row in rows if row.get(column) not in (None, "")]
            media[column] = round(sum(values) / len(values), 6) if values else 0
        writer.writerow(media)


def build_metric_row(
    endpoint,
    banco,
    tempo_ms,
    cpu_pico,
    memoria_pico,
    leitura_proc,
    escrita_proc,
    leitura_maquina,
    escrita_maquina,
) -> dict[str, str]:
    return {
        "Endpoint": endpoint,
        "Banco": banco,
        CSV_COLUMNS[2]: str(round(_non_negative(tempo_ms), 3)),
        CSV_COLUMNS[3]: str(round(_non_negative(cpu_pico), 3)),
        CSV_COLUMNS[4]: str(round(_non_negative(memoria_pico), 3)),
        CSV_COLUMNS[5]: str(round(_non_negative(leitura_proc), 6)),
        CSV_COLUMNS[6]: str(round(_non_negative(escrita_proc), 6)),
        CSV_COLUMNS[7]: str(round(_non_negative(leitura_maquina), 6)),
        CSV_COLUMNS[8]: str(round(_non_negative(escrita_maquina), 6)),
        "DataHora": datetime.now().isoformat(timespec="seconds"),
    }


def metric_aliases(metric: dict[str, str]) -> dict[str, float | str]:
    aliases: dict[str, float | str] = {}
    for alias, column in METRIC_ALIAS_COLUMNS.items():
        aliases[alias] = float(metric.get(column) or 0)
    aliases["data_hora"] = metric.get("DataHora") or datetime.now().isoformat(timespec="seconds")
    return aliases


def save_metric(
    endpoint,
    banco,
    tempo_ms,
    cpu_pico,
    memoria_pico,
    leitura_proc,
    escrita_proc,
    leitura_maquina,
    escrita_maquina,
) -> dict[str, str]:
    metric = build_metric_row(
        endpoint,
        banco,
        tempo_ms,
        cpu_pico,
        memoria_pico,
        leitura_proc,
        escrita_proc,
        leitura_maquina,
        escrita_maquina,
    )
    try:
        with _csv_lock:
            csv_path = metrics_path(endpoint)
            csv_path.parent.mkdir(parents=True, exist_ok=True)

            rows = _read_data_rows(csv_path)
            rows.append(metric)
            _rewrite_with_average(csv_path, rows)

        print(f"Métrica salva no CSV: {endpoint} -> {csv_path.resolve()}")
    except Exception:
        print("Erro ao salvar métrica no CSV:")
        traceback.print_exc()
    return metric


@contextmanager
def monitor_metric(endpoint: str):
    process = psutil.Process(os.getpid())
    stop_event = Event()
    peak = {
        "cpu_machine": 0.0,
        "memory_process_mb": 0.0,
    }
    metric_result: dict[str, str] = {}

    process_read_start, process_write_start = _process_disk_mb(process)
    machine_read_start, machine_write_start = _machine_disk_mb()
    start = time.perf_counter()

    try:
        peak["memory_process_mb"] = _mb(process.memory_info().rss)
    except psutil.Error:
        peak["memory_process_mb"] = 0.0

    psutil.cpu_percent(interval=None)

    def monitor() -> None:
        while not stop_event.is_set():
            try:
                cpu = psutil.cpu_percent(interval=SAMPLE_INTERVAL_SECONDS)
                memory = _mb(process.memory_info().rss)
                peak["cpu_machine"] = max(peak["cpu_machine"], cpu)
                peak["memory_process_mb"] = max(peak["memory_process_mb"], memory)
            except psutil.Error:
                time.sleep(SAMPLE_INTERVAL_SECONDS)

    thread = Thread(target=monitor, daemon=True)
    thread.start()

    try:
        yield metric_result
    finally:
        tempo_ms = (time.perf_counter() - start) * 1000
        stop_event.set()
        thread.join(timeout=1)

        process_read_end, process_write_end = _process_disk_mb(process)
        machine_read_end, machine_write_end = _machine_disk_mb()

        metric_result.update(save_metric(
            endpoint=endpoint,
            banco=BANCO,
            tempo_ms=tempo_ms,
            cpu_pico=peak["cpu_machine"],
            memoria_pico=peak["memory_process_mb"],
            leitura_proc=process_read_end - process_read_start,
            escrita_proc=process_write_end - process_write_start,
            leitura_maquina=machine_read_end - machine_read_start,
            escrita_maquina=machine_write_end - machine_write_start,
        ))
