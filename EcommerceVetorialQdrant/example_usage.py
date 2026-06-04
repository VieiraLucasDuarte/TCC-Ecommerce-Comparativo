"""
Exemplo de uso da API de E-commerce Vetorial Qdrant

Certifique-se de que a API está rodando antes de executar este script:
python main.py
"""

import requests
import json
from typing import Dict, Any

BASE_URL = "http://localhost:8000"

# ==================== HELPER FUNCTIONS ====================

def print_response(title: str, response: requests.Response):
    """Print formatted response."""
    print(f"\n{'='*60}")
    print(f"🔹 {title}")
    print(f"{'='*60}")
    print(f"Status: {response.status_code}")
    try:
        print(f"Response: {json.dumps(response.json(), indent=2, ensure_ascii=False)}")
    except:
        print(f"Response: {response.text}")


# ==================== PRODUTOS ====================

def exemplo_produtos():
    """Exemplos de operações com produtos."""
    print("\n\n" + "🛍️ " * 10)
    print("EXEMPLOS DE PRODUTOS")
    print("🛍️ " * 10)

    # 1. Criar produtos
    print("\n1️⃣ Criando produtos...")

    produtos_data = [
        {
            "nome": "Notebook Dell",
            "descricao": "Notebook de alta performance para programação",
            "valor": 3500.00,
            "quantidade": 5
        },
        {
            "nome": "Mouse Logitech",
            "descricao": "Mouse sem fio ergonômico de precisão",
            "valor": 89.90,
            "quantidade": 20
        },
        {
            "nome": "Teclado Mecânico",
            "descricao": "Teclado mecânico RGB com switches Cherry MX",
            "valor": 450.00,
            "quantidade": 10
        },
    ]

    produtos_ids = []
    for produto in produtos_data:
        response = requests.post(f"{BASE_URL}/produtos", json=produto)
        print_response(f"Produto criado: {produto['nome']}", response)
        if response.status_code == 201:
            produtos_ids.append(response.json()['id'])

    # 2. Listar todos os produtos
    print("\n2️⃣ Listando todos os produtos...")
    response = requests.get(f"{BASE_URL}/produtos")
    print_response("Todos os produtos", response)

    # 3. Obter um produto específico
    if produtos_ids:
        print(f"\n3️⃣ Obtendo produto específico...")
        response = requests.get(f"{BASE_URL}/produtos/{produtos_ids[0]}")
        print_response(f"Produto: {produtos_ids[0]}", response)

    # 4. Busca semântica
    print(f"\n4️⃣ Busca semântica de produtos...")
    response = requests.get(f"{BASE_URL}/produtos/busca/semantica",
                           params={"texto": "laptop computador", "limit": 5})
    print_response("Busca semântica: 'laptop computador'", response)

    response = requests.get(f"{BASE_URL}/produtos/busca/semantica",
                           params={"texto": "periféricos teclado mouse", "limit": 5})
    print_response("Busca semântica: 'periféricos teclado mouse'", response)

    # 5. Atualizar produto
    if produtos_ids:
        print(f"\n5️⃣ Atualizando produto...")
        update_data = {"valor": 3800.00, "quantidade": 4}
        response = requests.put(f"{BASE_URL}/produtos/{produtos_ids[0]}", json=update_data)
        print_response(f"Produto atualizado: {produtos_ids[0]}", response)

    return produtos_ids


# ==================== PESSOAS ====================

def exemplo_pessoas():
    """Exemplos de operações com pessoas."""
    print("\n\n" + "👥 " * 10)
    print("EXEMPLOS DE PESSOAS")
    print("👥 " * 10)

    # 1. Criar pessoas
    print("\n1️⃣ Criando pessoas...")

    pessoas_data = [
        {"nome": "João Silva"},
        {"nome": "Maria Santos"},
        {"nome": "Carlos Oliveira"},
    ]

    pessoas_ids = []
    for pessoa in pessoas_data:
        response = requests.post(f"{BASE_URL}/pessoas", json=pessoa)
        print_response(f"Pessoa criada: {pessoa['nome']}", response)
        if response.status_code == 201:
            pessoas_ids.append(response.json()['id'])

    # 2. Listar todas as pessoas
    print("\n2️⃣ Listando todas as pessoas...")
    response = requests.get(f"{BASE_URL}/pessoas")
    print_response("Todas as pessoas", response)

    # 3. Obter uma pessoa específica
    if pessoas_ids:
        print(f"\n3️⃣ Obtendo pessoa específica...")
        response = requests.get(f"{BASE_URL}/pessoas/{pessoas_ids[0]}")
        print_response(f"Pessoa: {pessoas_ids[0]}", response)

    # 4. Atualizar pessoa
    if pessoas_ids:
        print(f"\n4️⃣ Atualizando pessoa...")
        update_data = {"nome": "João Silva Santos"}
        response = requests.put(f"{BASE_URL}/pessoas/{pessoas_ids[0]}", json=update_data)
        print_response(f"Pessoa atualizada: {pessoas_ids[0]}", response)

    return pessoas_ids


# ==================== PEDIDOS ====================

def exemplo_pedidos(pessoas_ids: list, produtos_ids: list):
    """Exemplos de operações com pedidos."""
    print("\n\n" + "📦 " * 10)
    print("EXEMPLOS DE PEDIDOS")
    print("📦 " * 10)

    if not pessoas_ids or not produtos_ids:
        print("❌ Precisa de pessoas e produtos para criar pedidos!")
        return

    # 1. Criar pedido
    print("\n1️⃣ Criando pedido...")

    pedido_data = {
        "id_pessoa": pessoas_ids[0],
        "itens": [
            {"id_produto": produtos_ids[0], "quantidade": 1},
            {"id_produto": produtos_ids[1], "quantidade": 2},
        ]
    }

    response = requests.post(f"{BASE_URL}/pedidos", json=pedido_data)
    print_response("Pedido criado", response)

    pedido_id = None
    if response.status_code == 201:
        pedido_id = response.json()['id']

    # 2. Listar todos os pedidos
    print("\n2️⃣ Listando todos os pedidos...")
    response = requests.get(f"{BASE_URL}/pedidos")
    print_response("Todos os pedidos", response)

    # 3. Obter pedido específico
    if pedido_id:
        print(f"\n3️⃣ Obtendo pedido específico...")
        response = requests.get(f"{BASE_URL}/pedidos/{pedido_id}")
        print_response(f"Pedido: {pedido_id}", response)

    # 4. Listar pedidos de uma pessoa
    print(f"\n4️⃣ Listando pedidos de uma pessoa...")
    response = requests.get(f"{BASE_URL}/pedidos/pessoa/{pessoas_ids[0]}")
    print_response(f"Pedidos da pessoa: {pessoas_ids[0]}", response)

    # 5. Criar mais um pedido
    print("\n5️⃣ Criando outro pedido...")
    pedido_data2 = {
        "id_pessoa": pessoas_ids[1] if len(pessoas_ids) > 1 else pessoas_ids[0],
        "itens": [
            {"id_produto": produtos_ids[2], "quantidade": 3},
        ]
    }

    response = requests.post(f"{BASE_URL}/pedidos", json=pedido_data2)
    print_response("Segundo pedido criado", response)


# ==================== HEALTH CHECK ====================

def health_check():
    """Verificar saúde da API."""
    print("\n" + "=" * 60)
    print("🏥 VERIFICANDO SAÚDE DA API")
    print("=" * 60)

    try:
        response = requests.get(f"{BASE_URL}/health")
        print_response("Health Check", response)
        return True
    except Exception as e:
        print(f"❌ Erro ao conectar com a API: {e}")
        print("❌ Certifique-se de que a API está rodando: python main.py")
        return False


# ==================== MAIN ====================

def main():
    """Execute all examples."""
    print("\n")
    print("╔" + "=" * 58 + "╗")
    print("║" + " " * 58 + "║")
    print("║" + "  E-commerce Vetorial Qdrant API - Exemplos de Uso".center(58) + "║")
    print("║" + " " * 58 + "║")
    print("╚" + "=" * 58 + "╝")

    # Health check
    if not health_check():
        return

    try:
        # Run examples
        produtos_ids = exemplo_produtos()
        pessoas_ids = exemplo_pessoas()
        exemplo_pedidos(pessoas_ids, produtos_ids)

        print("\n" + "✅" * 20)
        print("EXEMPLOS EXECUTADOS COM SUCESSO!")
        print("✅" * 20)
        print("\n📖 Documentação interativa disponível em: http://localhost:8000/docs")

    except Exception as e:
        print(f"\n❌ Erro durante execução: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()

