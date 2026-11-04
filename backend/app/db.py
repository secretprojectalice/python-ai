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


def init_db() -> None:
    # MVP: create tables directly. Introduce Alembic once the schema starts evolving.
    from app.models import User  # registers tables

    engine = get_engine()
    Base.metadata.create_all(engine)
    # MVP has no auth: seed the single implicit user once, at startup.
    with Session(engine) as session:
        if session.scalars(select(User).limit(1)).first() is None:
            session.add(User())
            session.commit()


def get_session() -> Iterator[Session]:
    with Session(get_engine()) as session:
        yield session
