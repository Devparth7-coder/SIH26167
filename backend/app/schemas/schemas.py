"""Pydantic request/response schemas with strict validation."""
from __future__ import annotations

from datetime import date

from pydantic import BaseModel, Field, field_validator


class BBoxIn(BaseModel):
    west: float = Field(ge=-180, le=180)
    south: float = Field(ge=-90, le=90)
    east: float = Field(ge=-180, le=180)
    north: float = Field(ge=-90, le=90)

    @field_validator("east")
    @classmethod
    def _e(cls, v, info):
        if "west" in info.data and v <= info.data["west"]:
            raise ValueError("east must be > west")
        return v

    @field_validator("north")
    @classmethod
    def _n(cls, v, info):
        if "south" in info.data and v <= info.data["south"]:
            raise ValueError("north must be > south")
        return v


class DateStr(BaseModel):
    @staticmethod
    def check(v: str) -> str:
        date.fromisoformat(v)  # raises on invalid
        return v


class AnalyzeChangeRequest(BaseModel):
    bbox: BBoxIn
    date_a: str
    date_b: str
    method: str = "composite"

    @field_validator("date_a", "date_b")
    @classmethod
    def _d(cls, v): return DateStr.check(v)


class InvestigateRequest(BaseModel):
    bbox: BBoxIn
    date_a: str
    date_b: str

    @field_validator("date_a", "date_b")
    @classmethod
    def _d(cls, v): return DateStr.check(v)


class AnomalyRequest(BaseModel):
    bbox: BBoxIn


class ExperimentRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    bbox: BBoxIn
    date_a: str
    date_b: str
    methods: list[str] = Field(min_length=1, max_length=5)

    @field_validator("date_a", "date_b")
    @classmethod
    def _d(cls, v): return DateStr.check(v)


class AnnotationIn(BaseModel):
    label: str = Field(min_length=1, max_length=120)
    kind: str = Field(pattern="^(polygon|rectangle|marker)$")
    geometry: dict
    notes: str = Field(default="", max_length=4000)

    @field_validator("geometry")
    @classmethod
    def _g(cls, v):
        if v.get("type") not in {"Polygon", "Point"}:
            raise ValueError("geometry must be a GeoJSON Polygon or Point")
        if "coordinates" not in v:
            raise ValueError("geometry missing coordinates")
        return v


class SearchQuery(BaseModel):
    q: str = Field(min_length=1, max_length=200)
