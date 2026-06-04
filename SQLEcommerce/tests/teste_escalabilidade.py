import csv
import os
import random
import sys
import time
from datetime import datetime
from os import getenv
from pathlib import Path
from typing import Any

import requests


ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))


BASE_URL = getenv("BASE_URL", "http://localhost:8000").rstrip("/")
REQUEST_TIMEOUT = int(getenv("REQUEST_TIMEOUT", "60"))
LOTE_TIMEOUT = int(getenv("LOTE_TIMEOUT", "1800"))
PEDIDO_TIMEOUT = int(getenv("PEDIDO_TIMEOUT", "120"))
CENARIOS = [100, 1000, 10000]
PEDIDOS_NORMAIS = 10
METRICAS_DIR = ROOT_DIR / "metricas"
BANCO = "SQL Server Local"

ID_CAMPOS = (
    "id",
    "codigo",
    "codigoPessoa",
    "pessoa_id",
    "CodigoPessoa",
    "pedido_id",
    "produto_id",
)

COLUNAS = [
    "Cenario",
    "Operacao",
    "Endpoint",
    "Produtos na Base",
    "Pedidos na Base",
    "Pedido Normal Numero",
    "Status Code",
    "Tempo de Operação (ms)",
    "DataHora",
    "Memória Processo (MB)",
    "CPU Máquina (%)",
    "Leitura Disco Processo (MB)",
    "Escrita Disco Processo (MB)",
    "Leitura Disco Máquina (MB)",
    "Escrita Disco Máquina (MB)",
]

COLUNAS_NUMERICAS = [
    "Cenario",
    "Produtos na Base",
    "Pedidos na Base",
    "Pedido Normal Numero",
    "Status Code",
    "Tempo de Operação (ms)",
    "Memória Processo (MB)",
    "CPU Máquina (%)",
    "Leitura Disco Processo (MB)",
    "Escrita Disco Processo (MB)",
    "Leitura Disco Máquina (MB)",
    "Escrita Disco Máquina (MB)",
]

METRICAS_API_MAP = {
    "Memória Processo (MB)": ("memoria_api_mb", "memoria_processo_mb", "Memoria Processo (MB)"),
    "CPU Máquina (%)": ("cpu_maquina_percentual", "cpu_maquina_percent", "CPU Maquina (%)"),
    "Leitura Disco Processo (MB)": ("leitura_disco_processo_mb",),
    "Escrita Disco Processo (MB)": ("escrita_disco_processo_mb",),
    "Leitura Disco Máquina (MB)": ("leitura_disco_mb", "leitura_disco_maquina_mb"),
    "Escrita Disco Máquina (MB)": ("escrita_disco_mb", "escrita_disco_maquina_mb"),
}


class Endpoints:
    def __init__(self, paths: dict[str, Any]) -> None:
        self.criar_pessoa = escolher_endpoint(paths, "post", ["/pessoas/", "/pessoas"])
        self.criar_pedido = escolher_endpoint(paths, "post", ["/pedidos/", "/pedidos"])
        self.listar_produtos = escolher_endpoint(
            paths,
            "get",
            ["/produtos/", "/produtos"],
            obrigatorio=False,
        )
        self.produtos_lote = escolher_endpoint(paths, "post", ["/testes/produtos/lote"])
        self.pedidos_lote = escolher_endpoint(paths, "post", ["/testes/pedidos/lote"])
        self.limpar = escolher_endpoint(paths, "post", ["/testes/limpar"], obrigatorio=False)


def main() -> None:
    os.makedirs("metricas", exist_ok=True)
    METRICAS_DIR.mkdir(parents=True, exist_ok=True)

    session = requests.Session()
    openapi = validar_api(session)
    endpoints = Endpoints(openapi.get("paths", {}))
    imprimir_endpoints(endpoints)

    consolidado: list[dict[str, Any]] = []
    for cenario in CENARIOS:
        linhas = executar_cenario(session, endpoints, cenario)
        destino = METRICAS_DIR / f"metricas_escalabilidade_{cenario}.csv"
        escrever_csv(destino, linhas)
        consolidado.extend(linhas)
        print(f"CSV gerado: {destino}")

    destino_consolidado = METRICAS_DIR / "metricas_escalabilidade_consolidado.csv"
    escrever_csv(destino_consolidado, consolidado)
    print(f"CSV consolidado gerado: {destino_consolidado}")


def validar_api(session: requests.Session) -> dict[str, Any]:
    resultado = chamar_http(session, "GET", "/openapi.json", "validar_api", timeout=10)
    if not isinstance(resultado["json"], dict):
        raise RuntimeError(f"OpenAPI invalido. Resposta: {resultado['texto']}")
    return resultado["json"]


def executar_cenario(session: requests.Session, endpoints: Endpoints, cenario: int) -> list[dict[str, Any]]:
    print(f"\nCenario iniciado: {cenario} produtos / {cenario} pedidos na base")
    limpar_base()
    print("Base limpa.")

    print("Carga em lote iniciada.")
    produtos = preparar_produtos(session, endpoints, cenario)
    pessoa_id = preparar_pedidos(session, endpoints, cenario)
    print(f"Produtos criados em lote: {len(produtos)}")
    print(f"Pedidos criados em lote: {cenario}")

    print(f"Inicio das {PEDIDOS_NORMAIS} criacoes normais via POST /pedidos.")
    linhas: list[dict[str, Any]] = []
    for numero in range(1, PEDIDOS_NORMAIS + 1):
        produto = produtos[(numero - 1) % len(produtos)]
        produto_id = extrair_id(produto)
        if produto_id is None:
            raise RuntimeError(f"Nao foi possivel identificar ID do produto: {produto}")

        payload = {
            "id_pessoa": int(pessoa_id),
            "itens": [{"id_produto": int(produto_id), "quantidade": 1}],
        }
        resultado = chamar_http(
            session,
            "POST",
            endpoints.criar_pedido,
            "criar_pedido_normal",
            json=payload,
            timeout=PEDIDO_TIMEOUT,
        )
        print(
            f"POST /pedidos normal {numero}/{PEDIDOS_NORMAIS} | "
            f"status={resultado['status_code']} | tempo_ms={resultado['tempo_ms']}"
        )
        linhas.append(linha_pedido_normal(cenario, numero, resultado))

    return linhas


def limpar_base() -> None:
    from app.database import SessionLocal
    from app.models.pedido import Pedido
    from app.models.pedido_item import PedidoItem
    from app.models.pessoa import Pessoa
    from app.models.produto import Produto

    db = SessionLocal()
    try:
        db.query(PedidoItem).delete(synchronize_session=False)
        db.query(Pedido).delete(synchronize_session=False)
        db.query(Produto).delete(synchronize_session=False)
        db.query(Pessoa).delete(synchronize_session=False)
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def preparar_produtos(session: requests.Session, endpoints: Endpoints, quantidade: int) -> list[dict[str, Any]]:
    print(f"Carga em lote de produtos iniciada: {quantidade}")
    resultado = chamar_http(
        session,
        "POST",
        endpoints.produtos_lote,
        "preparar_produtos_lote",
        params={"quantidade": quantidade},
        timeout=LOTE_TIMEOUT,
    )
    quantidade_criada = quantidade_criada_lote(
        resultado["json"],
        ("quantidade_criada", "produtos_criados", "quantidade"),
    )
    if quantidade_criada is not None and quantidade_criada < quantidade:
        raise RuntimeError(
            f"Produtos em lote insuficientes. Esperado={quantidade}, "
            f"recebido={quantidade_criada}, resposta={resultado['json']}"
        )

    produtos = extrair_produtos(resultado["json"])
    if len(produtos) < quantidade:
        produtos = produtos_por_ids(resultado["json"])
    if len(produtos) < quantidade:
        produtos = listar_produtos_api(session, endpoints)
    if len(produtos) < quantidade:
        produtos = listar_produtos_banco()
    if len(produtos) < quantidade:
        produtos = fallback_ids_sequenciais(resultado["json"], quantidade)
    produtos = selecionar_ultimos_por_id(produtos, quantidade)
    if len(produtos) != quantidade:
        raise RuntimeError(
            f"Produtos em lote insuficientes. Esperado={quantidade}, recebido={len(produtos)}, "
            f"resposta={resultado['json']}"
        )
    return produtos


def preparar_pedidos(session: requests.Session, endpoints: Endpoints, quantidade: int) -> int:
    print(f"Carga em lote de pedidos iniciada: {quantidade}")
    resultado = chamar_http(
        session,
        "POST",
        endpoints.pedidos_lote,
        "preparar_pedidos_lote",
        params={"quantidade": quantidade},
        timeout=LOTE_TIMEOUT,
    )
    quantidade_criada = quantidade_criada_lote(
        resultado["json"],
        ("quantidade_criada", "pedidos_criados", "quantidade"),
    )
    if quantidade_criada is not None and quantidade_criada < quantidade:
        raise RuntimeError(
            f"Pedidos em lote insuficientes. Esperado={quantidade}, "
            f"recebido={quantidade_criada}, resposta={resultado['json']}"
        )

    payload = dados_da_resposta(resultado["json"])
    pessoa_id = extrair_id(payload)
    if pessoa_id is None:
        pessoa_id = extrair_id(resultado["json"])
    if pessoa_id is None:
        pessoa_id = criar_pessoa_preparacao(session, endpoints)
    if pessoa_id is None:
        pessoa_id = buscar_ultima_pessoa_banco()
    if pessoa_id is None:
        raise RuntimeError(f"Nao foi possivel identificar pessoa para pedidos normais. Resposta: {resultado['json']}")
    return int(pessoa_id)


def chamar_http(
    session: requests.Session,
    method: str,
    path: str,
    operacao: str,
    json: dict[str, Any] | None = None,
    params: dict[str, Any] | None = None,
    timeout: int = REQUEST_TIMEOUT,
) -> dict[str, Any]:
    url = f"{BASE_URL}{path}"
    inicio = time.perf_counter()
    response = session.request(method, url, json=json, params=params, timeout=timeout)
    tempo_ms = round((time.perf_counter() - inicio) * 1000, 2)
    data = tentar_json(response)

    print(f"Endpoint chamado: {method} {path} | status={response.status_code} | tempo_ms={tempo_ms}")
    if not response.ok:
        print(f"URL: {url}")
        print(f"Payload: {json or params or {}}")
        print(f"Status code: {response.status_code}")
        print(f"Resposta da API: {response.text[:2000]}")
        response.raise_for_status()

    return {
        "endpoint": path,
        "operacao": operacao,
        "status_code": response.status_code,
        "tempo_ms": tempo_ms,
        "json": data,
        "texto": response.text,
    }


def tentar_json(response: requests.Response) -> Any:
    try:
        return response.json()
    except ValueError:
        return {}


def escolher_endpoint(
    paths: dict[str, Any],
    method: str,
    candidatos: list[str],
    obrigatorio: bool = True,
) -> str | None:
    for candidato in candidatos:
        metodos = paths.get(candidato, {})
        if method.lower() in {item.lower() for item in metodos.keys()}:
            return candidato
    if obrigatorio:
        raise RuntimeError(
            f"Endpoint nao encontrado para {method.upper()} entre {candidatos}. "
            f"Endpoints disponiveis: {list(paths.keys())}"
        )
    return None


def imprimir_endpoints(endpoints: Endpoints) -> None:
    print("Endpoints detectados:")
    print(f"  POST pessoa preparacao: {endpoints.criar_pessoa}")
    print(f"  POST pedidos normal: {endpoints.criar_pedido}")
    print(f"  GET produtos: {endpoints.listar_produtos or 'nao encontrado'}")
    print(f"  POST produtos lote: {endpoints.produtos_lote}")
    print(f"  POST pedidos lote: {endpoints.pedidos_lote}")
    print(f"  POST limpar: {endpoints.limpar or 'nao encontrado'}")


def dados_da_resposta(data: Any) -> Any:
    if isinstance(data, dict) and "dados" in data:
        return data["dados"]
    return data


def extrair_id(data: Any) -> Any:
    if not isinstance(data, dict):
        return None
    for campo in ID_CAMPOS:
        valor = data.get(campo)
        if valor is not None:
            return valor
    return None


def extrair_produtos(data: Any) -> list[dict[str, Any]]:
    payload = dados_da_resposta(data)
    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)]
    if not isinstance(payload, dict):
        return []
    for campo in ("produtos", "itens", "items", "resultados", "dados"):
        valor = payload.get(campo)
        if isinstance(valor, list):
            return [item for item in valor if isinstance(item, dict)]
    return []


def produtos_por_ids(data: Any) -> list[dict[str, Any]]:
    payload = dados_da_resposta(data)
    if not isinstance(payload, dict):
        return []
    ids = payload.get("ids")
    if not isinstance(ids, list):
        return []
    return [{"id": item} for item in ids]


def listar_produtos_api(session: requests.Session, endpoints: Endpoints) -> list[dict[str, Any]]:
    if not endpoints.listar_produtos:
        return []
    resultado = chamar_http(
        session,
        "GET",
        endpoints.listar_produtos,
        "listar_produtos_preparacao",
        timeout=LOTE_TIMEOUT,
    )
    return extrair_produtos(resultado["json"])


def criar_pessoa_preparacao(session: requests.Session, endpoints: Endpoints) -> Any:
    resultado = chamar_http(
        session,
        "POST",
        endpoints.criar_pessoa,
        "criar_pessoa_preparacao",
        json={"nome": "Pessoa Preparacao Escalabilidade SQL Server"},
        timeout=REQUEST_TIMEOUT,
    )
    payload = dados_da_resposta(resultado["json"])
    pessoa_id = extrair_id(payload)
    if pessoa_id is None:
        pessoa_id = extrair_id(resultado["json"])
    return pessoa_id


def listar_produtos_banco() -> list[dict[str, Any]]:
    from app.database import SessionLocal
    from app.models.produto import Produto

    db = SessionLocal()
    try:
        produtos = db.query(Produto.id, Produto.valor).order_by(Produto.id).all()
        return [{"id": produto.id, "valor": produto.valor} for produto in produtos]
    finally:
        db.close()


def buscar_ultima_pessoa_banco() -> Any:
    from app.database import SessionLocal
    from app.models.pessoa import Pessoa

    db = SessionLocal()
    try:
        pessoa = db.query(Pessoa.id).order_by(Pessoa.id.desc()).first()
        return pessoa.id if pessoa else None
    finally:
        db.close()


def fallback_ids_sequenciais(data: Any, quantidade: int) -> list[dict[str, Any]]:
    quantidade_criada = quantidade_criada_lote(
        data,
        ("quantidade_criada", "produtos_criados", "quantidade"),
    )
    if quantidade_criada is not None and quantidade_criada >= quantidade:
        print("Resposta sem ids; usando fallback sequencial 1..N apos limpeza da base.")
        return [{"id": item} for item in range(1, quantidade + 1)]
    return []


def selecionar_ultimos_por_id(produtos: list[dict[str, Any]], quantidade: int) -> list[dict[str, Any]]:
    produtos_com_id = [produto for produto in produtos if extrair_id(produto) is not None]
    produtos_ordenados = sorted(produtos_com_id, key=lambda produto: int(extrair_id(produto)))
    return produtos_ordenados[-quantidade:]


def quantidade_criada_lote(data: Any, campos: tuple[str, ...]) -> int | None:
    payload = dados_da_resposta(data)
    if not isinstance(payload, dict):
        return None
    for campo in campos:
        valor = payload.get(campo)
        if valor is None:
            continue
        try:
            return int(valor)
        except (TypeError, ValueError):
            return None
    return None


def metricas_internas(resultado: dict[str, Any]) -> dict[str, Any]:
    data = resultado.get("json")
    if not isinstance(data, dict):
        return {}
    metricas = data.get("metricas")
    return metricas if isinstance(metricas, dict) else {}


def valor_metrica(metricas: dict[str, Any], nomes: tuple[str, ...]) -> Any:
    for nome in nomes:
        valor = metricas.get(nome)
        if valor is not None:
            return valor
    return ""


def linha_pedido_normal(cenario: int, numero: int, resultado: dict[str, Any]) -> dict[str, Any]:
    metricas = metricas_internas(resultado)
    linha = {
        "Cenario": cenario,
        "Operacao": "criar_pedido_normal",
        "Endpoint": resultado["endpoint"],
        "Produtos na Base": cenario,
        "Pedidos na Base": cenario + numero - 1,
        "Pedido Normal Numero": numero,
        "Status Code": resultado["status_code"],
        "Tempo de Operação (ms)": resultado["tempo_ms"],
        "DataHora": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "Memória Processo (MB)": "",
        "CPU Máquina (%)": "",
        "Leitura Disco Processo (MB)": "",
        "Escrita Disco Processo (MB)": "",
        "Leitura Disco Máquina (MB)": "",
        "Escrita Disco Máquina (MB)": "",
    }
    for coluna, nomes in METRICAS_API_MAP.items():
        linha[coluna] = valor_metrica(metricas, nomes)
    return linha


def escrever_csv(path: Path, linhas: list[dict[str, Any]]) -> None:
    linhas_csv = list(linhas)
    linhas_csv.append(linha_media(linhas))
    with path.open("w", newline="", encoding="utf-8-sig") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=COLUNAS)
        writer.writeheader()
        writer.writerows(linhas_csv)


def linha_media(linhas: list[dict[str, Any]]) -> dict[str, Any]:
    media = {coluna: "" for coluna in COLUNAS}
    media["Cenario"] = "MEDIA"
    media["Operacao"] = "MEDIA"
    media["Endpoint"] = "MEDIA"
    media["DataHora"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    for coluna in COLUNAS_NUMERICAS:
        valores = []
        for linha in linhas:
            valor = linha.get(coluna)
            if valor in ("", None):
                continue
            try:
                valores.append(float(valor))
            except (TypeError, ValueError):
                pass
        media[coluna] = round(sum(valores) / len(valores), 2) if valores else ""
    return media


if __name__ == "__main__":
    random.seed(time.time())
    main()
