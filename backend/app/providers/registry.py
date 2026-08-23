"""Provider registry — resolves scene ids to their provider."""
from __future__ import annotations

from functools import lru_cache

from app.core.config import get_settings
from app.providers.base import ImageryProvider
from app.providers.demo import DemoProvider
from app.providers.local_raster import LocalRasterProvider, RASTERIO_AVAILABLE
from app.providers.stac import STACProvider


class ProviderRegistry:
    def __init__(self):
        s = get_settings()
        self.demo = DemoProvider()
        self.local = LocalRasterProvider(data_dir=f"{s.local_data_dir}/local")
        self.stac = STACProvider(api_url=s.stac_api_url)

    def all_status(self) -> list[dict]:
        return [
            {"name": "demo", "available": True,
             "data_class": "SYNTHETIC", "detail": "Always available. SYNTHETIC DEMONSTRATION DATA."},
            {"name": "local", "available": self.local.available,
             "data_class": "OBSERVED",
             "detail": "Serves GeoTIFF/COG from data/local (requires rasterio + manifest)."
                       + ("" if RASTERIO_AVAILABLE else " rasterio NOT installed.")},
            {"name": "stac", "available": self.stac.available,
             "data_class": "OBSERVED",
             "detail": self.stac.last_error or "Configured STAC API: "
                       + (self.stac.api_url or "none")},
        ]

    def resolve(self, scene_id: str) -> ImageryProvider:
        if scene_id.startswith("DEMO-"):
            return self.demo
        if scene_id.startswith("stac:"):
            return self.stac
        return self.local

    def search_all(self, bbox, date_from=None, date_to=None):
        results = []
        for p in (self.demo, self.local, self.stac):
            try:
                results.extend(p.search(bbox, date_from, date_to))
            except Exception:
                continue
        return sorted(results, key=lambda s: s.acquisition_date)


@lru_cache
def get_registry() -> ProviderRegistry:
    return ProviderRegistry()
