"""Database engine, session factory, and the FastAPI DB dependency.

Everything DB-connection-related lives here so the rest of the app never
imports SQLAlchemy engine internals directly.
"""

from __future__ import annotations

from collections.abc import Iterator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings


class Base(DeclarativeBase):
    """Single declarative base for all ORM models."""


# check_same_thread=False: SQLite otherwise forbids sharing a connection across
# threads, but FastAPI/uvicorn hand requests to a threadpool. Safe here because
# each request gets its own Session; not needed once we move to Postgres.
_connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}

engine = create_engine(settings.database_url, connect_args=_connect_args, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


if settings.database_url.startswith("sqlite"):
    # SQLite ignores FOREIGN KEY constraints unless they're enabled per
    # connection — so our declared FK (and any future ON DELETE behaviour) is a
    # no-op without this. Postgres enforces FKs natively and needs no equivalent.
    @event.listens_for(engine, "connect")
    def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


def get_db() -> Iterator[Session]:
    """FastAPI dependency: yields a request-scoped session and always closes it."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def create_all() -> None:
    """Create tables. Import models first so they're registered on Base.metadata."""
    from app.models import call, campaign  # noqa: F401  (register mappers)

    Base.metadata.create_all(bind=engine)
