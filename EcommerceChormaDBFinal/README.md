# E-commerce Vetorial com ChromaDB

Aplicação FastAPI simples para TCC usando ChromaDB local persistente, sem SQL, PostgreSQL ou Docker.

## Instalação

```powershell
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
```

## Iniciar API

Para benchmark, rode sem `--reload`:

```powershell
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

A API ficará em `http://127.0.0.1:8000` e a documentação em `/docs`.

## Popular Base

```powershell
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/testes/popular -ContentType "application/json" -Body '{"quantidade_produtos":10000,"quantidade_pessoas":10000,"quantidade_pedidos":10000}'
```

O endpoint usa inserção em lote diretamente nos serviços e evita chamar os endpoints oficiais item a item.

## Rodar Teste Automático

Com a API já iniciada:

```powershell
python tests\teste_automatico_completo.py
```

O teste verifica `/health`, popula 10000 produtos, 10000 pessoas e 10000 pedidos, faz warm-up e executa cada endpoint oficial 10 vezes.

## Métricas

Cada chamada adiciona uma linha em `metricas/<endpoint>/metricas.csv` com tempo, CPU, memória de processo e leituras/escritas de disco do processo e da máquina.

Os valores numéricos são salvos sem unidade. Tempo está em milissegundos, memória em MB, CPU em percentual e disco em MB.

Cada arquivo mantém uma linha `MÉDIA` no final, recalculada a cada nova gravação.

Para calcular médias por endpoint:

```powershell
python -m app.utils.calcular_medias
```

## Banco Vetorial

O ChromaDB persiste dados em `chromadb_data/`. O client, as collections e o modelo `all-MiniLM-L6-v2` são carregados uma única vez por processo.
