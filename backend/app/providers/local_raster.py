"""LocalRasterProvider — serves user-supplied GeoTIFF/COG files.

Requires `rasterio`. If rasterio is not installed the provider registers
as unavailable and the API reports it as such (no fake data is produced).
Scenes are read from a manifest (data/local/manifest.json) describing
file path, acquisition date, band mapping and license, so provenance is
always explicit and OBSERVED data stays traceable to its source file.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from app.geospatial.geometry import BBox
from app.providers.base import ImageryProvider, SceneMeta

try:
    import rasterio  # type: ignore
    from rasterio.windows import from_bounds  # type: ignore
    RASTERIO_AVAILABLE = True
except Exception:  # pragma: no cover - optional dependency
    RASTERIO_AVAILABLE = False


class LocalRasterProvider(ImageryProvider):
    name = "local"

    def __init__(self, data_dir: str = "./data/local"):
        self.data_dir = Path(data_dir)
        self.manifest_path = self.data_dir / "manifest.json"
        self._scenes: dict[str, dict] = {}
        if self.manifest_path.exists():
            entries = json.loads(self.manifest_path.read_text())
            for e in entries:
                self._scenes[e["scene_id"]] = e

    @property
    def available(self) -> bool:
        return RASTERIO_AVAILABLE and bool(self._scenes)

    def _to_meta(self, e: dict) -> SceneMeta:
        return SceneMeta(
            scene_id=e["scene_id"],
            provider="LocalRasterProvider",
            source=e.get("source", f"local file: {e['path']}"),
            data_class=e.get("data_class", "OBSERVED"),
            acquisition_date=e["acquisition_date"],
            bbox=BBox(*e["bbox"]),
            width=e.get("width", 0),
            height=e.get("height", 0),
            bands=e.get("bands", ["blue", "green", "red", "nir"]),
            gsd_m=e.get("gsd_m"),
            processing_level=e.get("processing_level"),
            license=e.get("license"),
            cloud_cover=e.get("cloud_cover"),
            notes=e.get("notes", ""),
        )

    def search(self, bbox: BBox, date_from: str | None = None,
               date_to: str | None = None) -> list[SceneMeta]:
        if not self.available:
            return []
        out = []
        for e in self._scenes.values():
            m = self._to_meta(e)
            if not m.bbox.intersects(bbox):
                continue
            if date_from and m.acquisition_date < date_from:
                continue
            if date_to and m.acquisition_date > date_to:
                continue
            out.append(m)
        return out

    def get_metadata(self, scene_id: str) -> SceneMeta:
        if scene_id not in self._scenes:
            raise KeyError(f"unknown local scene: {scene_id}")
        return self._to_meta(self._scenes[scene_id])

    def get_raster(self, scene_id: str, bbox: BBox | None = None) -> np.ndarray:
        if not RASTERIO_AVAILABLE:
            raise RuntimeError("rasterio is not installed; LocalRasterProvider unavailable")
        e = self._scenes[scene_id]
        path = self.data_dir / e["path"]
        band_idx = e.get("band_indices", [1, 2, 3, 4])  # 1-based rasterio band ids (B,G,R,NIR)
        with rasterio.open(path) as src:
            if bbox is not None:
                window = from_bounds(bbox.west, bbox.south, bbox.east, bbox.north, src.transform)
                data = src.read(band_idx, window=window)
            else:
                data = src.read(band_idx)
        data = data.astype(np.float32)
        scale = float(e.get("scale", 10000.0))  # e.g. Sentinel-2 L2A reflectance scaling
        return np.clip(data / scale, 0.0, 1.0)

    def get_preview(self, scene_id: str, layer: str = "true_color") -> bytes:
        from app.providers.demo import _colormap_diverging, _colormap_heat  # shared renderers
        from app.geospatial.indices import calculate_ndvi, calculate_ndwi, builtup_indicator
        import io
        from PIL import Image
        r = self.get_raster(scene_id)
        b, g, rd, nir = r[0], r[1], r[2], r[3]
        if layer == "true_color":
            rgb = np.clip(np.stack([rd, g, b], axis=-1) * 3.0, 0, 1)
        elif layer == "false_color":
            rgb = np.clip(np.stack([nir, rd, g], axis=-1) * 2.5, 0, 1)
        elif layer == "ndvi":
            rgb = _colormap_diverging(calculate_ndvi(nir, rd), -0.2, 0.8)
        elif layer == "ndwi":
            rgb = _colormap_diverging(calculate_ndwi(g, nir), -0.6, 0.6, water=True)
        elif layer == "builtup":
            rgb = _colormap_heat(builtup_indicator(rd, g, b, nir))
        else:
            raise ValueError(f"unknown layer '{layer}'")
        img = Image.fromarray((rgb * 255).astype(np.uint8))
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()
