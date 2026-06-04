import csv
import logging
import os
import re
import threading
import time
from datetime import datetime
from pathlib import Path

import psutil
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter


logger = logging.getLogger(__name__)

METRICS_DIR = Path(os.getenv("METRICS_DIR", "metricas"))
METRICS_FILENAME = os.getenv("METRICS_FILENAME", "metricas.xlsx")
CSV_METRICS_FILENAME = os.getenv("CSV_METRICS_FILENAME", "metricas.csv")
LEGACY_METRICS_FILENAME = "metricas_sql_server.xlsx"
LEGACY_CSV_FILENAME = "metricas_sql_server.csv"
WORKSHEET_NAME = "Metricas"
BYTES_IN_MB = 1024 * 1024
BANCO = "SQL Server Local"
SAMPLE_INTERVAL_SECONDS = 0.05

XLSX_FIELDS = [
    "Endpoint",
    "Banco",
    "Tempo de Operacao (ms)",
    "CPU Maquina Pico (%)",
    "Memoria Processo Pico (MB)",
    "Leitura Disco Processo (MB)",
    "Escrita Disco Processo (MB)",
    "Leitura Disco Maquina (MB)",
    "Escrita Disco Maquina (MB)",
    "DataHora",
]
NUMERIC_FIELDS = [
    "Tempo de Operacao (ms)",
    "CPU Maquina Pico (%)",
    "Memoria Processo Pico (MB)",
    "Leitura Disco Processo (MB)",
    "Escrita Disco Processo (MB)",
    "Leitura Disco Maquina (MB)",
    "Escrita Disco Maquina (MB)",
]
LEGACY_FIELD_MAP = {
    "Tempo de OperaÃ§Ã£o (ms)": "Tempo de Operacao (ms)",
    "CPU MÃ¡quina (%)": "CPU Maquina Pico (%)",
    "CPU MÃ¡quina Pico (%)": "CPU Maquina Pico (%)",
    "MemÃ³ria Processo (MB)": "Memoria Processo Pico (MB)",
    "MemÃ³ria Processo Pico (MB)": "Memoria Processo Pico (MB)",
    "Leitura Disco MÃ¡quina (MB)": "Leitura Disco Maquina (MB)",
    "Escrita Disco MÃ¡quina (MB)": "Escrita Disco Maquina (MB)",
}

METRICS_DIR.mkdir(parents=True, exist_ok=True)


def start_metrics():
    process = psutil.Process(os.getpid())
    process_io = _get_process_io_counters(process)
    machine_disk_io = psutil.disk_io_counters()
    psutil.cpu_percent(interval=None)

    metrics = {
        "start_time": time.perf_counter(),
        "process": process,
        "process_read_bytes_start": process_io.read_bytes if process_io else 0,
        "process_write_bytes_start": process_io.write_bytes if process_io else 0,
        "machine_read_bytes_start": machine_disk_io.read_bytes if machine_disk_io else 0,
        "machine_write_bytes_start": machine_disk_io.write_bytes if machine_disk_io else 0,
        "cpu_machine_peak": 0.0,
        "process_memory_peak": process.memory_info().rss,
        "lock": threading.Lock(),
        "stop_event": threading.Event(),
    }
    collect_metrics_peak(metrics)

    sampler = threading.Thread(
        target=_sample_metrics_until_stopped,
        args=(metrics,),
        name="metrics-peak-sampler",
        daemon=True,
    )
    metrics["sampler_thread"] = sampler
    sampler.start()
    return metrics


def collect_metrics_peak(metrics):
    process = metrics.get("process") or psutil.Process(os.getpid())

    try:
        cpu_machine = psutil.cpu_percent(interval=None)
    except psutil.Error:
        cpu_machine = 0.0

    try:
        process_memory = process.memory_info().rss
    except psutil.Error:
        process_memory = 0

    lock = metrics.get("lock")
    if lock:
        with lock:
            _update_peak_values(metrics, cpu_machine, process_memory)
    else:
        _update_peak_values(metrics, cpu_machine, process_memory)
    return metrics


def end_metrics(metrics, endpoint_name):
    try:
        collect_metrics_peak(metrics)
        _stop_sampler(metrics)
        collect_metrics_peak(metrics)
        operation_time_ms = round((time.perf_counter() - metrics["start_time"]) * 1000, 2)

        process = metrics.get("process") or psutil.Process(os.getpid())
        process_io = _get_process_io_counters(process)
        machine_disk_io = psutil.disk_io_counters()

        process_read_bytes_end = (
            process_io.read_bytes
            if process_io
            else metrics.get("process_read_bytes_start", 0)
        )
        process_write_bytes_end = (
            process_io.write_bytes
            if process_io
            else metrics.get("process_write_bytes_start", 0)
        )
        machine_read_bytes_end = (
            machine_disk_io.read_bytes
            if machine_disk_io
            else metrics.get("machine_read_bytes_start", 0)
        )
        machine_write_bytes_end = (
            machine_disk_io.write_bytes
            if machine_disk_io
            else metrics.get("machine_write_bytes_start", 0)
        )

        with metrics["lock"]:
            cpu_machine_peak = metrics["cpu_machine_peak"]
            process_memory_peak = metrics["process_memory_peak"]

        row = {
            "Endpoint": endpoint_name,
            "Banco": BANCO,
            "Tempo de Operacao (ms)": operation_time_ms,
            "CPU Maquina Pico (%)": round(cpu_machine_peak, 2),
            "Memoria Processo Pico (MB)": round(process_memory_peak / BYTES_IN_MB, 2),
            "Leitura Disco Processo (MB)": _bytes_delta_to_mb(
                process_read_bytes_end,
                metrics.get("process_read_bytes_start", 0),
            ),
            "Escrita Disco Processo (MB)": _bytes_delta_to_mb(
                process_write_bytes_end,
                metrics.get("process_write_bytes_start", 0),
            ),
            "Leitura Disco Maquina (MB)": _bytes_delta_to_mb(
                machine_read_bytes_end,
                metrics.get("machine_read_bytes_start", 0),
            ),
            "Escrita Disco Maquina (MB)": _bytes_delta_to_mb(
                machine_write_bytes_end,
                metrics.get("machine_write_bytes_start", 0),
            ),
            "DataHora": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
    except Exception:
        logger.exception("[METRICAS] Erro ao coletar metricas do endpoint=%s", endpoint_name)
        row = _empty_metrics_row(endpoint_name)

    csv_path = None
    xlsx_path = None
    try:
        csv_path = _save_metrics_csv_row(endpoint_name, row)
    except Exception:
        logger.exception("[METRICAS] Erro ao salvar CSV do endpoint=%s", endpoint_name)

    try:
        xlsx_path = _save_metrics_row(endpoint_name, row)
    except Exception:
        logger.exception("[METRICAS] Erro ao salvar XLSX do endpoint=%s", endpoint_name)

    logger.info(
        "[METRICAS] Endpoint=%s | Banco=%s | Tempo=%s ms | CPU Maquina Pico=%s%% | "
        "Memoria Processo Pico=%s MB | CSV=%s | XLSX=%s",
        row["Endpoint"],
        row["Banco"],
        row["Tempo de Operacao (ms)"],
        row["CPU Maquina Pico (%)"],
        row["Memoria Processo Pico (MB)"],
        csv_path,
        xlsx_path,
    )
    return row


def _sample_metrics_until_stopped(metrics):
    stop_event = metrics["stop_event"]
    while not stop_event.wait(SAMPLE_INTERVAL_SECONDS):
        collect_metrics_peak(metrics)


def _stop_sampler(metrics):
    stop_event = metrics.get("stop_event")
    sampler_thread = metrics.get("sampler_thread")

    if stop_event:
        stop_event.set()
    if sampler_thread and sampler_thread.is_alive():
        sampler_thread.join(timeout=SAMPLE_INTERVAL_SECONDS * 2)


def _update_peak_values(metrics, cpu_machine, process_memory):
    metrics["cpu_machine_peak"] = max(metrics.get("cpu_machine_peak", 0.0), cpu_machine)
    metrics["process_memory_peak"] = max(metrics.get("process_memory_peak", 0), process_memory)


def _save_metrics_row(endpoint_name, row):
    endpoint_dir = METRICS_DIR / _endpoint_folder_name(endpoint_name)
    endpoint_dir.mkdir(parents=True, exist_ok=True)
    xlsx_path = endpoint_dir / METRICS_FILENAME
    rows = _read_existing_metric_rows(endpoint_dir, xlsx_path)
    rows.append(_normalize_metric_row(row))
    _write_xlsx(xlsx_path, rows)
    return xlsx_path


def _empty_metrics_row(endpoint_name):
    row = {field: None for field in XLSX_FIELDS}
    row["Endpoint"] = endpoint_name
    row["Banco"] = BANCO
    row["DataHora"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return row


def _save_metrics_csv_row(endpoint_name, row):
    endpoint_dir = METRICS_DIR / _endpoint_folder_name(endpoint_name)
    endpoint_dir.mkdir(parents=True, exist_ok=True)
    csv_path = endpoint_dir / CSV_METRICS_FILENAME
    write_header = not csv_path.exists() or csv_path.stat().st_size == 0

    with csv_path.open(mode="a", newline="", encoding="utf-8-sig") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=XLSX_FIELDS)
        if write_header:
            writer.writeheader()
        writer.writerow(_normalize_metric_row(row))

    return csv_path


def _read_existing_metric_rows(endpoint_dir, xlsx_path):
    source_xlsx_path = xlsx_path
    legacy_xlsx_path = endpoint_dir / LEGACY_METRICS_FILENAME
    if not source_xlsx_path.exists() and legacy_xlsx_path.exists():
        source_xlsx_path = legacy_xlsx_path

    if source_xlsx_path.exists() and source_xlsx_path.stat().st_size > 0:
        workbook = load_workbook(source_xlsx_path, data_only=False)
        worksheet = workbook[WORKSHEET_NAME] if WORKSHEET_NAME in workbook.sheetnames else workbook.active
        headers = [cell.value for cell in worksheet[1]]
        rows = []
        for values in worksheet.iter_rows(min_row=2, values_only=True):
            existing_row = dict(zip(headers, values))
            if existing_row.get("Endpoint") == "MEDIA" or existing_row.get("Endpoint") == "MÃ‰DIA":
                continue
            rows.append(_normalize_metric_row(existing_row))
        return rows

    csv_path = endpoint_dir / LEGACY_CSV_FILENAME
    if not csv_path.exists() or csv_path.stat().st_size == 0:
        return []

    with csv_path.open(mode="r", newline="", encoding="utf-8") as csv_file:
        reader = csv.DictReader(csv_file)
        return [
            _normalize_metric_row(existing_row)
            for existing_row in reader
            if existing_row.get("Endpoint") not in {"MEDIA", "MÃ‰DIA"}
        ]


def _write_xlsx(xlsx_path, rows):
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = WORKSHEET_NAME
    worksheet.append(XLSX_FIELDS)

    for row in rows:
        normalized = _normalize_metric_row(row)
        worksheet.append([normalized.get(field) for field in XLSX_FIELDS])

    average_row_number = worksheet.max_row + 1
    worksheet.cell(row=average_row_number, column=1, value="MEDIA")

    for field in NUMERIC_FIELDS:
        column_number = XLSX_FIELDS.index(field) + 1
        column_letter = get_column_letter(column_number)
        worksheet.cell(
            row=average_row_number,
            column=column_number,
            value=f'=IFERROR(AVERAGE({column_letter}2:{column_letter}{average_row_number - 1}),"")',
        )

    _format_worksheet(worksheet)
    workbook.save(xlsx_path)


def _format_worksheet(worksheet):
    worksheet.freeze_panes = "A2"
    for cell in worksheet[1]:
        cell.font = Font(bold=True)

    numeric_column_numbers = {XLSX_FIELDS.index(field) + 1 for field in NUMERIC_FIELDS}
    for column_number in numeric_column_numbers:
        for cell in worksheet.iter_cols(min_col=column_number, max_col=column_number, min_row=2):
            for item in cell:
                item.number_format = "0.00"

    for column_cells in worksheet.columns:
        max_length = 0
        column_letter = get_column_letter(column_cells[0].column)
        for cell in column_cells:
            value = "" if cell.value is None else str(cell.value)
            max_length = max(max_length, len(value))
        worksheet.column_dimensions[column_letter].width = min(max_length + 2, 35)


def _normalize_metric_row(row):
    normalized = {}
    for field in XLSX_FIELDS:
        normalized[field] = row.get(field)
        if normalized[field] is None:
            normalized[field] = row.get(_legacy_source_field(field))

    normalized["Banco"] = BANCO if normalized.get("Endpoint") != "MEDIA" else None
    for field in NUMERIC_FIELDS:
        normalized[field] = _to_number_or_empty(normalized.get(field))
    return normalized


def _legacy_source_field(field):
    for legacy_field, new_field in LEGACY_FIELD_MAP.items():
        if new_field == field:
            return legacy_field
    return field


def _bytes_delta_to_mb(final_value, initial_value):
    delta = max((final_value or 0) - (initial_value or 0), 0)
    return round(delta / BYTES_IN_MB, 2)


def _to_number_or_empty(value):
    if value is None or value == "":
        return None
    if isinstance(value, str) and value.startswith("="):
        return None
    try:
        return round(float(value), 2)
    except (TypeError, ValueError):
        return None


def _get_process_io_counters(process):
    try:
        return process.io_counters()
    except (AttributeError, psutil.Error):
        return None


def _endpoint_folder_name(endpoint_name):
    normalized = endpoint_name.lower().replace("/", "_").replace("\\", "_")
    normalized = re.sub(r"\s+", "_", normalized)
    normalized = re.sub(r"[^a-z0-9_.-]+", "_", normalized)
    normalized = "_".join(part for part in normalized.split("_") if part)
    return normalized or "endpoint"
