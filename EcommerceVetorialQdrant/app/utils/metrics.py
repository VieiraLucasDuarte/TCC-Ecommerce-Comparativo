import logging
import os
import re
import subprocess
import threading
import time
from datetime import datetime
from typing import Any

import openpyxl
import psutil
from openpyxl.styles import Font

logger = logging.getLogger(__name__)

DOCKER_CONTAINER_NAME = os.getenv("QDRANT_DOCKER_CONTAINER", "qdrant_ecommerce")
BANCO_PADRAO = "Qdrant Docker"
METRICS_DIR = "metricas"
WORKSHEET_NAME = "Métricas"
METRICS_FILE_NAME = "metricas.xlsx"
DOCKER_TIMEOUT_SECONDS = 10
PEAK_SAMPLE_INTERVAL_SECONDS = 0.05

PROCESS = psutil.Process(os.getpid())
XLSX_LOCK = threading.Lock()

COLUMNS = [
    "Endpoint",
    "Banco",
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

NUMERIC_COLUMNS = [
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
]

NUMERIC_COLUMN_INDEXES = [
    COLUMNS.index(column) + 1
    for column in NUMERIC_COLUMNS
]


def sanitize_endpoint_name(endpoint_name: str) -> str:
    sanitized = endpoint_name.replace("/", "_")
    sanitized = sanitized.replace("{", "").replace("}", "")
    sanitized = re.sub(r'[\\:*?"<>|]', "", sanitized)
    sanitized = sanitized.replace(" ", "_")
    sanitized = re.sub(r"_+", "_", sanitized)
    sanitized = sanitized.strip("_")
    return sanitized or "endpoint"


def _safe_float(value: Any) -> float | None:
    if value is None:
        return None

    if isinstance(value, (int, float)):
        return max(float(value), 0.0)

    text = str(value).strip()
    if not text or text.upper() in {"N/A", "NONE", "NULL"}:
        return None

    text = text.replace(",", ".")
    match = re.search(r"-?\d+(?:\.\d+)?", text)
    if not match:
        return None

    try:
        return max(float(match.group(0)), 0.0)
    except ValueError:
        return None


def _bytes_to_mb(value: int | float | None) -> float | None:
    if value is None:
        return None
    return round(max(float(value), 0.0) / 1024 / 1024, 2)


def _delta_bytes(final_value: int | None, initial_value: int | None) -> int | None:
    if final_value is None or initial_value is None:
        return None
    return max(final_value - initial_value, 0)


def _format_metric(value: float | int | None) -> float | str:
    if value is None:
        return "N/A"
    return round(max(float(value), 0.0), 2)


def _get_process_memory_mb() -> float:
    return max(PROCESS.memory_info().rss / 1024 / 1024, 0.0)


def _safe_process_io() -> tuple[int | None, int | None]:
    try:
        counters = PROCESS.io_counters()
        return counters.read_bytes, counters.write_bytes
    except (AttributeError, psutil.Error):
        logger.exception("Erro ao coletar I/O do processo FastAPI.")
        return None, None


def _safe_machine_io() -> tuple[int | None, int | None]:
    try:
        counters = psutil.disk_io_counters()
        if counters is None:
            return None, None
        return counters.read_bytes, counters.write_bytes
    except psutil.Error:
        logger.exception("Erro ao coletar I/O de disco da máquina.")
        return None, None


def collect_metrics_peak(metrics: dict[str, Any]) -> None:
    while metrics.get("collecting_peaks", False):
        try:
            cpu_percent = psutil.cpu_percent(interval=None)
            memory_mb = _get_process_memory_mb()

            with metrics["peak_lock"]:
                metrics["machine_cpu_peak_percent"] = max(
                    metrics.get("machine_cpu_peak_percent", 0.0),
                    cpu_percent,
                )
                metrics["process_memory_peak_mb"] = max(
                    metrics.get("process_memory_peak_mb", 0.0),
                    memory_mb,
                )
        except Exception:
            logger.exception("Erro durante coleta de pico de CPU/memória.")

        time.sleep(PEAK_SAMPLE_INTERVAL_SECONDS)


def start_metrics() -> dict[str, Any]:
    process_read, process_write = _safe_process_io()
    machine_read, machine_write = _safe_machine_io()
    initial_memory_mb = _get_process_memory_mb()

    psutil.cpu_percent(interval=None)

    metrics: dict[str, Any] = {
        "start_time": time.perf_counter(),
        "start_process_disk_read": process_read,
        "start_process_disk_write": process_write,
        "start_machine_disk_read": machine_read,
        "start_machine_disk_write": machine_write,
        "machine_cpu_peak_percent": 0.0,
        "process_memory_peak_mb": initial_memory_mb,
        "collecting_peaks": True,
        "peak_lock": threading.Lock(),
    }

    peak_thread = threading.Thread(
        target=collect_metrics_peak,
        args=(metrics,),
        daemon=True,
    )
    metrics["peak_thread"] = peak_thread
    peak_thread.start()

    return metrics


def _convert_docker_value_to_mb(value: str) -> float | None:
    text = str(value).strip().replace(",", ".")
    match = re.match(r"^\s*(-?\d+(?:\.\d+)?)\s*([a-zA-Z]*)\s*$", text)
    if not match:
        logger.warning("Não foi possível converter valor Docker para MB: %s", value)
        return None

    number = max(float(match.group(1)), 0.0)
    unit = match.group(2).lower()

    factors = {
        "": 1.0,
        "b": 1 / 1024 / 1024,
        "kb": 1 / 1000,
        "kib": 1 / 1024,
        "mb": 1.0,
        "mib": 1.0,
        "gb": 1000.0,
        "gib": 1024.0,
        "tb": 1000.0 * 1000.0,
        "tib": 1024.0 * 1024.0,
    }

    factor = factors.get(unit)
    if factor is None:
        logger.warning("Unidade Docker desconhecida: %s", unit)
        return None

    return round(number * factor, 2)


def _parse_docker_cpu(cpu_value: str) -> float | None:
    cpu = _safe_float(cpu_value.replace("%", ""))
    return round(cpu, 2) if cpu is not None else None


def _parse_docker_memory_mb(memory_value: str) -> float | None:
    used_memory = memory_value.split("/", 1)[0].strip()
    return _convert_docker_value_to_mb(used_memory)


def _parse_docker_io_mb(block_io_value: str) -> float | None:
    parts = [part.strip() for part in block_io_value.split("/", 1)]
    if len(parts) != 2:
        logger.warning("Formato inesperado de I/O Docker: %s", block_io_value)
        return None

    read_mb = _convert_docker_value_to_mb(parts[0])
    write_mb = _convert_docker_value_to_mb(parts[1])

    if read_mb is None and write_mb is None:
        return None

    return round((read_mb or 0.0) + (write_mb or 0.0), 2)


def get_qdrant_docker_metrics() -> dict[str, float | str]:
    command = [
        "docker",
        "stats",
        DOCKER_CONTAINER_NAME,
        "--no-stream",
        "--format",
        "{{.Name}}|{{.CPUPerc}}|{{.MemUsage}}|{{.BlockIO}}",
    ]

    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=DOCKER_TIMEOUT_SECONDS,
            check=False,
        )
    except Exception:
        logger.exception("Erro ao executar docker stats para o Qdrant.")
        return {
            "cpu_docker_percent": "N/A",
            "ram_docker_mb": "N/A",
            "io_docker_mb": "N/A",
        }

    if result.returncode != 0:
        logger.error(
            "docker stats falhou para o container %s. stderr=%s stdout=%s",
            DOCKER_CONTAINER_NAME,
            result.stderr.strip(),
            result.stdout.strip(),
        )
        return {
            "cpu_docker_percent": "N/A",
            "ram_docker_mb": "N/A",
            "io_docker_mb": "N/A",
        }

    output = result.stdout.strip()
    parts = [part.strip() for part in output.split("|")]

    if len(parts) != 4:
        logger.error("Formato inesperado do docker stats: %s", output)
        return {
            "cpu_docker_percent": "N/A",
            "ram_docker_mb": "N/A",
            "io_docker_mb": "N/A",
        }

    _, cpu_value, memory_value, block_io_value = parts

    return {
        "cpu_docker_percent": _format_metric(_parse_docker_cpu(cpu_value)),
        "ram_docker_mb": _format_metric(_parse_docker_memory_mb(memory_value)),
        "io_docker_mb": _format_metric(_parse_docker_io_mb(block_io_value)),
    }


def _xlsx_path(endpoint_name: str) -> str:
    endpoint_dir = os.path.join(METRICS_DIR, sanitize_endpoint_name(endpoint_name))
    os.makedirs(endpoint_dir, exist_ok=True)
    return os.path.join(endpoint_dir, METRICS_FILE_NAME)


def _load_or_create_workbook(file_path: str) -> tuple[openpyxl.Workbook, openpyxl.worksheet.worksheet.Worksheet]:
    if os.path.exists(file_path):
        workbook = openpyxl.load_workbook(file_path)
        if WORKSHEET_NAME in workbook.sheetnames:
            worksheet = workbook[WORKSHEET_NAME]
        else:
            worksheet = workbook.create_sheet(WORKSHEET_NAME)
            worksheet.append(COLUMNS)
        return workbook, worksheet

    workbook = openpyxl.Workbook()
    worksheet = workbook.active
    worksheet.title = WORKSHEET_NAME
    worksheet.append(COLUMNS)
    return workbook, worksheet


def _remove_old_average_row(worksheet: openpyxl.worksheet.worksheet.Worksheet) -> None:
    for row_index in range(worksheet.max_row, 1, -1):
        if worksheet.cell(row=row_index, column=1).value == "MÉDIA":
            worksheet.delete_rows(row_index, 1)


def _append_average_row(worksheet: openpyxl.worksheet.worksheet.Worksheet) -> None:
    average_row = worksheet.max_row + 1
    worksheet.cell(row=average_row, column=1, value="MÉDIA")

    first_data_row = 2
    last_data_row = average_row - 1

    if last_data_row >= first_data_row:
        for column_index in NUMERIC_COLUMN_INDEXES:
            column_letter = worksheet.cell(row=1, column=column_index).column_letter
            worksheet.cell(
                row=average_row,
                column=column_index,
                value=f"=AVERAGE({column_letter}{first_data_row}:{column_letter}{last_data_row})",
            )

    for cell in worksheet[average_row]:
        cell.font = Font(bold=True)


def _format_worksheet(worksheet: openpyxl.worksheet.worksheet.Worksheet) -> None:
    worksheet.freeze_panes = "A2"

    for cell in worksheet[1]:
        cell.font = Font(bold=True)

    for row in worksheet.iter_rows(min_row=2, max_row=worksheet.max_row):
        is_average_row = row[0].value == "MÉDIA"
        for cell in row:
            if is_average_row:
                cell.font = Font(bold=True)
            if cell.column in NUMERIC_COLUMN_INDEXES:
                cell.number_format = "0.00"
            elif COLUMNS[cell.column - 1] == "DataHora":
                cell.number_format = "yyyy-mm-dd hh:mm:ss"

    for column_cells in worksheet.columns:
        max_length = 0
        column_letter = column_cells[0].column_letter
        for cell in column_cells:
            value = "" if cell.value is None else str(cell.value)
            max_length = max(max_length, len(value))
        worksheet.column_dimensions[column_letter].width = min(max_length + 2, 45)


def _save_metrics_xlsx(endpoint_name: str, row: list[Any]) -> str:
    file_path = _xlsx_path(endpoint_name)

    with XLSX_LOCK:
        workbook, worksheet = _load_or_create_workbook(file_path)

        if worksheet.max_row == 0:
            worksheet.append(COLUMNS)

        current_header = [cell.value for cell in worksheet[1]]
        if current_header != COLUMNS:
            worksheet.delete_rows(1, worksheet.max_row)
            worksheet.append(COLUMNS)

        _remove_old_average_row(worksheet)
        worksheet.append(row)
        _append_average_row(worksheet)
        _format_worksheet(worksheet)
        workbook.save(file_path)

    return file_path


def finish_metrics(metrics: dict[str, Any], endpoint_name: str, banco: str = BANCO_PADRAO) -> dict[str, float | str]:
    try:
        if metrics.get("finished"):
            return metrics.get("result", {})

        end_time = time.perf_counter()

        metrics["collecting_peaks"] = False
        peak_thread = metrics.get("peak_thread")
        if peak_thread is not None:
            peak_thread.join(timeout=1.0)

        operation_time_ms = round((end_time - metrics["start_time"]) * 1000, 2)

        end_process_read, end_process_write = _safe_process_io()
        end_machine_read, end_machine_write = _safe_machine_io()

        with metrics["peak_lock"]:
            machine_cpu_peak_percent = metrics.get("machine_cpu_peak_percent", 0.0)
            process_memory_peak_mb = metrics.get("process_memory_peak_mb", _get_process_memory_mb())

        final_cpu_sample = psutil.cpu_percent(interval=None)
        machine_cpu_peak_percent = max(machine_cpu_peak_percent, final_cpu_sample)
        process_memory_peak_mb = max(process_memory_peak_mb, _get_process_memory_mb())

        process_read_mb = _bytes_to_mb(_delta_bytes(end_process_read, metrics.get("start_process_disk_read")))
        process_write_mb = _bytes_to_mb(_delta_bytes(end_process_write, metrics.get("start_process_disk_write")))
        machine_read_mb = _bytes_to_mb(_delta_bytes(end_machine_read, metrics.get("start_machine_disk_read")))
        machine_write_mb = _bytes_to_mb(_delta_bytes(end_machine_write, metrics.get("start_machine_disk_write")))

        docker_metrics = get_qdrant_docker_metrics()

        result = {
            "tempo_operacao_ms": _format_metric(operation_time_ms),
            "cpu_maquina_pico_percentual": _format_metric(machine_cpu_peak_percent),
            "memoria_processo_pico_mb": _format_metric(process_memory_peak_mb),
            "leitura_disco_processo_mb": _format_metric(process_read_mb),
            "escrita_disco_processo_mb": _format_metric(process_write_mb),
            "leitura_disco_maquina_mb": _format_metric(machine_read_mb),
            "escrita_disco_maquina_mb": _format_metric(machine_write_mb),
            "cpu_docker_percentual": docker_metrics["cpu_docker_percent"],
            "ram_docker_mb": docker_metrics["ram_docker_mb"],
            "io_docker_mb": docker_metrics["io_docker_mb"],
        }

        row = [
            endpoint_name,
            banco,
            result["tempo_operacao_ms"],
            result["cpu_maquina_pico_percentual"],
            result["memoria_processo_pico_mb"],
            result["leitura_disco_processo_mb"],
            result["escrita_disco_processo_mb"],
            result["leitura_disco_maquina_mb"],
            result["escrita_disco_maquina_mb"],
            result["cpu_docker_percentual"],
            result["ram_docker_mb"],
            result["io_docker_mb"],
            datetime.now(),
        ]

        file_path = _save_metrics_xlsx(endpoint_name, row)
        metrics["finished"] = True
        metrics["result"] = result

        logger.info(
            "Metricas salvas em %s | endpoint=%s | tempo_ms=%s | cpu_pico=%s | memoria_pico_mb=%s",
            file_path,
            endpoint_name,
            result["tempo_operacao_ms"],
            result["cpu_maquina_pico_percentual"],
            result["memoria_processo_pico_mb"],
        )
        return result
    except Exception:
        logger.exception("Erro ao coletar ou salvar metricas. A requisicao principal nao sera interrompida.")
        metrics["finished"] = True
        metrics["result"] = {}
        return {}


def end_metrics(metrics: dict[str, Any], endpoint_name: str, banco: str = BANCO_PADRAO) -> None:
    finish_metrics(metrics, endpoint_name, banco)
