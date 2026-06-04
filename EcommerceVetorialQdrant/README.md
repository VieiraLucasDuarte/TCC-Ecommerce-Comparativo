# E-commerce Vetorial Qdrant API

API de e-commerce em Python usando FastAPI, Qdrant e embeddings vetoriais com SentenceTransformers.

## 🚀 Funcionalidades

- ✅ CRUD completo de Produtos
- ✅ CRUD completo de Pessoas
- ✅ Criar e gerenciar Pedidos com itens
- ✅ Busca semântica de produtos
- ✅ Validação automática de pessoa e produtos
- ✅ Validação de estoque
- ✅ Cálculo automático de valor total do pedido
- ✅ Baixa de estoque ao criar pedidos
- ✅ Restauração de estoque ao deletar pedidos

## 📋 Pré-requisitos

- Python 3.8+
- Qdrant rodando em `http://localhost:6333`

## 🔧 Instalação

### 1. Clone o repositório

```bash
git clone <seu-repo>
cd EcommerceVetorialQdrant
```

### 2. Crie um ambiente virtual

```bash
python -m venv venv
venv\Scripts\activate  # Windows
# ou
source venv/bin/activate  # Linux/Mac
```

### 3. Instale as dependências

```bash
pip install -r requirements.txt
```

### 4. Inicie o Qdrant

Se você não tem o Qdrant rodando localmente, você pode iniciar com Docker:

```bash
docker run -p 6333:6333 -p 6334:6334 \
  -e QDRANT_HTTP_PORT=6333 \
  qdrant/qdrant:latest
```

## ▶️ Execução

### Subir Qdrant

```bash
docker compose up -d
```

### Rodar API

```bash
uvicorn app.main:app --reload
```

A API estará disponível em `http://localhost:8000`

### Rodar teste automático completo

```bash
python tests/teste_automatico_completo.py
```

No Windows usando a venv do projeto:

```bash
.\.venv\Scripts\python.exe tests\teste_automatico_completo.py
```

O teste completo valida API e Qdrant, popula a base por `POST /testes/popular?quantidade=10000`,
executa os endpoints principais detectados via OpenAPI e salva as métricas no padrão atual em
`metricas/<endpoint>/metricas.xlsx`.

### Documentação Interativa

- Swagger: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## 📚 Arquitetura

```
app/
├── main.py                          # FastAPI app principal
├── database.py                      # Conexão e inicialização Qdrant
├── models/                          # Modelos de dados
│   ├── produto.py
│   ├── pessoa.py
│   ├── pedido.py
│   └── pedido_item.py
├── schemas/                         # Schemas de validação Pydantic
│   ├── produto.py
│   ├── pessoa.py
│   └── pedido.py
├── repositories/                    # Data access layer
│   ├── produto_repository.py
│   ├── pessoa_repository.py
│   └── pedido_repository.py
├── services/                        # Business logic layer
│   ├── produto_service.py
│   ├── pessoa_service.py
│   └── pedido_service.py
└── routes/                          # API endpoints
    ├── produto.py
    ├── pessoa.py
    └── pedido.py

main.py                             # Entry point
```

## 🔗 Endpoints da API

### Produtos

- `POST /produtos` - Criar produto
- `GET /produtos` - Listar todos os produtos
- `GET /produtos/{produto_id}` - Obter produto por ID
- `PUT /produtos/{produto_id}` - Atualizar produto
- `DELETE /produtos/{produto_id}` - Deletar produto
- `GET /produtos/busca/semantica?texto=...` - Busca semântica de produtos

### Pessoas

- `POST /pessoas` - Criar pessoa
- `GET /pessoas` - Listar todas as pessoas
- `GET /pessoas/{pessoa_id}` - Obter pessoa por ID
- `PUT /pessoas/{pessoa_id}` - Atualizar pessoa
- `DELETE /pessoas/{pessoa_id}` - Deletar pessoa

### Pedidos

- `POST /pedidos` - Criar pedido
- `GET /pedidos` - Listar todos os pedidos
- `GET /pedidos/{pedido_id}` - Obter pedido por ID
- `GET /pedidos/pessoa/{pessoa_id}` - Listar pedidos de uma pessoa
- `DELETE /pedidos/{pedido_id}` - Deletar pedido

## 📝 Exemplo de Uso

### 1. Criar Pessoa

```bash
curl -X POST "http://localhost:8000/pessoas" \
  -H "Content-Type: application/json" \
  -d '{"nome": "João Silva"}'
```

### 2. Criar Produtos

```bash
curl -X POST "http://localhost:8000/produtos" \
  -H "Content-Type: application/json" \
  -d '{
    "nome": "Notebook",
    "descricao": "Notebook de alta performance",
    "valor": 3500.00,
    "quantidade": 10
  }'
```

### 3. Buscar Produtos Semanticamente

```bash
curl "http://localhost:8000/produtos/busca/semantica?texto=laptop&limit=5"
```

### 4. Criar Pedido

```bash
curl -X POST "http://localhost:8000/pedidos" \
  -H "Content-Type: application/json" \
  -d '{
    "id_pessoa": "pes_xxxxx",
    "itens": [
      {"id_produto": "prod_xxxxx", "quantidade": 2},
      {"id_produto": "prod_yyyyy", "quantidade": 1}
    ]
  }'
```

## 🗄️ Estrutura dos Dados

### Produto
```json
{
  "id": "prod_xxxxx",
  "nome": "Notebook",
  "descricao": "Notebook de alta performance",
  "valor": 3500.00,
  "quantidade": 10
}
```

### Pessoa
```json
{
  "id": "pes_xxxxx",
  "nome": "João Silva"
}
```

### Pedido
```json
{
  "id": "ped_xxxxx",
  "id_pessoa": "pes_xxxxx",
  "valor": 7000.00,
  "itens": [
    {"id_produto": "prod_xxxxx", "quantidade": 2}
  ]
}
```

## ⚙️ Configuração

### Qdrant
- URL: `http://localhost:6333`
- Collections: `produtos`, `pessoas`, `pedidos`
- Modelo de embedding: `all-MiniLM-L6-v2`
- Tamanho de vetor: 384
- Distância: Cosine

## 🔒 Validações

- ✅ Pessoa deve existir para criar pedido
- ✅ Produto deve existir para criar pedido
- ✅ Estoque suficiente para todos os itens
- ✅ Quantidade deve ser positiva
- ✅ Valor deve ser positivo
- ✅ Nomes devem ser não-vazios

## 📊 Collection Qdrant

### Produtos
```
Embedding: nome + descricao (SentenceTransformers all-MiniLM-L6-v2)
Payload: id, nome, descricao, valor, quantidade
```

### Pessoas
```
Embedding: nome (SentenceTransformers all-MiniLM-L6-v2)
Payload: id, nome
```

### Pedidos
```
Embedding: texto descritivo do pedido (SentenceTransformers all-MiniLM-L6-v2)
Payload: id, id_pessoa, valor, itens
```

## 🐛 Troubleshooting

### Erro: "Qdrant connection failed"
- Certifique-se de que o Qdrant está rodando em `http://localhost:6333`
- Com Docker: `docker ps` para verificar status
- Tente reimiciar o container

### Erro: "Pessoa not found"
- Verifique se o ID da pessoa está correto
- Use GET /pessoas para listar todos

### Erro: "Insufficient stock"
- Verifique a quantidade disponível do produto
- Use GET /produtos/{produto_id} para ver detalhes

## 📄 Licença

MIT

## 👨‍💻 Autor

E-commerce Team

---

**Desenvolvido com ❤️ usando FastAPI e Qdrant**

