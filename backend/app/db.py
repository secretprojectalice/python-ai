from collections.abc import Iterator
from functools import lru_cache
from pathlib import Path

from sqlalchemy import Engine, create_engine, select
from sqlalchemy.orm import DeclarativeBase, Session

from app.config import get_settings


class Base(DeclarativeBase):
    pass


@lru_cache
def get_engine() -> Engine:
    url = get_settings().database_url
    if url.startswith("sqlite:///") and ":memory:" not in url:
        Path(url.removeprefix("sqlite:///")).parent.mkdir(parents=True, exist_ok=True)
    return create_engine(url, connect_args={"check_same_thread": False})


BACKEND_DIR = Path(__file__).resolve().parents[1]


def migrate(engine: Engine) -> None:
    """Bring the schema to the latest migration (alembic upgrade head)."""
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import inspect

    config = Config(str(BACKEND_DIR / "alembic.ini"))
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        tables = set(inspect(connection).get_table_names())
        if "users" in tables and "alembic_version" not in tables:
            # Created by create_all before migrations existed: same schema, just record it.
            command.stamp(config, "head")
        else:
            command.upgrade(config, "head")


def init_db() -> None:
    from app.models import User  # registers tables

    engine = get_engine()
    migrate(engine)
    # MVP has no auth: seed the single implicit user once, at startup.
    with Session(engine) as session:
        if session.scalars(select(User).limit(1)).first() is None:
            session.add(User())
            session.commit()


def get_session() -> Iterator[Session]:
    with Session(get_engine()) as session:
        yield session
