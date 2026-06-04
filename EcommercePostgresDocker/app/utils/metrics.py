import csv
import logging
import math
import os
import re
import threading
import time
import traceback
from datetime import datetime
from typing import Any

import docker
import psutil


METRICS_DIR = os.getenv("METRICS_DIR", os.path.join(os.getcwd(), "metricas"))
DOCKER_CONTAINER_NAME = os.getenv("METRICS_DOCKER_CONTAINER", "ecommerce_postgres")
DATABASE_NAME = "PostgreSQL"
CPU_SAMPLE_INTERVAL_SECONDS = 0.05
CPU_MACHINE_COLUMN = "CPU Máquina (%)"
_THREAD_LOCK_TYPE = type(threading.Lock())

CSV_COLUMNS = [
    "Endpoint",
    "Banco",
    "Tempo de Operação (ms)",
    CPU_MACHINE_COLUMN,
    "Memória Processo (MB)",
    "Leitura Disco Processo (MB)",
    "Escrita Disco Processo (MB)",
    "Leitura Disco Máquina (MB)",
    "Escrita Disco Máquina (MB)",
    "CPU Docker (%)",
    "RAM Docker",
    "I/O Docker",
    "DataHora",
]

NUMERIC_COLUMNS = [
    "Tempo de Operação (ms)",
    CPU_MACHINE_COLUMN,
    "Memória Processo (MB)",
    "Leitura Disco Processo (MB)",
    "Escrita Disco Processo (MB)",
    "Leitura Disco Máquina (MB)",
    "Escrita Disco Máquina (MB)",
    "CPU Docker (%)",
    "RAM Docker",
    "I/O Docker",
]

logger = logging.getLogger(__name__)


def _monitor_cpu_usage(
    stop_event: threading.Event,
    samples: list[float],
    lock: threading.Lock,
    interval: float = CPU_SAMPLE_INTERVAL_SECONDS,
) -> None:
    while not stop_event.is_set():
        try:
            sample = float(psutil.cpu_percent(interval=interval))
        except Exception:
            logger.exception("Erro ao coletar amostra de CPU da maquina")
            continue

        if math.isfinite(sample) and sample >= 0:
            with lock:
                samples.append(round(sample, 2))


def _start_cpu_monitor() -> dict:
    samples: list[float] = []
    lock = threading.Lock()
    stop_event = threading.Event()

    psutil.cpu_percent(interval=None)
    thread = threading.Thread(
        target=_monitor_cpu_usage,
        args=(stop_event, samples, lock),
        name="metrics-cpu-monitor",
        daemon=True,
    )
    thread.start()

    return {
        "cpu_monitor_stop_event": stop_event,
        "cpu_monitor_thread": thread,
        "cpu_samples": samples,
        "cpu_samples_lock": lock,
    }


def _stop_cpu_monitor(metrics: dict) -> tuple[list[float], float]:
    stop_event = metrics.get("cpu_monitor_stop_event")
    thread = metrics.get("cpu_monitor_thread")
    samples = metrics.get("cpu_samples")
    lock = metrics.get("cpu_samples_lock")

    if isinstance(stop_event, threading.Event):
        stop_event.set()

    if isinstance(thread, threading.Thread):
        thread.join(timeout=CPU_SAMPLE_INTERVAL_SECONDS * 2 + 0.02)

    if isinstance(samples, list) and isinstance(lock, _THREAD_LOCK_TYPE):
        with lock:
            valid_samples = [
                float(sample)
                for sample in samples
                if isinstance(sample, (int, float))
                and not isinstance(sample, bool)
                and math.isfinite(float(sample))
                and float(sample) >= 0
            ]
    else:
        valid_samples = []

    if not valid_samples:
        fallback_sample = float(psutil.cpu_percent(interval=CPU_SAMPLE_INTERVAL_SECONDS))
        if math.isfinite(fallback_sample) and fallback_sample >= 0:
            valid_samples.append(round(fallback_sample, 2))

    cpu_peak = round(max(valid_samples), 2) if valid_samples else 0.0
    return valid_samples, cpu_peak


def _bytes_to_mb(value: int | float) -> float:
    return round(value / (1024 * 1024), 2)


def _safe_positive_delta(end_value: int | float, start_value: int | float) -> float:
    return max(end_value - start_value, 0)


def _get_process_io(process: psutil.Process) -> tuple[int, int]:
    try:
        io_counters = process.io_counters()
        return io_counters.read_bytes, io_counters.write_bytes
    except (AttributeError, psutil.Error, OSError):
        return 0, 0


def _get_machine_io() -> tuple[int, int]:
    disk_io = psutil.disk_io_counters()
    if not disk_io:
        return 0, 0

    return disk_io.read_bytes, disk_io.write_bytes


def _get_metrics_dir() -> str:
    os.makedirs(METRICS_DIR, exist_ok=True)
    return METRICS_DIR


def sanitize_endpoint_name(endpoint_name: str) -> str:
    safe_name = endpoint_name.strip()
    safe_name = safe_name.replace("/", "_")
    safe_name = safe_name.replace("{", "").replace("}", "")
    safe_name = safe_name.replace(" ", "_")
    safe_name = re.sub(r'[\\:*?"<>|]', "", safe_name)
    safe_name = re.sub(r"_+", "_", safe_name)
    safe_name = safe_name.strip("_")

    return safe_name or "endpoint"


def _get_metrics_file_path(endpoint_name: str) -> str:
    endpoint_dir = os.path.join(_get_metrics_dir(), sanitize_endpoint_name(endpoint_name))
    os.makedirs(endpoint_dir, exist_ok=True)
    return os.path.join(endpoint_dir, "metricas_postgresql.csv")


def _to_float(value: Any) -> float | None:
    if value is None:
        return None

    if isinstance(value, bool):
        return None

    if isinstance(value, (int, float)):
        number = float(value)
        return number if math.isfinite(number) else None

    text = str(value).strip()
    if not text or text.upper() == "N/A":
        return None

    text = text.replace("%", "").replace("MB", "").replace(",", ".").strip()
    match = re.search(r"-?\d+(?:\.\d+)?", text)
    if not match:
        return None

    number = float(match.group(0))
    return number if math.isfinite(number) else None


def _normalize_number(value: Any) -> float | str:
    number = _to_float(value)
    if number is None:
        return ""
    return round(number, 2)


def _normalize_row(row: dict) -> dict:
    normalized = {column: row.get(column, "") for column in CSV_COLUMNS}

    normalized["Endpoint"] = normalized.get("Endpoint") or ""
    normalized["Banco"] = DATABASE_NAME if normalized.get("Endpoint") != "MÉDIA" else ""
    normalized["DataHora"] = normalized.get("DataHora") or ""

    for column in NUMERIC_COLUMNS:
        normalized[column] = _normalize_number(normalized.get(column))

    normalized["CPU Docker (%)"] = parse_docker_cpu(row.get("CPU Docker (%)"))
    normalized["RAM Docker"] = parse_docker_ram(row.get("RAM Docker"))
    normalized["I/O Docker"] = parse_docker_io(row.get("I/O Docker"))

    return normalized


def _build_average_row(rows: list[dict]) -> dict:
    average_row = {column: "" for column in CSV_COLUMNS}
    average_row["Endpoint"] = "MÉDIA"

    for column in NUMERIC_COLUMNS:
        values = []
        for row in rows:
            number = _to_float(row.get(column))
            if number is not None:
                values.append(number)

        average_row[column] = round(sum(values) / len(values), 2) if values else ""

    return average_row


def _read_metric_rows(csv_path: str) -> list[dict]:
    if not os.path.exists(csv_path) or os.path.getsize(csv_path) == 0:
        return []

    with open(csv_path, mode="r", newline="", encoding="utf-8-sig") as csv_file:
        reader = csv.DictReader(csv_file)
        rows = []
        for row in reader:
            if row.get("Endpoint") in {"MÉDIA", "MÃ‰DIA"}:
                continue
            rows.append(_normalize_row(row))
        return rows


def _save_metrics_csv(row: dict, endpoint_name: str) -> str:
    csv_path = _get_metrics_file_path(endpoint_name)
    rows = _read_metric_rows(csv_path)
    rows.append(_normalize_row(row))
    average_row = _build_average_row(rows)

    with open(csv_path, mode="w", newline="", encoding="utf-8-sig") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
        writer.writerow(average_row)
        csv_file.flush()
        os.fsync(csv_file.fileno())

    return csv_path


def _container_to_dict(container: Any) -> dict:
    image_tags = getattr(container.image, "tags", []) or []
    return {
        "id": container.short_id,
        "name": container.name,
        "image": image_tags[0] if image_tags else getattr(container.image, "short_id", ""),
        "status": container.status,
    }


def _find_postgres_container(client: Any, container_name: str) -> tuple[Any | None, list[dict]]:
    containers = client.containers.list(all=True)
    containers_found = [_container_to_dict(container) for container in containers]

    for container in containers:
        if container.name == container_name:
            return container, containers_found

    for container in containers:
        image_tags = getattr(container.image, "tags", []) or []
        image_text = " ".join(image_tags).lower()
        if "postgres" in image_text:
            return container, containers_found

    logger.error(
        "Container %s nao encontrado. Containers encontrados: %s",
        container_name,
        containers_found,
    )
    return None, containers_found


def _parse_size_to_mb(value: Any) -> float | None:
    if value is None:
        return None

    if isinstance(value, (int, float)) and not isinstance(value, bool):
        number = float(value)
        return round(number, 2) if math.isfinite(number) else None

    text = str(value).strip().replace(",", ".")
    if not text or text.upper() == "N/A":
        return None

    match = re.search(r"(-?\d+(?:\.\d+)?)\s*([kmgt]?i?b)?", text, flags=re.IGNORECASE)
    if not match:
        return None

    number = float(match.group(1))
    unit = (match.group(2) or "mb").lower()
    factors = {
        "b": 1 / (1024 * 1024),
        "kb": 1 / 1024,
        "kib": 1 / 1024,
        "mb": 1,
        "mib": 1,
        "gb": 1024,
        "gib": 1024,
        "tb": 1024 * 1024,
        "tib": 1024 * 1024,
    }

    return round(number * factors.get(unit, 1), 2)


def parse_docker_cpu(value: Any) -> float | str:
    number = _to_float(value)
    return round(number, 2) if number is not None else ""


def parse_docker_ram(value: Any) -> float | str:
    if value is None:
        return ""

    used_text = str(value).split("/", maxsplit=1)[0].strip()
    used_mb = _parse_size_to_mb(used_text)
    return used_mb if used_mb is not None else ""


def parse_docker_io(value: Any) -> float | str:
    if value is None:
        return ""

    parts = str(value).split("/")
    values = []
    for part in parts[:2]:
        parsed = _parse_size_to_mb(part.strip())
        values.append(parsed or 0)

    if not values:
        return ""

    return round(sum(values), 2)


def get_docker_debug_info(container_name: str = DOCKER_CONTAINER_NAME) -> dict:
    socket_path = "/var/run/docker.sock"
    info = {
        "docker_socket_exists": os.path.exists(socket_path),
        "container_name_expected": container_name,
        "containers": [],
        "container_selected": None,
        "docker_stats": None,
        "error": None,
    }

    client = None
    try:
        client = docker.from_env()
        client.ping()
        container, containers_found = _find_postgres_container(client, container_name)
        info["containers"] = containers_found

        if not container:
            info["error"] = (
                f"Container {container_name} nao encontrado. "
                f"Containers encontrados: {containers_found}"
            )
            return info

        info["container_selected"] = _container_to_dict(container)
        info["docker_stats"] = _calculate_docker_stats(container.stats(stream=False))
        return info
    except docker.errors.DockerException as e:
        error_message = (
            "Docker SDK nao conseguiu acessar o Docker Engine. "
            "Verifique se /var/run/docker.sock esta montado no container da API."
        )
        logger.exception(error_message)
        info["error"] = f"{error_message} Erro original: {repr(e)}"
        return info
    except Exception as e:
        logger.exception("Erro inesperado ao consultar Docker SDK")
        info["error"] = repr(e)
        return info
    finally:
        if client:
            client.close()


def _calculate_docker_stats(stats: dict) -> tuple[float | str, float | str, float | str]:
    cpu_stats = stats.get("cpu_stats", {})
    precpu_stats = stats.get("precpu_stats", {})

    cpu_usage = cpu_stats.get("cpu_usage", {})
    precpu_usage = precpu_stats.get("cpu_usage", {})

    cpu_delta = cpu_usage.get("total_usage", 0) - precpu_usage.get("total_usage", 0)
    system_delta = cpu_stats.get("system_cpu_usage", 0) - precpu_stats.get(
        "system_cpu_usage",
        0,
    )
    online_cpus = cpu_stats.get("online_cpus") or len(
        cpu_usage.get("percpu_usage") or []
    ) or 1

    cpu_docker = 0.0
    if cpu_delta > 0 and system_delta > 0:
        cpu_docker = round((cpu_delta / system_delta) * online_cpus * 100, 2)

    memory_stats = stats.get("memory_stats", {})
    ram_docker = _bytes_to_mb(memory_stats.get("usage", 0))

    read_bytes = 0
    write_bytes = 0
    blkio_entries = stats.get("blkio_stats", {}).get(
        "io_service_bytes_recursive",
        [],
    )

    for entry in blkio_entries:
        operation = entry.get("op", "").lower()
        value = entry.get("value", 0)
        if operation == "read":
            read_bytes += value
        elif operation == "write":
            write_bytes += value

    io_docker = round(_bytes_to_mb(read_bytes) + _bytes_to_mb(write_bytes), 2)
    return cpu_docker, ram_docker, io_docker


def get_docker_stats(container_name: str = DOCKER_CONTAINER_NAME) -> tuple[float | str, float | str, float | str]:
    client = None
    try:
        client = docker.from_env()
        client.ping()
        container, _ = _find_postgres_container(client, container_name)

        if not container:
            return "", "", ""

        stats = container.stats(stream=False)
    except docker.errors.DockerException:
        logger.exception(
            "Docker SDK nao conseguiu acessar o Docker Engine. "
            "Verifique se /var/run/docker.sock esta montado no container da API."
        )
        return "", "", ""
    except Exception:
        logger.exception("Erro inesperado ao coletar metricas Docker")
        return "", "", ""
    finally:
        if client:
            client.close()

    try:
        return _calculate_docker_stats(stats)
    except Exception:
        logger.exception("Erro ao interpretar metricas Docker do container %s", container_name)
        return "", "", ""


def start_metrics() -> dict:
    try:
        process = psutil.Process(os.getpid())
        process_read, process_write = _get_process_io(process)
        machine_read, machine_write = _get_machine_io()
        cpu_monitor = _start_cpu_monitor()

        return {
            "start_timestamp": datetime.now(),
            "start_time": time.perf_counter(),
            "start_process_read": process_read,
            "start_process_write": process_write,
            "start_machine_read": machine_read,
            "start_machine_write": machine_write,
            **cpu_monitor,
        }
    except Exception as e:
        logger.exception("Erro ao iniciar metricas")
        print(f"Erro ao iniciar metricas: {e}", flush=True)
        try:
            cpu_monitor = _start_cpu_monitor()
        except Exception:
            logger.exception("Erro ao iniciar monitor de CPU da maquina")
            cpu_monitor = {}

        return {
            "start_timestamp": datetime.now(),
            "start_time": time.perf_counter(),
            "start_process_read": 0,
            "start_process_write": 0,
            "start_machine_read": 0,
            "start_machine_write": 0,
            **cpu_monitor,
        }


def end_metrics(metrics: dict, endpoint_name: str, banco: str = DATABASE_NAME) -> None:
    try:
        date_time = datetime.now()
        start_timestamp = metrics.get("start_timestamp")
        process = psutil.Process(os.getpid())

        process_read, process_write = _get_process_io(process)
        machine_read, machine_write = _get_machine_io()
        process_memory = process.memory_info().rss

        total_time_ms = round(
            (time.perf_counter() - metrics.get("start_time", time.perf_counter())) * 1000,
            2,
        )
        memory_process_mb = _bytes_to_mb(process_memory)
        process_read_mb = _bytes_to_mb(
            _safe_positive_delta(process_read, metrics.get("start_process_read", 0))
        )
        process_write_mb = _bytes_to_mb(
            _safe_positive_delta(process_write, metrics.get("start_process_write", 0))
        )
        machine_read_mb = _bytes_to_mb(
            _safe_positive_delta(machine_read, metrics.get("start_machine_read", 0))
        )
        machine_write_mb = _bytes_to_mb(
            _safe_positive_delta(machine_write, metrics.get("start_machine_write", 0))
        )
        cpu_samples, cpu_machine_peak = _stop_cpu_monitor(metrics)
        logger.info(
            (
                "Diagnostico CPU maquina | endpoint=%s | inicio=%s | fim=%s | "
                "duracao_ms=%s | amostras=%s | maximo=%s | valor_salvo=%s"
            ),
            endpoint_name,
            start_timestamp,
            date_time,
            total_time_ms,
            cpu_samples,
            cpu_machine_peak,
            cpu_machine_peak,
        )
        print("===== DIAGNOSTICO CPU MAQUINA =====", flush=True)
        print(f"Endpoint: {endpoint_name}", flush=True)
        print(f"Inicio: {start_timestamp}", flush=True)
        print(f"Fim: {date_time}", flush=True)
        print(f"Duracao ms: {total_time_ms}", flush=True)
        print(f"Amostras CPU: {cpu_samples}", flush=True)
        print(f"Maximo CPU: {cpu_machine_peak}", flush=True)
        print(f"Valor salvo CPU Máquina (%): {cpu_machine_peak}", flush=True)
        if total_time_ms < 50:
            message = "Endpoint muito rapido para amostragem confiavel de CPU da maquina."
            logger.info(message)
            print(message, flush=True)

        cpu_docker, ram_docker, io_docker = get_docker_stats()

        row = {
            "Endpoint": endpoint_name,
            "Banco": DATABASE_NAME,
            "Tempo de Operação (ms)": total_time_ms,
            CPU_MACHINE_COLUMN: cpu_machine_peak,
            "Memória Processo (MB)": memory_process_mb,
            "Leitura Disco Processo (MB)": process_read_mb,
            "Escrita Disco Processo (MB)": process_write_mb,
            "Leitura Disco Máquina (MB)": machine_read_mb,
            "Escrita Disco Máquina (MB)": machine_write_mb,
            "CPU Docker (%)": cpu_docker,
            "RAM Docker": ram_docker,
            "I/O Docker": io_docker,
            "DataHora": date_time.strftime("%Y-%m-%d %H:%M:%S.%f"),
        }

        print("===== METRICAS =====", flush=True)
        for column in CSV_COLUMNS:
            print(f"{column}: {row[column]}", flush=True)

        csv_path = _save_metrics_csv(row, endpoint_name)
        print(f"Arquivo de metricas salvo em: {csv_path}", flush=True)
        logger.info("Arquivo de metricas salvo em: %s", csv_path)
    except Exception as e:
        logger.exception("Erro ao salvar metricas no CSV")
        print(f"Erro ao salvar metricas no CSV: {e}", flush=True)
        traceback.print_exc()
