# 🛠️ Guia de Configuração - SQL Server Local

## Problema
Quando você tenta executar a API, pode receber erro: 
```
Erro: [08001] O servidor não foi encontrado ou não está acessível
```

## Solução - Passo a Passo

### 1️⃣ Instalar SQL Server (se não tiver)

Baixe em: https://www.microsoft.com/en-us/sql-server/sql-server-express

Escolha:
- **SQL Server Express 2022** (gratuito)
- Durante a instalação:
  - Deixe o nome padrão: `SQLEXPRESS`
  - Escolha "Autenticação Windows"

### 2️⃣ Instalar SQL Server Management Studio (SSMS) - OBRIGATÓRIO

Baixe em: https://learn.microsoft.com/en-us/sql/ssms/download-sql-server-management-studio-ssms

Isso permite você ver/gerenciar o bancos de dados.

### 3️⃣ Criar o Banco "Ecommerce"

1. Abra **SQL Server Management Studio (SSMS)**
2. Conecte ao servidor (normalmente `localhost\SQLEXPRESS`)
3. Clique com botão direito em "Databases"
4. Selecione "New Database"
5. Nome: `Ecommerce`
6. Clique OK

### 4️⃣ Saber o Nome Correto do Servidor

No SSMS, o nome do seu servidor aparece na barra acima das pastas (ex: `COMPUTADOR\SQLEXPRESS`)

### 5️⃣ Configurar a Conexão na API

Se o SQL Server está instalado com nome padrão, a API deve conectar automaticamente.

Se não funcionar, edite as variáveis de ambiente:

#### Opção A - Editar .env (mais simples)
Crie um arquivo `.env` na raiz do projeto:

```
DB_SERVER=localhost\SQLEXPRESS
DB_NAME=Ecommerce
DB_USER=
DB_PASSWORD=
```

#### Opção B - Autenticação SQL Server (usuário + senha)
Se usou autenticação SQL durante instalação:

```
DB_SERVER=localhost\SQLEXPRESS
DB_NAME=Ecommerce
DB_USER=sa
DB_PASSWORD=SuaSenhaAqui
```

#### Opção C - Instância Diferente
Se instalou com nome personalizado:

```
DB_SERVER=COMPUTADOR\NOMEDAQ_INSTANCIA
DB_NAME=Ecommerce
```

### 🧪 Testar a Conexão

Execute:
```powershell
cd C:\Users\Lucas\PycharmProjects\SQLEcommerce
python main.py
```

Você deve ver:
```
✅ Conexão com banco de dados estabelecida com sucesso!
✅ Tabelas criadas/verificadas com sucesso!
🚀 Iniciando servidor...
```

### 📺 Acessar a API

- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc
- **API Root**: http://localhost:8000/

### 🆘 Ainda não funciona?

Execute no PowerShell:
```powershell
(Get-Service -Name MSSQL\$SQLEXPRESS).Status
```

Se retornar `Stopped`, o SQL Server não está rodando. 

Inicie com:
```powershell
Start-Service -Name MSSQL\$SQLEXPRESS
```

---

## Próximas Etapas

Após conectar com sucesso ao banco, o projeto está pronto para:
- ✅ Criar endpoints de CRUD
- ✅ Testar na API docs


