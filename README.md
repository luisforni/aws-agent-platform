# aws-agent-platform

Sistema multi-agente de inteligencia bancaria construido con LangGraph, AWS Lambda y API Gateway. Procesa consultas de saldo, historial de transacciones y detección de fraude en tiempo real usando una arquitectura supervisor-worker sobre infraestructura serverless.

## Stack tecnológico

| Capa | Tecnología |
|---|---|
| Orquestación de agentes | LangGraph |
| LLM | OpenAI GPT-4o / Anthropic Claude / Groq / Ollama |
| Runtime | AWS Lambda (Python 3.12) |
| API | AWS API Gateway (HTTP API) |
| Base de datos | Amazon DynamoDB |
| Alertas | Amazon SNS |
| Auditoría | Amazon S3 |
| Infraestructura como código | AWS SAM |
| Desarrollo local | LocalStack + Docker |
| Testing | pytest + moto + pytest-asyncio |
| CI/CD | GitHub Actions |
| Linting | ruff + mypy |
| Demo | Streamlit |

---

## Requisitos previos

- Python 3.12+
- Docker (para LocalStack)
- Una API key de alguno de los providers soportados

---

## Instalación

```bash
git clone https://github.com/luisforni/aws-agent-platform.git
cd aws-agent-platform

python3 -m venv .venv
source .venv/bin/activate

pip install -r requirements/dev.txt
```

---

## Configuración

```bash
cp .env.example .env
```

Editar `.env` y configurar el provider deseado:

**Groq (gratis, recomendado para empezar)**
```env
LLM_PROVIDER=groq
GROQ_API_KEY=gsk_...
```

**OpenAI**
```env
LLM_PROVIDER=openai
OPENAI_API_KEY=sk-...
```

**Anthropic**
```env
LLM_PROVIDER=anthropic
ANTHROPIC_API_KEY=sk-ant-...
```

**Ollama (local, sin API key)**
```env
LLM_PROVIDER=ollama
OLLAMA_BASE_URL=http://localhost:11434
```

Para Ollama, primero instalar el modelo:
```bash
ollama pull llama3.2
```

---

## Ejecución local

### 1. Levantar LocalStack con datos de prueba

```bash
make local-up
```

Esto levanta LocalStack (emulador de AWS), crea las tablas DynamoDB y carga cuentas y transacciones de prueba.

### 2. Interfaz web (Streamlit)

```bash
make demo
```

Abre `http://localhost:8501` con una interfaz de chat donde se puede:
- Seleccionar el provider LLM desde el sidebar
- Cambiar de cuenta bancaria
- Usar preguntas rápidas predefinidas
- Ver qué agente procesó cada consulta y en cuánto tiempo

### 3. CLI (terminal)

```bash
python scripts/run_local.py --account ACC001TEST --query "¿Cuál es mi saldo?"
```

```bash
python scripts/run_local.py --account ACC001TEST --query "Mostrá mis últimas transacciones"
```

```bash
python scripts/run_local.py --account ACC001TEST --query "¿Hay actividad sospechosa en mi cuenta?"
```

---

## Comandos Make

```bash
make install          # instala dependencias base
make install-dev      # instala dependencias de desarrollo (incluye Streamlit)
make install-test     # instala dependencias de testing

make demo             # lanza la app Streamlit en http://localhost:8501
make run-local        # ejecuta el agente por CLI (una sola consulta)

make local-up         # levanta LocalStack + carga datos de prueba
make local-down       # detiene LocalStack
make seed             # recarga los datos de prueba sin reiniciar LocalStack

make test             # corre toda la suite de tests
make test-unit        # solo tests unitarios
make test-integration # solo tests de integración
make test-e2e         # solo tests end-to-end
make coverage         # reporte de cobertura con HTML

make lint             # verifica estilo con ruff
make format           # formatea con ruff
make type-check       # verifica tipos con mypy
make check            # lint + type-check juntos

make sam-build        # compila la función Lambda con SAM
make sam-local        # corre la API localmente con SAM
make sam-deploy       # despliega en AWS (requiere credenciales reales)

make clean            # elimina caché, cobertura y archivos temporales
```

---

## Tests

### Correr toda la suite

```bash
make test
```

### Por nivel

```bash
make test-unit        # 29 tests — mockean LLM y servicios AWS
make test-integration # 14 tests — grafo completo + DynamoDB con moto
make test-e2e         # 13 tests — Lambda handler de extremo a extremo
```

### Reporte de cobertura

```bash
make coverage
```

Genera un reporte en `htmlcov/index.html`.

### Estructura de tests

```
tests/
├── conftest.py              fixtures compartidos (cuentas, transacciones, mocks de LLM)
├── unit/
│   ├── test_supervisor.py   routing de intents, errores del LLM
│   ├── test_balance_agent.py
│   ├── test_transaction_agent.py
│   ├── test_fraud_agent.py  publicación SNS, threshold de riesgo
│   └── test_llm_factory.py  factory para los 4 providers
├── integration/
│   ├── test_graph_flow.py   flujo completo del grafo LangGraph
│   └── test_tools.py        herramientas contra DynamoDB (moto)
└── e2e/
    └── test_api.py          handler Lambda, validaciones HTTP
```

---

## Cuentas de prueba

| Account ID | Titular | Tipo | Saldo |
|---|---|---|---|
| `ACC001TEST` | Juan Pérez | Checking | $125,000.50 ARS |
| `ACC002TEST` | María González | Savings | $45,200.00 ARS |
| `ACC003TEST` | Carlos López | Checking | $8,750.25 ARS |

La cuenta `ACC001TEST` tiene una transacción de $75,500 que activa la detección de fraude.

---

## Preguntas de prueba

### Consultas de saldo

```
¿Cuál es mi saldo actual?
¿Cuánto tengo disponible en mi cuenta?
What is my current balance?
Show me my account information
Necesito saber mi saldo
¿Mi cuenta es de ahorro o corriente?
```

### Historial de transacciones

```
Mostrá mis últimos movimientos
¿Cuánto gasté este mes?
¿Cuáles son mis últimas transacciones?
Show me my transaction history
¿Cuánto deposité en los últimos 30 días?
¿En qué comercios gasté más?
Dame un resumen de mis gastos
What did I spend last month?
¿Tuve algún débito mayor a $5000?
Quiero ver mis movimientos de los últimos 30 días
```

### Detección de fraude

```
¿Hay actividad sospechosa en mi cuenta?
¿Detectaron algún fraude?
Are there any fraud alerts on my account?
¿Mi cuenta está comprometida?
Creo que me robaron la tarjeta, ¿ves algo raro?
¿Hubo transacciones inusuales?
Check for suspicious activity
¿Hay alertas de seguridad?
¿Mis últimas transacciones son normales?
Reportá si hay operaciones fraudulentas
```

### Preguntas mixtas (el Supervisor decide el agente)

```
Quiero saber mi saldo y si hay fraude
Tell me everything about my account
¿Estoy en rojo? ¿Cuánto gasté?
Is my account safe? What's my balance?
```

---

## API REST

La Lambda expone un endpoint POST `/agent`:

```bash
curl -X POST http://localhost:3000/agent \
  -H "Content-Type: application/json" \
  -d '{
    "query": "¿Cuál es mi saldo?",
    "account_id": "ACC001TEST"
  }'
```

**Request**

```json
{
  "query": "¿Cuál es mi saldo?",
  "account_id": "ACC001TEST",
  "session_id": "opcional-uuid"
}
```

**Response**

```json
{
  "session_id": "uuid",
  "intent": "balance",
  "answer": "Tu saldo actual es $125,000.50 ARS en tu cuenta corriente.",
  "agent_used": "balance_agent",
  "execution_time_ms": 843
}
```

---

## Despliegue en AWS

Requiere credenciales AWS reales configuradas y SAM CLI instalado.

```bash
sam build
sam deploy --guided
```

El stack crea automáticamente: Lambda, API Gateway, DynamoDB (2 tablas), SNS Topic, S3 Bucket, CloudWatch Logs y todos los roles IAM necesarios.

---

## Variables de entorno

| Variable | Descripción | Default |
|---|---|---|
| `LLM_PROVIDER` | Provider LLM: `openai`, `anthropic`, `groq`, `ollama` | `openai` |
| `LLM_MODEL` | Modelo a usar (vacío = default del provider) | `` |
| `LLM_TEMPERATURE` | Temperatura del LLM | `0.0` |
| `OPENAI_API_KEY` | API key de OpenAI | |
| `ANTHROPIC_API_KEY` | API key de Anthropic | |
| `GROQ_API_KEY` | API key de Groq | |
| `OLLAMA_BASE_URL` | URL de Ollama local | `http://localhost:11434` |
| `AWS_REGION` | Región AWS | `us-east-1` |
| `LOCALSTACK_ENDPOINT` | Endpoint de LocalStack | `http://localhost:4566` |
| `ACCOUNTS_TABLE` | Nombre de la tabla DynamoDB de cuentas | `banking-accounts` |
| `TRANSACTIONS_TABLE` | Nombre de la tabla DynamoDB de transacciones | `banking-transactions` |
| `FRAUD_ALERTS_TOPIC_ARN` | ARN del topic SNS de alertas | |
| `AUDIT_LOGS_BUCKET` | Bucket S3 para logs de auditoría | `banking-audit-logs` |
| `ENVIRONMENT` | Entorno: `local`, `staging`, `production` | `local` |
