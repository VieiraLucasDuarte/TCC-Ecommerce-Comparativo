# Instrucoes de Execucao Local

## 1. Instalar dependencias

No PowerShell, dentro da raiz do projeto:

```powershell
pip install -r requirements.txt
```

## 2. Configurar banco SQL Server local

Antes de executar, confirme que:

- Microsoft SQL Server esta instalado e rodando.
- Existe um banco chamado `Ecommerce`.
- O `ODBC Driver 17 for SQL Server` esta instalado.

Configuracao padrao usada pela API:

```env
DB_SERVER=localhost\SQLEXPRESS
DB_NAME=Ecommerce
DB_USER=
DB_PASSWORD=
```

Para usar usuario e senha do SQL Server, crie um arquivo `.env` na raiz:

```env
DB_SERVER=localhost\SQLEXPRESS
DB_NAME=Ecommerce
DB_USER=sa
DB_PASSWORD=SuaSenhaAqui
```

## 3. Executar a aplicacao

Como o arquivo `main.py` esta na raiz do projeto, use:

```powershell
uvicorn main:app --reload
```

## 4. Acessar a API

- Swagger: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc
- Health Check: http://localhost:8000/health

## 5. Metricas

A cada execucao de endpoint, a API salva um CSV em:

```text
metricas/
```

O nome segue o formato:

```text
metricas_<endpoint>_<datahora>.csv
```
