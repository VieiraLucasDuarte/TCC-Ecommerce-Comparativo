# Quickstart

## Instalar dependencias

```bash
pip install -r requirements.txt
```

Este projeto usa SQL Server local. Antes de iniciar a API, confirme que o SQL Server esta rodando e que o banco configurado em `.env` ou em `app/database.py` existe.

## Iniciar API

```bash
uvicorn app.main:app --reload
```

Windows com venv:

```bash
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

## Executar teste automatico completo

```bash
python tests/teste_automatico_completo.py
```

Windows com venv:

```bash
.\.venv\Scripts\python.exe tests\teste_automatico_completo.py
```

O teste valida a API em `http://localhost:8000/docs`, valida o banco SQL local pela API ou pela string de conexao do projeto, garante 10.000 produtos, 10.000 pessoas e 10.000 pedidos pelos endpoints reais, executa os endpoints principais e faz 100 chamadas aleatorias configuraveis.

As metricas da API sao geradas em:

```text
metricas/<endpoint>/metricas.xlsx
```
