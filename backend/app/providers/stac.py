"""STACProvider — searches a public STAC API (e.g. Earth Search / Sentinel-2).

Network-dependent and disabled unless ORBITAL_STAC_API_URL is configured.
Search returns real catalog metadata (OBSERVED). Raster download is
intentionally limited to metadata + preview assets in this prototype;
full COG windowed reads require rasterio and are documented in
docs/data-sources.md. If the API is unreachable, search returns an empty
list and the failure reason — nothing is fabricated.
"""
from __future__ import annotations

import httpx
import numpy as np

from app.geospatial.geometry import BBox
from app.providers.base import ImageryProvider, SceneMeta


class STACProvider(ImageryProvider):
    name = "stac"

    def __init__(self, api_url: str | None, collection: str = "sentinel-2-l2a", timeout: float = 15.0):
        self.api_url = api_url.rstrip("/") if api_url else None
        self.collection = collection
        self.timeout = timeout
        self.last_error: str | None = None

    @property
    def available(self) -> bool:
        return self.api_url is not None

    def search(self, bbox: BBox, date_from: str | None = None,
               date_to: str | None = None) -> list[SceneMeta]:
        if not self.available:
            self.last_error = "STAC API not configured (set ORBITAL_STAC_API_URL)"
            return []
        body = {
            "collections": [self.collection],
            "bbox": bbox.as_list(),
            "limit": 20,
        }
        if date_from or date_to:
            body["datetime"] = f"{date_from or '..'}/{date_to or '..'}"
        try:
            resp = httpx.post(f"{self.api_url}/search", json=body, timeout=self.timeout)
            resp.raise_for_status()
            features = resp.json().get("features", [])
        except Exception as exc:  # network failure -> honest empty result
            self.last_error = f"STAC search failed: {exc}"
            return []
        self.last_error = None
        scenes = []
        for f in features:
            props = f.get("properties", {})
            fbbox = f.get("bbox", bbox.as_list())
            scenes.append(SceneMeta(
                scene_id=f"stac:{f['id']}",
                provider="STACProvider",
                source=f"{self.api_url} / {self.collection}",
                data_class="OBSERVED",
                acquisition_date=(props.get("datetime") or "")[:10],
                bbox=BBox(*fbbox[:4]),
                width=0, height=0,
                bands=list(f.get("assets", {}).keys())[:12],
                gsd_m=props.get("gsd"),
                processing_level=props.get("processing:level"),
                license=props.get("license") or f.get("license"),
                cloud_cover=props.get("eo:cloud_cover"),
                notes="Metadata from public STAC catalog.",
                extra={"assets": {k: v.get("href") for k, v in f.get("assets", {}).items()
                                  if isinstance(v, dict)}},
            ))
        return scenes

    def get_metadata(self, scene_id: str) -> SceneMeta:
        raise NotImplementedError(
            "STAC metadata lookup by id requires a search context in this prototype; "
            "use search() results."
        )

    def get_raster(self, scene_id: str, bbox: BBox | None = None) -> np.ndarray:
        raise NotImplementedError(
            "Full STAC raster download requires rasterio + COG range reads; "
            "see docs/data-sources.md. This provider currently supplies catalog "
            "metadata and preview asset URLs only."
        )

    def get_preview(self, scene_id: str, layer: str = "true_color") -> bytes:
        raise NotImplementedError("Use the preview asset URL from search() extra['assets'].")
