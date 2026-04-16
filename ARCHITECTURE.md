# Arquitectura del sistema

## Visión general

`aws-agent-platform` es un sistema multi-agente serverless para el dominio bancario. Cuando un usuario hace una pregunta, el sistema la clasifica automáticamente y la deriva al agente especializado correcto: consulta de saldo, historial de transacciones o detección de fraude.

El sistema combina cuatro tecnologías centrales:

- **LangGraph** para orquestación de agentes con estado compartido
- **AWS Lambda + API Gateway** como runtime serverless
- **Amazon DynamoDB / SNS / S3** como capa de datos y eventos
- **pytest + moto + GitHub Actions** para testing y CI/CD

---

## Flujo completo de una consulta

```
Usuario
  │
  ▼
POST /agent  ←─ API Gateway (HTTP API)
  │
  ▼
Lambda: api_handler.lambda_handler()
  │  valida request con Pydantic
  │  construye AgentState inicial
  │
  ▼
LangGraph: graph.invoke(state)
  │
  ▼
[supervisor_node]  ←─ LLM clasifica el intent
  │
  ├─── intent=balance      ──▶ [balance_node]      ──▶ DynamoDB → respuesta
  ├─── intent=transactions ──▶ [transaction_node]  ──▶ DynamoDB → respuesta
  └─── intent=fraud_alert  ──▶ [fraud_node]        ──▶ DynamoDB + SNS → respuesta
                                      │
                                      ▼
                               [responder_node]
                                      │
                                      ▼
                                    END
  │
  ▼
Lambda: escribe log en S3
  │
  ▼
HTTP 200 { session_id, intent, answer, agent_used, execution_time_ms }
```

---

## Capas del sistema

### Capa de entrada — `src/handlers/`

**`api_handler.py`**

Punto de entrada de la Lambda. AWS API Gateway invoca `lambda_handler(event, context)` con cada request HTTP.

- `lambda_handler()`: recibe el evento de API Gateway, parsea el body JSON, valida el request con Pydantic (`AgentRequest`), construye el estado inicial del grafo (`AgentState`), invoca el grafo compilado y retorna la respuesta HTTP formateada.
- `_parse_body()`: extrae y deserializa el body del evento (puede venir como string o dict dependiendo del integration type de API Gateway).
- `_write_audit_log()`: persiste cada invocación en S3 con path `audit/YYYY/MM/DD/{session_id}.json`. Los fallos de escritura son silenciosos para no afectar la respuesta al usuario.
- `_response()`: formatea la respuesta con `statusCode`, `Content-Type` y body JSON. Retorna 400 para errores de validación, 500 para errores internos.

---

### Capa de orquestación — `src/graph/`

Esta capa implementa el grafo de agentes usando **LangGraph**, una extensión de LangChain que modela flujos como grafos dirigidos con estado compartido.

**`state.py` — `AgentState`**

`TypedDict` que define el estado compartido entre todos los nodos del grafo. LangGraph pasa este estado a cada nodo y acumula los cambios parciales que cada nodo retorna.

Campos principales:
- `messages`: lista de mensajes del historial de conversación. Usa el reducer `add_messages` de LangGraph, que concatena en lugar de reemplazar.
- `query` / `account_id` / `session_id`: contexto del request original.
- `intent`: clasificación del supervisor (`balance`, `transactions`, `fraud_alert`, `unknown`).
- `next_agent`: agente elegido por el supervisor.
- `balance_result` / `transaction_result` / `fraud_result`: resultados poblados por los agentes worker.
- `final_answer`: respuesta en lenguaje natural lista para enviar al usuario.
- `error` / `retry_count`: control de errores y reintentos.

**`edges.py` — lógica de routing condicional**

Define las funciones que LangGraph usa para decidir qué nodo ejecutar a continuación.

- `route_after_supervisor()`: lee `state["next_agent"]` e `state["intent"]` y retorna el nombre del nodo worker correspondiente. Si hay error, deriva al `error_handler`.
- `route_after_worker()`: si el worker falló y no se alcanzó el máximo de reintentos (`MAX_RETRIES = 2`), vuelve al supervisor. Si el máximo fue alcanzado o no hay error, va al `responder`.

**`builder.py` — ensamblado del grafo**

- `build_graph()`: registra todos los nodos en un `StateGraph`, define las aristas condicionales usando `add_conditional_edges()` y compila el grafo con `.compile()`. El grafo compilado es un objeto reutilizable entre invocaciones.
- `_responder_node()`: nodo terminal que simplemente retorna `final_answer` del estado.
- `_error_handler_node()`: nodo de degradación graceful que genera un mensaje de error amigable y limpia el campo `error` para que el grafo pueda terminar limpiamente.
- `graph` (variable de módulo): instancia compilada reutilizada en Lambda warm starts, evitando el costo de recompilar el grafo en cada invocación.

Topología del grafo:

```
[supervisor]
     │ route_after_supervisor()
     ├──▶ [balance_agent]
     ├──▶ [transaction_agent]
     ├──▶ [fraud_agent]
     └──▶ [error_handler] ──▶ END
              │ route_after_worker()
              ├──▶ [responder] ──▶ END
              └──▶ [supervisor] (retry)
```

---

### Capa de agentes — `src/agents/`

Cada agente es una función pura `(state: AgentState) -> dict` que retorna una actualización parcial del estado.

**`supervisor.py` — SupervisorAgent**

Primer nodo del grafo. Su única responsabilidad es clasificar el intent del usuario y elegir el agente correcto.

- `supervisor_node()`: invoca el LLM con un system prompt estructurado que le indica responder exclusivamente con JSON `{"intent": "...", "next_agent": "..."}`. Parsea la respuesta y pobla `state["intent"]` y `state["next_agent"]`. Si el LLM falla o retorna JSON inválido, escribe en `state["error"]` y incrementa `retry_count`.
- `_SYSTEM_PROMPT`: prompt que define los tres agentes disponibles y fuerza el formato de respuesta JSON. La temperatura del LLM es 0.0 para máxima determinismo en el routing.
- `_build_llm()`: delega a `get_llm()` de la factory para obtener el cliente LLM configurado.

**`balance_agent.py` — BalanceAgent**

Worker especializado en consultas de saldo y datos de cuenta.

- `balance_node()`: consulta DynamoDB a través de `DynamoDBService.get_account()`, construye un dict con los datos de la cuenta, invoca el LLM con esos datos para generar una respuesta en lenguaje natural, y retorna `balance_result` y `final_answer` al estado.

**`transaction_agent.py` — TransactionAgent**

Worker especializado en historial y análisis de transacciones.

- `transaction_node()`: obtiene las transacciones de los últimos 30 días con `DynamoDBService.get_transactions()`, calcula totales de débitos y créditos, construye un resumen con los últimos 10 movimientos, e invoca el LLM para generar la respuesta contextualizada.

**`fraud_agent.py` — FraudAgent**

Worker especializado en detección de patrones fraudulentos.

- `fraud_node()`: obtiene transacciones de los últimos 90 días (ventana más amplia para detección), invoca `analyze_fraud_patterns()` de la capa de tools, publica una alerta en SNS si `risk_score >= 0.6`, y genera la respuesta con el LLM. Los fallos de SNS son silenciosos.
- `RISK_SCORE_ALERT_THRESHOLD = 0.6`: umbral de riesgo a partir del cual se publica la alerta.

---

### Factory de LLM — `src/core/llm_factory.py`

Abstracción que desacopla los agentes del provider LLM específico. Todos los agentes llaman a `get_llm()` sin conocer el provider.

- `get_llm()`: lee `settings.llm_provider` y retorna la instancia del cliente LLM correspondiente (`ChatOpenAI`, `ChatAnthropic`, `ChatGroq` o `ChatOllama`). Todos implementan la interfaz `BaseChatModel` de LangChain, lo que garantiza compatibilidad con el resto del código.

Providers soportados:

| Provider | Clase LangChain | Modelos típicos |
|---|---|---|
| `openai` | `ChatOpenAI` | gpt-4o, gpt-4o-mini |
| `anthropic` | `ChatAnthropic` | claude-sonnet-4-6, claude-opus-4-6 |
| `groq` | `ChatGroq` | llama-3.3-70b-versatile, mixtral-8x7b |
| `ollama` | `ChatOllama` | llama3.2, mistral (local) |

---

### Capa de herramientas — `src/tools/`

Funciones puras de dominio que no dependen del estado del grafo.

**`account_tools.py`**
- `get_balance()`: obtiene el saldo de una cuenta y lo retorna como dict serializable.
- `get_account_info()`: retorna el objeto `Account` completo.

**`transaction_tools.py`**
- `get_transactions()`: wrapper sobre `DynamoDBService.get_transactions()`.
- `get_summary()`: calcula totales de débitos, créditos y top 5 comercios por gasto en un período dado.

**`fraud_tools.py`**
- `analyze_fraud_patterns()`: función principal de detección. Corre los tres detectores en secuencia y calcula el `risk_score` acumulado.
- `_detect_large_transactions()`: marca como sospechosas las transacciones de débito mayores a $50,000. Severidad `HIGH` si hay 1-2, `CRITICAL` si hay más de 2.
- `_detect_high_frequency()`: detecta más de 10 transacciones en las últimas 24 horas. Severidad `MEDIUM`.
- `_detect_duplicates()`: busca pares de transacciones con el mismo monto, mismo comercio y menos de 5 minutos de diferencia. Severidad `HIGH`.
- `_calculate_risk_score()`: suma los pesos de severidad de todas las alertas y los limita a 1.0. Pesos: LOW=0.1, MEDIUM=0.3, HIGH=0.6, CRITICAL=1.0.

---

### Capa de servicios AWS — `src/services/`

Abstracciones sobre los SDKs de AWS. Todos los servicios usan `settings.aws_endpoint_url` que retorna el endpoint de LocalStack en entorno local y `None` en producción (boto3 usa la URL real de AWS).

**`dynamodb_service.py` — `DynamoDBService`**
- `get_account()`: hace `get_item` en la tabla de cuentas. Lanza `AccountNotFoundError` si no existe el item.
- `get_transactions()`: hace `query` con `KeyConditionExpression` filtrando por `account_id` y `timestamp >= now - days`. Retorna lista de objetos `Transaction`.
- `put_account()` / `put_transaction()`: escritura usada por los scripts de seed y tests.

**`sns_service.py` — `SNSService`**
- `publish_fraud_alert()`: publica el `FraudAlert` en el topic SNS con `MessageAttributes` para severidad y patrón, permitiendo que suscriptores filtren por tipo de alerta.

**`s3_service.py` — `S3Service`**
- `log_agent_invocation()`: escribe un JSON de auditoría en S3 con path `audit/YYYY/MM/DD/{session_id}.json`. Incluye query, respuesta, intent, agente y tiempo de ejecución.

---

### Configuración y modelos — `src/core/`

**`config.py` — `Settings`**

Usa `pydantic-settings` para cargar configuración desde variables de entorno y archivo `.env`. Es un singleton (`settings = Settings()`) importado en todos los módulos que necesitan configuración.

- `resolved_model`: property que retorna el modelo configurado o el default del provider si `llm_model` está vacío.
- `aws_endpoint_url`: property que retorna el endpoint de LocalStack solo cuando `environment == "local"` y `localstack_endpoint` no está vacío.
- `is_local`: property booleana para simplificar condiciones de entorno.

**`models.py`**

Schemas Pydantic que definen el contrato del sistema:
- `AgentRequest`: validación del request HTTP. `account_id` debe cumplir el patrón `^[A-Z0-9]{8,20}$`.
- `AgentResponse`: respuesta al cliente con intent, respuesta, agente usado y tiempo.
- `Account`, `Transaction`, `FraudAlert`: modelos de dominio bancario.
- `IntentType`, `TransactionType`, `FraudSeverity`, `AgentName`: enums con `StrEnum` para serialización directa a string.

**`exceptions.py`**

Jerarquía de excepciones tipadas que permite capturar errores específicos en los agentes:
- `AgentPlatformError`: base.
- `AccountNotFoundError`, `InsufficientDataError`: dominio bancario.
- `AgentRoutingError`, `AgentExecutionError`, `MaxRetriesExceededError`: capa de agentes.
- `DynamoDBError`, `SNSError`, `S3Error`: infraestructura AWS.
- `FraudDetectedError`: evento de negocio.

---

## Infraestructura serverless — `template.yaml`

Define toda la infraestructura AWS como código usando **AWS SAM** (Serverless Application Model), una extensión de CloudFormation.

**Recursos**

- `AgentFunction`: función Lambda Python 3.12, 512MB RAM, 60s timeout. Las políticas IAM son granulares: solo puede leer las tablas DynamoDB específicas, publicar en el topic SNS y escribir en el bucket S3.
- `BankingHttpApi`: API Gateway HTTP API (más barata que REST API) con CORS configurado.
- `AccountsTable` / `TransactionsTable`: tablas DynamoDB con `PAY_PER_REQUEST` (sin capacidad provisionada), Point-in-Time Recovery habilitado y TTL en transacciones.
- `FraudAlertsTopic`: topic SNS con `MessageAttributes` para filtrado por suscriptores.
- `AuditLogsBucket`: bucket S3 privado, versionado, con lifecycle que archiva a `STANDARD_IA` a los 90 días y a `GLACIER` al año.
- `AgentFunctionLogGroup`: CloudWatch Logs con retención de 30 días.

**Cold starts y warm starts**

La Lambda compila el grafo LangGraph una sola vez cuando el módulo es cargado (`graph = build_graph()` en `builder.py`). Las invocaciones en warm start reutilizan este objeto compilado, reduciendo la latencia de ~800ms a ~100ms.

Para workloads de producción con cold starts inaceptables se puede usar `ProvisionedConcurrency` en el SAM template.

---

## Testing — `tests/`

La suite tiene tres niveles independientes con distintos grados de aislamiento.

### Tests unitarios — `tests/unit/`

Aislamiento total. El LLM y todos los servicios AWS son mocks. Se testea la lógica de cada nodo de forma determinística.

- `test_supervisor.py`: verifica que el supervisor routea correctamente los tres intents, maneja JSON inválido del LLM, propaga errores y acumula `retry_count`.
- `test_balance_agent.py`: verifica respuesta correcta, `AccountNotFoundError`, excepción genérica y el append de mensajes al estado.
- `test_transaction_agent.py`: verifica el período de 30 días, lista vacía y errores.
- `test_fraud_agent.py`: verifica la publicación SNS cuando `risk_score >= threshold`, que no publica cuando está por debajo, y que un fallo de SNS no propaga el error.
- `test_llm_factory.py`: verifica que cada provider instancia la clase LangChain correcta con los parámetros esperados.

Herramienta: `unittest.mock.patch` + `MagicMock`.

### Tests de integración — `tests/integration/`

Aislamiento parcial. El LLM sigue siendo mock pero DynamoDB es real (emulado por moto).

- `test_graph_flow.py`: ensambla el grafo completo con `build_graph()` y verifica que cada intent llega al agente correcto, que el estado final tiene `final_answer` y que los errores del supervisor terminan en una respuesta de error graceful.
- `test_tools.py`: testea las funciones de `src/tools/` contra una instancia real de DynamoDB emulada por `moto`. Verifica `get_balance`, `get_account_info`, `get_transactions`, `get_summary` y los tres detectores de fraude.

Herramienta: `moto` con el decorator `@mock_aws`.

### Tests end-to-end — `tests/e2e/`

Testea el handler Lambda completo como caja negra HTTP.

- `test_api.py`: verifica HTTP 200 para los tres intents, generación y preservación de `session_id`, HTTP 400 para body inválido / account_id con formato incorrecto / query vacía, HTTP 500 en crash del grafo, presencia de `execution_time_ms`, header `Content-Type`, y que un fallo de S3 no afecta la respuesta.

### Fixtures compartidas — `tests/conftest.py`

- `override_env`: fixture `autouse` que inyecta variables de entorno de prueba antes de cada test.
- `sample_account`, `sample_transactions`, `large_transaction`, `sample_fraud_alert`: datos de dominio reutilizables.
- `mock_llm_supervisor/balance/transaction/fraud`: patches de `get_llm()` en cada módulo de agente.
- `dynamodb_tables`, `sns_topic`, `s3_bucket`: infraestructura AWS emulada con `moto`.

---

## CI/CD — `.github/workflows/`

### `ci.yml` — Pipeline de integración continua

Se ejecuta en cada push a `main` y en cada Pull Request.

1. **Lint**: `ruff check` + `ruff format --check`
2. **Tests**: unit → integration → e2e en Python 3.12
3. **Coverage**: genera reporte XML y lo sube a Codecov. Falla si la cobertura cae por debajo del 80%.

### `deploy.yml` — Pipeline de despliegue

Se ejecuta en push a `main` (deploy automático a staging) o manualmente con selección de entorno.

1. Configura credenciales AWS usando **OIDC con IAM Role** (sin access keys en secrets).
2. Corre tests unitarios e integración antes de deployar.
3. Ejecuta `sam build` + `sam deploy` con los parámetros del entorno.
4. Imprime el endpoint de API Gateway al finalizar.

---

## Desarrollo local con LocalStack

**LocalStack** emula los servicios AWS en un contenedor Docker local. El sistema se conecta a él automáticamente cuando `ENVIRONMENT=local` y `LOCALSTACK_ENDPOINT` está configurado.

```
docker compose up -d        # levanta LocalStack en puerto 4566
python scripts/seed_dynamodb.py  # crea tablas y carga datos
streamlit run app.py        # levanta la app de demo
```

Los servicios emulados: DynamoDB, SNS, S3, CloudWatch Logs.

La URL `http://localhost:4566` es interceptada por LocalStack para todos los servicios. El código de producción usa exactamente las mismas llamadas boto3; solo cambia el `endpoint_url`.

---

## Diagrama de dependencias entre módulos

```
app.py
  └── src/handlers/api_handler.py
        └── src/graph/builder.py
              ├── src/graph/state.py
              ├── src/graph/edges.py
              └── src/agents/
                    ├── supervisor.py       ──▶ src/core/llm_factory.py
                    ├── balance_agent.py    ──▶ src/core/llm_factory.py
                    │                           src/services/dynamodb_service.py
                    ├── transaction_agent.py──▶ src/core/llm_factory.py
                    │                           src/services/dynamodb_service.py
                    └── fraud_agent.py      ──▶ src/core/llm_factory.py
                                                src/services/dynamodb_service.py
                                                src/services/sns_service.py
                                                src/tools/fraud_tools.py

src/core/llm_factory.py ──▶ src/core/config.py
src/services/*.py        ──▶ src/core/config.py
                             src/core/exceptions.py
                             src/core/models.py
```
