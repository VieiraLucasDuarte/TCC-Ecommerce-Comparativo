# 🚀 Quick Start Guide

## 1. Preparar Ambiente

### Windows (PowerShell)
```powershell
# Criar e ativar venv
python -m venv venv
.\venv\Scripts\Activate.ps1

# Instalar dependências
pip install -r requirements.txt
```

### Linux/Mac
```bash
# Criar e ativar venv
python -m venv venv
source venv/bin/activate

# Instalar dependências
pip install -r requirements.txt
```

## 2. Iniciar Qdrant

### Opção A: Docker (Recomendado)
```bash
docker-compose up -d
```

Verificar: http://localhost:6333/dashboard

### Opção B: Docker Direto
```bash
docker run -p 6333:6333 -p 6334:6334 qdrant/qdrant:latest
```

## 3. Executar API

```bash
python main.py
```

Você verá:
```
INFO:     Application startup complete
INFO:     Uvicorn running on http://0.0.0.0:8000
```

## 4. Testar API

### Opção A: Documentação Interativa (Recomendado)
- Abra: http://localhost:8000/docs
- Teste os endpoints direto no Swagger UI

### Opção B: Script de Exemplos
```bash
python example_usage.py
```

### Opção C: cURL
```bash
# Health check
curl http://localhost:8000/health

# Criar produto
curl -X POST "http://localhost:8000/produtos" \
  -H "Content-Type: application/json" \
  -d '{
    "nome": "Notebook",
    "descricao": "Notebook para programação",
    "valor": 3500.00,
    "quantidade": 5
  }'

# Listar produtos
curl http://localhost:8000/produtos

# Busca semântica
curl "http://localhost:8000/produtos/busca/semantica?texto=laptop"
```

## 5. Endpoints Principais

### Produtos
- `POST /produtos` - Criar
- `GET /produtos` - Listar todos
- `GET /produtos/{id}` - Obter um
- `PUT /produtos/{id}` - Atualizar
- `DELETE /produtos/{id}` - Deletar
- `GET /produtos/busca/semantica?texto=...` - **Busca semântica**

### Pessoas
- `POST /pessoas` - Criar
- `GET /pessoas` - Listar todos
- `GET /pessoas/{id}` - Obter um
- `PUT /pessoas/{id}` - Atualizar
- `DELETE /pessoas/{id}` - Deletar

### Pedidos
- `POST /pedidos` - Criar (com validações)
- `GET /pedidos` - Listar todos
- `GET /pedidos/{id}` - Obter um
- `GET /pedidos/pessoa/{pessoa_id}` - Pedidos de uma pessoa
- `DELETE /pedidos/{id}` - Deletar (restaura estoque)

## 6. Exemplo Completo

```bash
# 1. Criar uma pessoa
PESSOA=$(curl -s -X POST "http://localhost:8000/pessoas" \
  -H "Content-Type: application/json" \
  -d '{"nome": "João Silva"}' | jq -r '.id')

echo "Pessoa criada: $PESSOA"

# 2. Criar um produto
PRODUTO=$(curl -s -X POST "http://localhost:8000/produtos" \
  -H "Content-Type: application/json" \
  -d '{
    "nome": "Notebook",
    "descricao": "Alto desempenho",
    "valor": 3500,
    "quantidade": 10
  }' | jq -r '.id')

echo "Produto criado: $PRODUTO"

# 3. Criar pedido
curl -X POST "http://localhost:8000/pedidos" \
  -H "Content-Type: application/json" \
  -d "{
    \"id_pessoa\": \"$PESSOA\",
    \"itens\": [{\"id_produto\": \"$PRODUTO\", \"quantidade\": 2}]
  }"
```

## 7. Estrutura de Resposta

### Sucesso
```json
{
  "id": "prod_xxxxx",
  "nome": "Notebook",
  "descricao": "Notebook para programação",
  "valor": 3500.00,
  "quantidade": 5
}
```

### Erro
```json
{
  "detail": "Produto not found"
}
```

## 8. Troubleshooting

### Erro: Connection refused
```
❌ Certifique-se que Qdrant está rodando:
docker ps | grep qdrant
```

### Erro: ModuleNotFoundError
```
❌ Instale as dependências:
pip install -r requirements.txt
```

### Erro: "Pessoa not found"
```
❌ Verifique o ID correto:
curl http://localhost:8000/pessoas
```

## 9. Logs

Veja logs detalhados na tela do terminal onde rodou `python main.py`

## 10. Parar Serviços

```bash
# Parar API (Ctrl+C no terminal)

# Parar Qdrant
docker-compose down
# ou
docker stop qdrant_ecommerce
```

---

**Pronto! Sua API está rodando! 🎉**

Para documentação completa, veja [README.md](README.md)

