from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import text
from sqlalchemy.engine import Connection, Engine


POSTGRES_SCHEMA_LOCK_ID = 108_20261209


@contextmanager
def schema_initialization_lock(engine: Engine) -> Iterator[Connection]:
    """Serialize additive schema work across application processes."""
    if engine.dialect.name == "sqlite":
        with engine.connect() as connection:
            connection.exec_driver_sql("PRAGMA busy_timeout = 30000")
            connection.exec_driver_sql("BEGIN IMMEDIATE")
            try:
                yield connection
            except Exception:
                connection.rollback()
                raise
            else:
                connection.commit()
        return

    if engine.dialect.name == "postgresql":
        with engine.begin() as connection:
            connection.execute(
                text("SELECT pg_advisory_xact_lock(:lock_id)"),
                {"lock_id": POSTGRES_SCHEMA_LOCK_ID},
            )
            yield connection
        return

    raise RuntimeError(
        f"Schema initialization locking is not supported for {engine.dialect.name}."
    )
