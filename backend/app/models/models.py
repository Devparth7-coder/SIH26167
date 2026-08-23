"""SQLAlchemy models. Geometries stored as GeoJSON text in demo mode;
PostGIS geometry columns are used in the Docker/Postgres deployment
(see docs/deployment.md for the migration notes)."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import String, Float, Integer, Text, DateTime, JSON
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Investigation(Base):
    __tablename__ = "investigations"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    investigation_id: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    bbox: Mapped[str] = mapped_column(Text)                 # JSON [w,s,e,n]
    date_a: Mapped[str] = mapped_column(String(10))
    date_b: Mapped[str] = mapped_column(String(10))
    provider: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(16), default="completed")
    result: Mapped[dict] = mapped_column(JSON)              # trace + findings (arrays excluded)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Annotation(Base):
    __tablename__ = "annotations"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    label: Mapped[str] = mapped_column(String(120))
    kind: Mapped[str] = mapped_column(String(16), default="polygon")  # polygon|rectangle|marker
    geometry: Mapped[dict] = mapped_column(JSON)            # GeoJSON geometry
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Experiment(Base):
    __tablename__ = "experiments"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    bbox: Mapped[str] = mapped_column(Text)
    date_a: Mapped[str] = mapped_column(String(10))
    date_b: Mapped[str] = mapped_column(String(10))
    methods: Mapped[dict] = mapped_column(JSON)             # list of methods
    results: Mapped[dict] = mapped_column(JSON)             # per-method metrics
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Report(Base):
    __tablename__ = "reports"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    investigation_id: Mapped[str] = mapped_column(String(32), index=True)
    markdown: Mapped[str] = mapped_column(Text)
    summary: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
