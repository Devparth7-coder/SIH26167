"""ImageryProvider abstraction.

Every provider returns SceneMeta records carrying full provenance:
source, provider, acquisition date, resolution, license, and a
`data_class` label — one of: OBSERVED (real sensor data), SYNTHETIC
(clearly-labelled demonstration data). No provider fabricates
observed data.
"""
from __future__ import annotations

import abc
from dataclasses import dataclass, field

import numpy as np

from app.geospatial.geometry import BBox


@dataclass
class SceneMeta:
    scene_id: str
    provider: str
    source: str
    data_class: str                     # "OBSERVED" | "SYNTHETIC"
    acquisition_date: str               # ISO date
    bbox: BBox
    width: int
    height: int
    bands: list[str]
    gsd_m: float | None                 # ground sample distance if known
    processing_level: str | None
    license: str | None
    cloud_cover: float | None = None
    notes: str = ""
    extra: dict = field(default_factory=dict)

    def provenance(self) -> dict:
        return {
            "scene_id": self.scene_id,
            "provider": self.provider,
            "source": self.source,
            "data_class": self.data_class,
            "acquisition_date": self.acquisition_date,
            "bbox": self.bbox.as_list(),
            "resolution_px": [self.width, self.height],
            "gsd_m": self.gsd_m,
            "bands": self.bands,
            "processing_level": self.processing_level,
            "license": self.license,
            "cloud_cover": self.cloud_cover,
            "notes": self.notes,
        }


class ImageryProvider(abc.ABC):
    name: str = "abstract"

    @abc.abstractmethod
    def search(self, bbox: BBox, date_from: str | None = None,
               date_to: str | None = None) -> list[SceneMeta]: ...

    @abc.abstractmethod
    def get_metadata(self, scene_id: str) -> SceneMeta: ...

    @abc.abstractmethod
    def get_raster(self, scene_id: str, bbox: BBox | None = None) -> np.ndarray:
        """Return float32 array (bands, h, w) in [0,1], band order (B,G,R,NIR)."""

    @abc.abstractmethod
    def get_preview(self, scene_id: str, layer: str = "true_color") -> bytes:
        """Return a PNG preview for the requested layer."""

    def get_timeseries(self, bbox: BBox) -> list[SceneMeta]:
        return sorted(self.search(bbox), key=lambda s: s.acquisition_date)
