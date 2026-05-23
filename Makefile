# =============================================================================
# H-L Predictive Intelligence — Makefile
# Comandos operacionales para desarrollo, CI/CD y mantenimiento
# =============================================================================

.PHONY: help up down build logs ps shell test lint format clean bootstrap \
        db-migrate db-reset mlflow-ui minio-ui jupyter health

# Variables
COMPOSE_FILE := docker-compose.yml
COMPOSE_OVERRIDE := docker-compose.override.yml
API_SERVICE := api
PYTHON := python3

# Colores para output
GREEN  := \033[0;32m
YELLOW := \033[0;33m
RED    := \033[0;31m
NC     := \033[0m # No Color

## ============================================================
## AYUDA
## ============================================================

help: ## 📋 Mostrar esta ayuda
	@echo ""
	@echo "  H-L Predictive Intelligence — Comandos disponibles"
	@echo "  ===================================================="
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-25s\033[0m %s\n", $$1, $$2}'
	@echo ""

## ============================================================
## DOCKER / STACK COMPLETO
## ============================================================

up: ## 🚀 Levantar stack completo (detached)
	@echo "$(GREEN)▶ Levantando stack H-L Predictive...$(NC)"
	docker compose -f $(COMPOSE_FILE) up -d
	@echo "$(GREEN)✅ Stack levantado$(NC)"
	@make status

up-dev: ## 🧪 Levantar stack con override de desarrollo (logs visibles)
	docker compose -f $(COMPOSE_FILE) -f $(COMPOSE_OVERRIDE) up

up-ollama: ## 🤖 Levantar stack con Ollama (LLM local)
	docker compose -f $(COMPOSE_FILE) --profile ollama up -d

down: ## 🛑 Bajar stack (preservar volúmenes)
	@echo "$(YELLOW)▶ Bajando stack...$(NC)"
	docker compose -f $(COMPOSE_FILE) down

down-volumes: ## ⚠️  Bajar stack Y eliminar volúmenes (DESTRUCTIVO)
	@echo "$(RED)⚠️  Eliminando stack Y volúmenes...$(NC)"
	docker compose -f $(COMPOSE_FILE) down -v

build: ## 🔨 Construir todas las imágenes Docker
	@echo "$(GREEN)▶ Construyendo imágenes...$(NC)"
	docker compose -f $(COMPOSE_FILE) build --no-cache

build-api: ## 🔨 Construir solo la imagen de API
	docker compose -f $(COMPOSE_FILE) build api

build-extraction: ## 🔨 Construir solo la imagen de extracción
	docker compose -f $(COMPOSE_FILE) build extraction

restart: ## 🔄 Reiniciar stack completo
	docker compose -f $(COMPOSE_FILE) restart

restart-api: ## 🔄 Reiniciar solo el API
	docker compose -f $(COMPOSE_FILE) restart api

## ============================================================
## OBSERVABILIDAD
## ============================================================

logs: ## 📋 Ver logs de todos los servicios (últimas 50 líneas)
	docker compose -f $(COMPOSE_FILE) logs --tail=50 -f

logs-api: ## 📋 Ver logs solo del API
	docker compose -f $(COMPOSE_FILE) logs --tail=100 -f api

logs-db: ## 📋 Ver logs de PostgreSQL
	docker compose -f $(COMPOSE_FILE) logs --tail=50 -f postgres

ps: ## 📊 Estado de los contenedores
	docker compose -f $(COMPOSE_FILE) ps

status: ## 📊 Estado detallado del stack
	@echo ""
	@echo "  $(GREEN)Stack H-L Predictive Intelligence$(NC)"
	@echo "  ─────────────────────────────────────"
	@docker compose -f $(COMPOSE_FILE) ps --format "table {{.Name}}\t{{.Status}}\t{{.Ports}}"
	@echo ""

health: ## 🏥 Verificar health de la API
	@curl -s http://localhost:8000/health | python3 -m json.tool || echo "$(RED)API no disponible$(NC)"

## ============================================================
## DESARROLLO
## ============================================================

shell: ## 🐚 Shell interactivo en el contenedor API
	docker compose -f $(COMPOSE_FILE) exec api bash

shell-db: ## 🐚 Shell PostgreSQL (psql)
	docker compose -f $(COMPOSE_FILE) exec postgres psql -U $${POSTGRES_USER:-hl_user} -d $${POSTGRES_DB:-hl_predictive}

## ============================================================
## BASE DE DATOS
## ============================================================

db-migrate: ## 🗄️  Aplicar migraciones SQL
	@echo "$(GREEN)▶ Aplicando migraciones...$(NC)"
	docker compose -f $(COMPOSE_FILE) exec postgres psql \
		-U $${POSTGRES_USER:-hl_user} \
		-d $${POSTGRES_DB:-hl_predictive} \
		-f /docker-entrypoint-initdb.d/001_initial_schema.sql
	@echo "$(GREEN)✅ Migraciones aplicadas$(NC)"

db-reset: ## ⚠️  Resetear base de datos (DESTRUCTIVO)
	@echo "$(RED)⚠️  Reseteando base de datos...$(NC)"
	docker compose -f $(COMPOSE_FILE) exec postgres psql \
		-U $${POSTGRES_USER:-hl_user} \
		-c "DROP DATABASE IF EXISTS hl_predictive; CREATE DATABASE hl_predictive;"
	@make db-migrate

db-backup: ## 💾 Backup de la base de datos
	@TIMESTAMP=$$(date +%Y%m%d_%H%M%S); \
	docker compose -f $(COMPOSE_FILE) exec postgres pg_dump \
		-U $${POSTGRES_USER:-hl_user} hl_predictive \
		> datasets/raw/backup_$${TIMESTAMP}.sql; \
	echo "$(GREEN)✅ Backup guardado en datasets/raw/backup_$${TIMESTAMP}.sql$(NC)"

## ============================================================
## CALIDAD DE CÓDIGO
## ============================================================

lint: ## 🔍 Ejecutar linter (ruff)
	@echo "$(GREEN)▶ Ejecutando ruff...$(NC)"
	docker compose -f $(COMPOSE_FILE) run --rm api ruff check .

format: ## ✨ Formatear código (ruff format)
	@echo "$(GREEN)▶ Formateando código...$(NC)"
	docker compose -f $(COMPOSE_FILE) run --rm api ruff format .

typecheck: ## 🔎 Verificar tipos (mypy)
	docker compose -f $(COMPOSE_FILE) run --rm api mypy backend/ extraction/

## ============================================================
## TESTS
## ============================================================

test: ## 🧪 Ejecutar todos los tests
	@echo "$(GREEN)▶ Ejecutando tests...$(NC)"
	docker compose -f $(COMPOSE_FILE) run --rm api pytest tests/ backend/tests/ -v

test-coverage: ## 🧪 Tests con reporte de cobertura
	docker compose -f $(COMPOSE_FILE) run --rm api pytest \
		--cov=backend --cov=extraction \
		--cov-report=html:htmlcov \
		--cov-report=term-missing \
		-v

test-fast: ## 🧪 Tests rápidos (sin integración)
	docker compose -f $(COMPOSE_FILE) run --rm api pytest -m "not integration" -v

## ============================================================
## UIs DE SERVICIOS
## ============================================================

mlflow-ui: ## 🔬 Abrir MLflow UI en el navegador
	@echo "$(GREEN)▶ MLflow UI: http://localhost:5000$(NC)"
	start http://localhost:5000

minio-ui: ## 📦 Abrir MinIO UI en el navegador
	@echo "$(GREEN)▶ MinIO UI: http://localhost:9001$(NC)"
	start http://localhost:9001

jupyter: ## 📓 Abrir JupyterLab en el navegador
	@echo "$(GREEN)▶ JupyterLab: http://localhost:8888$(NC)"
	start http://localhost:8888

api-docs: ## 📖 Abrir Swagger UI
	@echo "$(GREEN)▶ API Docs: http://localhost:8000/docs$(NC)"
	start http://localhost:8000/docs

## ============================================================
## BOOTSTRAP / SETUP INICIAL
## ============================================================

bootstrap: ## ⚡ Setup completo del entorno desde cero
	@echo "$(GREEN)▶ Bootstrap H-L Predictive Intelligence...$(NC)"
	@cp -n .env.example .env 2>/dev/null || echo "  .env ya existe"
	@make build
	@make up
	@sleep 10
	@make db-migrate
	@python3 scripts/bootstrap/init_db.py
	@echo "$(GREEN)✅ Bootstrap completado$(NC)"
	@make status

env-setup: ## 📝 Copiar .env.example a .env (si no existe)
	@cp -n .env.example .env && echo "$(GREEN)✅ .env creado$(NC)" || echo ".env ya existe"

## ============================================================
## LIMPIEZA
## ============================================================

clean: ## 🧹 Limpiar archivos temporales y caches Python
	find . -type f -name "*.pyc" -delete
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".ruff_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name "htmlcov" -exec rm -rf {} + 2>/dev/null || true
	@echo "$(GREEN)✅ Limpieza completada$(NC)"

clean-docker: ## 🧹 Limpiar imágenes Docker sin usar
	docker image prune -f
	docker container prune -f
	docker network prune -f
