"""Apply SQL migrations in local environments."""

import sys
from pathlib import Path

from sqlalchemy import create_engine

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.app.core.config import settings  # noqa: E402


def main() -> None:
    migrations_dir = Path(__file__).resolve().parents[1] / "migrations"
    engine = create_engine(settings.DATABASE_SYNC_URL, pool_pre_ping=True)

    with engine.begin() as connection:
        for migration in sorted(migrations_dir.glob("*.sql")):
            connection.exec_driver_sql(migration.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
