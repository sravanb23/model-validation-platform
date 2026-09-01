from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import (
    DeclarativeBase,
    sessionmaker,
)

from model_validation_platform.config.settings import (
    settings,
)


# Ensure the local data directory exists before SQLite
# attempts to create the database file.
Path("data").mkdir(
    parents=True,
    exist_ok=True,
)


class Base(DeclarativeBase):
    pass


engine = create_engine(
    settings.database_url,
    echo=False,
)


SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
    expire_on_commit=False,
)


def init_database() -> None:
    """
    Create database tables that do not already exist.
    """

    # Import ensures ORM models are registered
    # with Base.metadata.
    from model_validation_platform.database import models  # noqa: F401

    Base.metadata.create_all(
        bind=engine
    )