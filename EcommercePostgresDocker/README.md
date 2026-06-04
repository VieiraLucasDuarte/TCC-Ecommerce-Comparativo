# EcommercePostgresDocker

API FastAPI com PostgreSQL em Docker.

## Configuracao de banco

Quando a API roda localmente pelo PyCharm ou pelo terminal, ela deve acessar o PostgreSQL pela porta exposta no host:

```env
DATABASE_URL=postgresql+psycopg2://postgres:123456@localhost:5432/ecommerce
```

Essa configuracao esta em `.env.local`.

Quando a API tambem roda dentro do Docker Compose, ela deve acessar o servico PostgreSQL pelo nome do servico na rede interna do Compose:

```env
DATABASE_URL=postgresql+psycopg2://postgres:123456@postgres:5432/ecommerce
```

Essa configuracao esta em `.env.docker`.

O `docker-compose.yml` expoe o PostgreSQL em `5432:5432`, entao a API local consegue conectar em `localhost:5432`.

## Rodar apenas o banco

```bash
docker compose up -d postgres
```

Verifique se o container esta rodando:

```bash
docker ps
```

Depois rode a API localmente:

```bash
uvicorn app.main:app --reload
```

Por padrao, o projeto carrega `.env.local` se `DATABASE_URL` nao estiver definida no ambiente.

## Rodar API e banco no Docker

```bash
docker compose up --build
```

Nesse modo, o servico `api` usa `.env.docker` e conecta no banco pelo host `postgres`.

## Observacao para PyCharm

Ao executar pelo PyCharm, use `app.main:app` como aplicacao ASGI e garanta que o diretorio de trabalho seja a raiz do projeto. Se configurar variaveis de ambiente manualmente, use:

```env
DATABASE_URL=postgresql+psycopg2://postgres:123456@localhost:5432/ecommerce
```

## Teste automatico completo

Suba o PostgreSQL pelo Docker Compose:

```bash
docker compose up -d
```

Se for rodar a API localmente, execute:

```bash
uvicorn app.main:app --reload
```

Em outro terminal, execute o teste automatico:

```bash
python tests/teste_automatico_completo.py
```

No Windows com venv:

```bash
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

```bash
.\.venv\Scripts\python.exe tests\teste_automatico_completo.py
```

O script usa `BASE_URL=http://localhost:8000` por padrao e estas configuracoes:

```python
RECRIAR_BASE = False
RECRIAR_PRODUTOS = False
TOTAL_PRODUTOS = 10000
TOTAL_PESSOAS = 10000
TOTAL_PEDIDOS = 10000
TOTAL_EXECUCOES = 100
```

Com `RECRIAR_PRODUTOS=False`, o script consulta os produtos existentes, reutiliza a massa quando ja houver `TOTAL_PRODUTOS` registros e mostra:

```text
Produtos suficientes encontrados.
Pulando carga de produtos.
```

Se a base estiver insuficiente e o endpoint de benchmark `POST /testes/popular-lote` existir, o script usa esse endpoint para preparar a massa rapidamente. Depois disso, os testes continuam executando os endpoints reais da aplicacao para gerar as metricas do TCC.

Endpoints de carga em lote exclusivos para testes/benchmark:

- `POST /testes/produtos/lote?quantidade=10000`
- `POST /testes/pessoas/lote?quantidade=10000`
- `POST /testes/pedidos/lote?quantidade=10000`
- `POST /testes/popular-lote?quantidade_produtos=10000&quantidade_pessoas=10000&quantidade_pedidos=10000&limpar_base=true`

Se o endpoint de lote nao estiver disponivel, o script ainda possui fallback usando `requests.Session`, pool de conexoes e carga paralela controlada com `ThreadPoolExecutor`. O numero de workers pode ser ajustado por `MAX_WORKERS`.

Com `RECRIAR_BASE=False`, o script lista produtos, pessoas e pedidos uma vez, verifica se ja existem registros suficientes e pula a carga inicial quando a base ja tiver pelo menos 10.000 de cada entidade. Se faltar algum total, ele completa somente o necessario usando endpoints reais da API.

Com `RECRIAR_BASE=True`, o script executa uma nova carga usando apenas `POST /produtos`, `POST /pessoas` e `POST /pedidos`. O projeto nao possui endpoint real para remover pedidos, entao essa opcao nao apaga a base antes de popular.

Com `RECRIAR_PRODUTOS=True`, o script cria uma nova massa de `TOTAL_PRODUTOS` sem apagar produtos existentes. Este projeto nao possui uma estrategia segura para limpar somente produtos sem afetar pedidos, entao a recriacao nao usa `DELETE /produtos/{produto_id}` automaticamente.

Os testes aleatorios cobrem:

- `GET /produtos/`
- `POST /produtos/`
- `PUT /produtos/{produto_id}`
- `GET /produtos/{produto_id}`
- `GET /produtos/busca/like`
- `POST /pessoas/`
- `PUT /pessoas/{pessoa_id}`
- `GET /pessoas/{pessoa_id}`
- `GET /pessoas/`
- `POST /pedidos/`
- `PUT /pedidos/{pedido_id}`
- `GET /pedidos/{pedido_id}`
- `GET /pedidos/`

Para alterar as quantidades de registros ou execucoes:

```bash
set TOTAL_PRODUTOS=20000
set TOTAL_PESSOAS=20000
set TOTAL_PEDIDOS=20000
set TOTAL_EXECUCOES=500
set MAX_WORKERS=10
python tests/teste_automatico_completo.py
```

Para forcar nova carga de produtos:

```bash
set RECRIAR_PRODUTOS=true
python tests/teste_automatico_completo.py
```

Para forcar nova carga geral:

```bash
set RECRIAR_BASE=true
python tests/teste_automatico_completo.py
```

Para alterar a quantidade de execucoes:

```bash
set TOTAL_EXECUCOES=500
python tests/teste_automatico_completo.py
```

Para alterar a URL da API:

```bash
set BASE_URL=http://localhost:8000
python tests/teste_automatico_completo.py
```

As metricas continuam sendo salvas pela propria API no padrao atual, dentro da pasta `metricas`, separadas por endpoint.
