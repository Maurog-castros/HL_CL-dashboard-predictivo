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

## Endpoints iniciales

- `GET /health`
- `GET /api/v1/health`
- `GET /api/v1/health/ready`
- `POST /api/v1/documents`
- `GET /api/v1/documents/{document_id}`
- `POST /api/v1/predictions/shipment-risk`

## Validacion de bordes logisticos

- `eta`, `etd` y `stacking_deadline` aceptan `null`.
- Si falta `stacking_deadline`, el scoring degrada a `unknown`.
- Si `stacking_deadline` esta bajo 24 horas, el riesgo es `high`.
- Si `stacking_deadline` esta bajo 72 horas, el riesgo es `medium`.
