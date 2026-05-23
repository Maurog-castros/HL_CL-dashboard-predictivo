"""Apply the baseline SQL schema in local environments."""

from pathlib import Path

from sqlalchemy import create_engine

from backend.app.core.config import settings


def main() -> None:
    migration = Path(__file__).resolve().parents[1] / "migrations" / "001_initial_schema.sql"
    engine = create_engine(settings.DATABASE_SYNC_URL, pool_pre_ping=True)

    with engine.begin() as connection:
        connection.exec_driver_sql(migration.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
