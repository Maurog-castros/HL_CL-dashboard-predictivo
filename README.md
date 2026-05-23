# HL_CL Dashboard Predictivo

Plataforma base FastAPI para inteligencia predictiva de operaciones maritimas
China -> Chile: registro de documentos BL, healthchecks operacionales y scoring
inicial de riesgo por stacking deadline.

## Requisitos

- Python 3.12+
- Docker Desktop con `docker compose`

## Uso local

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest tests\test_api_smoke.py -q
.\.venv\Scripts\python.exe -m ruff check backend tests scripts
```

## Stack Docker

```powershell
docker compose config --quiet
docker compose up -d postgres redis minio api
```

`.env` es opcional para desarrollo; si no existe, Docker Compose usa los defaults
de `docker-compose.yml`. Para credenciales reales, copiar `.env.example` a `.env`.

## Dataset predictivo

El exportador usa las credenciales legacy `DB_HOSTNAME`, `DB_USERNAME`,
`DB_PASSWORD`, `DB_DATABASE` y `DB_PORT` desde `.env`, lee el indice publico de
`https://h-l.cl/uploads/` y genera una fila por contenedor con datos de BL,
cliente, estado operacional y URLs de documentos.

```powershell
.\.venv\Scripts\python.exe scripts\export_predictive_dataset.py `
  --output datasets\processed\bl_containers_clients.csv
```

Opciones utiles:

- `--limit 50`: genera una muestra rapida.
- `--skip-upload-index`: no valida existencia contra `/uploads/`.
- `--uploads-url https://h-l.cl/uploads/`: cambia la fuente de documentos.

Para cargar el CSV normalizado en PostgreSQL local:

```powershell
docker compose up -d postgres
.\.venv\Scripts\python.exe scripts\load_predictive_dataset.py
```

Si el cliente PostgreSQL local de Windows falla, ejecutar la carga dentro de la
red Docker:

```powershell
docker run --rm --network hl-backend -v ${PWD}:/app -w /app python:3.12-slim `
  sh -c "pip install -q sqlalchemy==2.0.36 pg8000==1.31.2 pydantic==2.10.3 pydantic-settings==2.6.1 structlog==24.4.0 && python scripts/load_predictive_dataset.py --database-url postgresql+pg8000://hl_user:hl_dev_password@postgres:5432/hl_predictive"
```

Para validar sin tocar PostgreSQL:

```powershell
.\.venv\Scripts\python.exe scripts\load_predictive_dataset.py --dry-run
```

La carga aplica las migraciones SQL, hace upsert idempotente en `clients`,
`shipments`, `bills_of_lading`, `containers`, `document_files` y registra el
resumen en `training_datasets`.

## Endpoints iniciales

- `GET /health`
- `GET /api/v1/health`
- `GET /api/v1/health/ready`
- `POST /api/v1/documents`
- `GET /api/v1/documents/{document_id}`
- `POST /api/v1/predictions/shipment-risk`
- `GET /api/v1/shipments`
- `GET /api/v1/shipments/metrics`
- `GET /api/v1/shipments/export.csv`
- `GET /api/v1/shipments/missing-documents`

Ejemplos de consulta operacional:

```powershell
curl "http://localhost:8000/api/v1/shipments?limit=50"
curl "http://localhost:8000/api/v1/shipments?carrier_name=COSCO&limit=25"
curl "http://localhost:8000/api/v1/shipments?search=MEDU&status_code=EN_MAR"
curl "http://localhost:8000/api/v1/shipments/metrics?carrier_name=COSCO"
curl "http://localhost:8000/api/v1/shipments/export.csv?carrier_name=COSCO"
curl "http://localhost:8000/api/v1/shipments/missing-documents?limit=50"
```

El endpoint `/api/v1/shipments` consulta PostgreSQL normalizado y retorna una
fila por contenedor con BL, cliente, ETA, naviera, estado y conteos de
documentos asociados.

El endpoint `/api/v1/shipments/metrics` entrega KPIs para cards y graficos:
totales, pagos pendientes, documentos faltantes, estados, navieras y top
clientes.

El endpoint `/api/v1/shipments/export.csv` exporta la vista filtrada del
dashboard. `/api/v1/shipments/missing-documents` entrega la cola priorizada de
documentos referenciados en DB que no aparecen en el indice publico de uploads.

## Validacion de bordes logisticos

- `eta`, `etd` y `stacking_deadline` aceptan `null`.
- Si falta `stacking_deadline`, el scoring degrada a `unknown`.
- Si `stacking_deadline` esta bajo 24 horas, el riesgo es `high`.
- Si `stacking_deadline` esta bajo 72 horas, el riesgo es `medium`.
