import os
import time

import psutil


_PROCESS = psutil.Process(os.getpid())
psutil.cpu_percent(interval=None)


def iniciar_metricas() -> float:
    return time.perf_counter()


def coletar_metricas(inicio: float) -> dict:
    disco = psutil.disk_io_counters()

    return {
        "tempo_operacao_ms": round((time.perf_counter() - inicio) * 1000, 2),
        "memoria_api_mb": round(_PROCESS.memory_info().rss / (1024 * 1024), 2),
        "cpu_maquina_percentual": max(psutil.cpu_percent(interval=0.05), 0),
        "leitura_disco_mb": round((disco.read_bytes if disco else 0) / (1024 * 1024), 2),
        "escrita_disco_mb": round((disco.write_bytes if disco else 0) / (1024 * 1024), 2),
    }


def resposta_com_metricas(dados, inicio: float) -> dict:
    return {
        "dados": dados,
        "metricas": coletar_metricas(inicio),
    }
