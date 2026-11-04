"""Alembic environment: app settings for the URL, our models for autogenerate."""

from alembic import context
from sqlalchemy import Connection, Engine

from app import models  # noqa: F401  (registers tables on Base.metadata)
from app.db import Base, get_engine

target_metadata = Base.metadata


def run_migrations() -> None:
    # The app passes its own connection (init_db); the alembic CLI falls back to the engine.
    connectable: Connection | Engine = context.config.attributes.get("connection") or get_engine()
    if isinstance(connectable, Engine):
        with connectable.connect() as connection:
            _run(connection)
    else:
        _run(connectable)


def _run(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        render_as_batch=True,  # SQLite can't ALTER most things in place: copy-and-move tables
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


run_migrations()
