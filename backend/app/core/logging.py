"""
H-L Predictive Intelligence — Logging Estructurado

Configura structlog para output JSON en producción y output legible en desarrollo.
Todos los módulos deben usar structlog.get_logger(__name__) en lugar de logging.

Uso:
    import structlog
    logger = structlog.get_logger(__name__)
    logger.info("event_name", key="value", otro_dato=123)
"""

import logging
import sys
from typing import Any

import structlog


def setup_logging() -> None:
    """
    Configura el sistema de logging estructurado.
    Debe llamarse una sola vez al inicio de la aplicación.
    """
    # Importar aquí para evitar circular imports
    from backend.app.core.config import settings

    log_level = getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO)
    use_json = settings.LOG_FORMAT == "json" or settings.is_production

    # ─── Procesadores compartidos ────────────────────────────
    shared_processors: list[Any] = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        add_project_context,
    ]

    if use_json:
        # Producción: JSON puro para parsing por herramientas (CloudWatch, ELK, etc.)
        renderer = structlog.processors.JSONRenderer()
    else:
        # Desarrollo: output colorido y legible en consola
        renderer = structlog.dev.ConsoleRenderer(colors=True)

    structlog.configure(
        processors=shared_processors
        + [
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )

    # Configurar el formatter de stdlib para capturar logs de librerías externas
    formatter = structlog.stdlib.ProcessorFormatter(
        foreign_pre_chain=shared_processors,
        processors=[
            structlog.stdlib.ProcessorFormatter.remove_processors_meta,
            renderer,
        ],
    )

    # Handler: stdout
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(formatter)

    # Root logger
    root_logger = logging.getLogger()
    root_logger.handlers = [handler]
    root_logger.setLevel(log_level)

    # Silenciar loggers verbosos de librerías externas
    for noisy_logger in [
        "uvicorn.access",
        "multipart",
        "boto3",
        "botocore",
        "urllib3",
        "asyncio",
    ]:
        logging.getLogger(noisy_logger).setLevel(logging.WARNING)


def add_project_context(
    logger: Any, method_name: str, event_dict: dict[str, Any]
) -> dict[str, Any]:
    """
    Agrega contexto del proyecto a cada log event.
    Permite filtrar logs de este sistema específicamente.
    """
    event_dict["project"] = "hl-predictive"
    return event_dict


def get_request_logger(request_id: str, path: str) -> Any:
    """
    Retorna un logger con contexto de request HTTP.
    Útil para middleware de trazabilidad.
    """
    return structlog.get_logger().bind(
        request_id=request_id,
        path=path,
    )
