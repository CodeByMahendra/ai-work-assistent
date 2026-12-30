from __future__ import annotations

from collections.abc import Generator

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings, get_settings
from app.core.logging_config import get_logger
from app.db.base import Base

logger = get_logger(__name__)

_engine: Engine | None = None
_session_factory: sessionmaker[Session] | None = None


def build_engine(database_url: str) -> Engine:
    """Create a SQLAlchemy 2.0 Engine compatible with PostgreSQL and SQLite."""
    connect_args: dict[str, object] = {}
    engine_kwargs: dict[str, object] = {"pool_pre_ping": True}

    if database_url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
    else:
        engine_kwargs["pool_size"] = 5
        engine_kwargs["max_overflow"] = 10

    return create_engine(database_url, connect_args=connect_args, **engine_kwargs)


def init_db_engine(settings: Settings | None = None) -> Engine:
    """Initialize and cache the shared SQLAlchemy Engine and session factory."""
    global _engine, _session_factory
    if _engine is None:
        effective = settings or get_settings()
        _engine = build_engine(effective.database_url)
        _session_factory = sessionmaker(
            bind=_engine,
            autocommit=False,
            autoflush=False,
            expire_on_commit=False,
        )
        scheme = effective.database_url.split("://", 1)[0]
        logger.info("Initialized database engine (backend=%s)", scheme)
    return _engine


def create_tables(engine: Engine | None = None) -> None:
    """Ensure ORM tables exist (convenient for SQLite/local dev; use Alembic for PostgreSQL prod)."""
    from app.db import models  # noqa: F401

    target = engine or init_db_engine()
    Base.metadata.create_all(bind=target)


def get_session_factory() -> sessionmaker[Session]:
    if _session_factory is None:
        init_db_engine()
    assert _session_factory is not None
    return _session_factory


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a scoped SQLAlchemy Session per request."""
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()


def dispose_db_engine() -> None:
    """Dispose the shared engine on application shutdown."""
    global _engine, _session_factory
    if _engine is not None:
        _engine.dispose()
        _engine = None
        _session_factory = None
        logger.info("Database engine disposed.")
