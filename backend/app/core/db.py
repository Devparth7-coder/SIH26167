"""Database session management.

Demo mode uses SQLite (zero-dependency). The Docker deployment uses
PostgreSQL + PostGIS (see infra/docker-compose.yml); geometries are stored
as GeoJSON text columns in demo mode and as PostGIS geometry in production
migrations (docs/deployment.md).
"""
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase

from app.core.config import get_settings

settings = get_settings()

connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
engine = create_engine(settings.database_url, connect_args=connect_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    from app.models import models  # noqa: F401 — register tables
    Base.metadata.create_all(bind=engine)
