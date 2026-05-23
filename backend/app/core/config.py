"""
H-L Predictive Intelligence — Configuración Central

Usa pydantic-settings para cargar configuración desde variables de entorno
y archivos .env. Todas las configuraciones tienen valores por defecto razonables
para desarrollo local.
"""

from functools import lru_cache
from typing import Literal

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Configuración global de la aplicación.
    Los valores se cargan desde .env en orden de prioridad:
    1. Variables de entorno del sistema
    2. Archivo .env
    3. Valores por defecto aquí definidos
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",  # Ignorar variables extra en .env
    )

    # ─── Proyecto ────────────────────────────────────────────
    PROJECT_NAME: str = "H-L Predictive Intelligence"
    PROJECT_VERSION: str = "0.1.0"
    ENVIRONMENT: Literal["development", "staging", "production"] = "development"
    DEBUG: bool = True

    @field_validator("DEBUG", mode="before")
    @classmethod
    def parse_debug(cls, value: bool | str) -> bool:
        """Tolera valores comunes de entorno como release/debug."""
        if isinstance(value, str):
            normalized = value.strip().lower()
            if normalized in {"release", "prod", "production", "false", "0", "no"}:
                return False
            if normalized in {"debug", "dev", "development", "true", "1", "yes"}:
                return True
        return value

    # ─── API ─────────────────────────────────────────────────
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    API_WORKERS: int = 1
    SECRET_KEY: str = Field(
        default="dev-secret-change-in-production",
        description="Clave secreta para JWT. CAMBIAR en producción.",
    )
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 480
    ALGORITHM: str = "HS256"

    # CORS: lista separada por coma desde env, o lista Python
    CORS_ORIGINS: list[str] = [
        "http://localhost:3000",
        "http://localhost:8080",
        "http://localhost:8888",
        "http://localhost:5175",
    ]

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: str | list[str]) -> list[str]:
        """Permite configurar CORS como CSV en .env o como lista JSON."""
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    # ─── PostgreSQL ───────────────────────────────────────────
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432
    POSTGRES_DB: str = "hl_predictive"
    POSTGRES_USER: str = "hl_user"
    POSTGRES_PASSWORD: str = "hl_dev_password"
    DATABASE_URL_OVERRIDE: str | None = Field(
        default=None,
        validation_alias=AliasChoices("DATABASE_URL", "DATABASE_URL_OVERRIDE"),
    )
    DATABASE_SYNC_URL_OVERRIDE: str | None = Field(
        default=None,
        validation_alias=AliasChoices("DATABASE_SYNC_URL", "DATABASE_SYNC_URL_OVERRIDE"),
    )

    @property
    def DATABASE_URL(self) -> str:  # noqa: N802
        """URL async para SQLAlchemy (asyncpg)."""
        if self.DATABASE_URL_OVERRIDE:
            return self.DATABASE_URL_OVERRIDE
        return (
            f"postgresql+asyncpg://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}"
            f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    @property
    def DATABASE_SYNC_URL(self) -> str:  # noqa: N802
        """URL síncrona para scripts y migraciones."""
        if self.DATABASE_SYNC_URL_OVERRIDE:
            return self.DATABASE_SYNC_URL_OVERRIDE
        return (
            f"postgresql://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}"
            f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    # ─── Redis ───────────────────────────────────────────────
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_PASSWORD: str = ""

    @property
    def REDIS_URL(self) -> str:  # noqa: N802
        if self.REDIS_PASSWORD:
            return f"redis://:{self.REDIS_PASSWORD}@{self.REDIS_HOST}:{self.REDIS_PORT}/0"
        return f"redis://{self.REDIS_HOST}:{self.REDIS_PORT}/0"

    # ─── MinIO ───────────────────────────────────────────────
    MINIO_ENDPOINT: str = "localhost:9000"
    MINIO_ACCESS_KEY: str = "hl_minio_admin"
    MINIO_SECRET_KEY: str = "hl_minio_password"
    MINIO_BUCKET_DOCUMENTS: str = "hl-documents"
    MINIO_BUCKET_DATASETS: str = "hl-datasets"
    MINIO_BUCKET_MODELS: str = "hl-models"
    MINIO_SECURE: bool = False

    # ─── MLflow ──────────────────────────────────────────────
    MLFLOW_TRACKING_URI: str = "http://localhost:5000"
    MLFLOW_EXPERIMENT_NAME: str = "hl-bl-extraction"

    # ─── Ollama (LLM local) ──────────────────────────────────
    OLLAMA_HOST: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "llama3.2"
    OLLAMA_ENABLED: bool = False

    # ─── Extracción ──────────────────────────────────────────
    OCR_ENGINE: Literal["tesseract", "easyocr", "paddle"] = "tesseract"
    OCR_LANG: str = "spa+eng"
    INGESTION_STAGING_DIR: str = "/app/staging"
    EXTRACTION_OUTPUT_DIR: str = "/app/output"

    # ─── Logging ─────────────────────────────────────────────
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: Literal["json", "console"] = "json"
    LOG_FILE: str = "/app/logs/hl_predictive.log"

    # ─── Helpers ─────────────────────────────────────────────
    @property
    def is_development(self) -> bool:
        return self.ENVIRONMENT == "development"

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT == "production"


@lru_cache
def get_settings() -> Settings:
    """
    Retorna instancia cacheada de Settings.
    Usar como dependencia FastAPI:
        settings: Settings = Depends(get_settings)
    O importar directamente:
        from backend.app.core.config import settings
    """
    return Settings()


# Instancia global para uso directo
settings: Settings = get_settings()
