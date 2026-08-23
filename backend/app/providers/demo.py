"""DemoProvider — SYNTHETIC DEMONSTRATION DATA.

Generates a deterministic, procedurally-synthesized fictional study area
("Vardan Basin", a fictional region placed at real coordinates near the
Yamuna floodplain purely so the map has geographic context). Seven annual
scenes (2019–2025) encode a scripted land-cover story:

  * a river whose channel narrows over time (water loss),
  * a forest patch that is progressively cleared (vegetation loss),
  * an expanding built-up grid (built-up increase),
  * a new linear feature appearing in 2022 (road-like structure),
  * one abrupt 2023 clearing event (the demo anomaly).

Every SceneMeta is labelled data_class="SYNTHETIC". This provider NEVER
claims to return real satellite observations. Generation is fully
deterministic (seeded) so analyses are reproducible.
"""
from __future__ import annotations

import io

import numpy as np
from PIL import Image
from scipy import ndimage

from app.geospatial.geometry import BBox
from app.providers.base import ImageryProvider, SceneMeta

DEMO_BBOX = BBox(west=77.16, south=28.56, east=77.26, north=28.66)
DEMO_YEARS = [2019, 2020, 2021, 2022, 2023, 2024, 2025]
SIZE = 256  # raster edge in pixels
SYNTHETIC_NOTE = (
    "SYNTHETIC DEMONSTRATION DATA — procedurally generated fictional scene. "
    "Not real satellite imagery."
)


def _rng(seed: int) -> np.random.Generator:
    return np.random.default_rng(seed)


def _smooth_noise(seed: int, size: int, sigma: float, amp: float) -> np.ndarray:
    n = _rng(seed).normal(0, 1, (size, size))
    n = ndimage.gaussian_filter(n, sigma)
    n = (n - n.min()) / (n.max() - n.min() + 1e-9)
    return n * amp


class DemoProvider(ImageryProvider):
    name = "demo"

    def __init__(self):
        self._cache: dict[str, np.ndarray] = {}

    # ------------------------------------------------------------------ meta
    def _meta(self, year: int) -> SceneMeta:
        return SceneMeta(
            scene_id=f"DEMO-VARDAN-{year}",
            provider="DemoProvider",
            source="Procedural synthesis (seeded NumPy)",
            data_class="SYNTHETIC",
            acquisition_date=f"{year}-10-15",
            bbox=DEMO_BBOX,
            width=SIZE,
            height=SIZE,
            bands=["blue", "green", "red", "nir"],
            gsd_m=round(11_100 * (DEMO_BBOX.east - DEMO_BBOX.west) / SIZE * 4, 1),
            processing_level="synthetic-L0",
            license="CC0 — synthetic data, no restrictions",
            cloud_cover=0.0,
            notes=SYNTHETIC_NOTE,
        )

    def search(self, bbox: BBox, date_from: str | None = None,
               date_to: str | None = None) -> list[SceneMeta]:
        if not bbox.intersects(DEMO_BBOX):
            return []
        scenes = [self._meta(y) for y in DEMO_YEARS]
        if date_from:
            scenes = [s for s in scenes if s.acquisition_date >= date_from]
        if date_to:
            scenes = [s for s in scenes if s.acquisition_date <= date_to]
        return scenes

    def get_metadata(self, scene_id: str) -> SceneMeta:
        year = self._parse_year(scene_id)
        return self._meta(year)

    @staticmethod
    def _parse_year(scene_id: str) -> int:
        try:
            year = int(scene_id.rsplit("-", 1)[1])
        except (IndexError, ValueError):
            raise KeyError(f"unknown demo scene: {scene_id}")
        if year not in DEMO_YEARS:
            raise KeyError(f"no demo scene for year {year}")
        return year

    # ---------------------------------------------------------------- raster
    def get_raster(self, scene_id: str, bbox: BBox | None = None) -> np.ndarray:
        year = self._parse_year(scene_id)
        key = f"{year}"
        if key not in self._cache:
            self._cache[key] = self._synthesize(year)
        raster = self._cache[key]
        if bbox is None:
            return raster
        sub = bbox.intersection(DEMO_BBOX)
        if sub is None:
            raise ValueError("requested bbox does not intersect demo scene")
        w, s, e, n = DEMO_BBOX.west, DEMO_BBOX.south, DEMO_BBOX.east, DEMO_BBOX.north
        c0 = int((sub.west - w) / (e - w) * SIZE)
        c1 = max(c0 + 8, int((sub.east - w) / (e - w) * SIZE))
        r0 = int((n - sub.north) / (n - s) * SIZE)
        r1 = max(r0 + 8, int((n - sub.south) / (n - s) * SIZE))
        return raster[:, r0:min(r1, SIZE), c0:min(c1, SIZE)]

    def _synthesize(self, year: int) -> np.ndarray:
        """Deterministic scripted scene. t = years since 2019 (0..6)."""
        t = year - 2019
        yy, xx = np.mgrid[0:SIZE, 0:SIZE].astype(np.float64) / SIZE

        # --- land-cover fields -------------------------------------------
        # River: sinusoidal channel down the left third; narrows with t.
        river_x = 0.28 + 0.06 * np.sin(yy * 6.0)
        river_halfwidth = 0.030 - 0.0022 * t          # water loss over time
        river = np.abs(xx - river_x) < river_halfwidth
        # Oxbow pond that dries after 2022
        pond = ((xx - 0.2) ** 2 + (yy - 0.8) ** 2) < (0.0016 if t < 4 else 0.0005)
        water = river | pond

        # Forest: big patch on the right; cleared progressively from SW corner.
        forest_base = _smooth_noise(7, SIZE, 18, 1.0) > 0.45
        forest_base &= xx > 0.45
        clear_radius = 0.05 + 0.055 * t               # progressive clearing
        clearing = ((xx - 0.62) ** 2 + (yy - 0.72) ** 2) < clear_radius ** 2
        # 2023 abrupt anomaly: sudden extra clearing in the NE
        anomaly = np.zeros_like(clearing)
        if t >= 4:
            anomaly = ((xx - 0.80) ** 2 + (yy - 0.22) ** 2) < 0.006
        forest = forest_base & ~clearing & ~anomaly

        # Built-up: grid in NW that grows with t.
        built_extent = 0.16 + 0.035 * t
        in_town = (xx < built_extent + 0.18) & (yy < built_extent + 0.12) & (xx > 0.33)
        grid = ((np.floor(xx * 60) % 4 < 2.6) & (np.floor(yy * 60) % 4 < 2.6))
        built = in_town & grid & ~water
        # New linear road appears in 2022, extends after
        road = np.zeros_like(built)
        if t >= 3:
            road_len = min(1.0, 0.35 + 0.2 * (t - 3))
            road = (np.abs(yy - (0.30 + 0.25 * xx)) < 0.008) & (xx < road_len)
        built = built | road

        # --- spectra (plausible reflectance ranges, still synthetic) ------
        blue = np.full((SIZE, SIZE), 0.08)
        green = np.full((SIZE, SIZE), 0.10)
        red = np.full((SIZE, SIZE), 0.11)
        nir = np.full((SIZE, SIZE), 0.30)

        soil = ~water & ~forest & ~built
        for band, v in ((blue, 0.15), (green, 0.17), (red, 0.22), (nir, 0.30)):
            band[soil] = v
        for band, v in ((blue, 0.04), (green, 0.09), (red, 0.05), (nir, 0.45)):
            band[forest] = v
        for band, v in ((blue, 0.12), (green, 0.14), (red, 0.05), (nir, 0.03)):
            band[water] = v
        for band, v in ((blue, 0.28), (green, 0.29), (red, 0.31), (nir, 0.28)):
            band[built] = v
        # Cleared land: bright bare soil
        bare = (clearing | anomaly) & ~water & ~built & (xx > 0.45)
        for band, v in ((blue, 0.20), (green, 0.23), (red, 0.30), (nir, 0.33)):
            band[bare] = v

        # Texture + tiny inter-annual radiometric drift (deterministic)
        tex = _smooth_noise(100 + year, SIZE, 3, 0.03)
        drift = 0.004 * ((year * 7) % 5 - 2)
        stack = np.stack([blue, green, red, nir]).astype(np.float32)
        stack += tex[None, :, :].astype(np.float32) + np.float32(drift)
        return np.clip(stack, 0.0, 1.0)

    # --------------------------------------------------------------- preview
    def get_preview(self, scene_id: str, layer: str = "true_color") -> bytes:
        from app.geospatial.indices import calculate_ndvi, calculate_ndwi, builtup_indicator
        r = self.get_raster(scene_id)
        b, g, rd, nir = r[0], r[1], r[2], r[3]
        if layer == "true_color":
            rgb = np.stack([rd, g, b], axis=-1)
            rgb = np.clip(rgb * 2.6, 0, 1)
        elif layer == "false_color":
            rgb = np.clip(np.stack([nir, rd, g], axis=-1) * 2.2, 0, 1)
        elif layer == "ndvi":
            rgb = _colormap_diverging(calculate_ndvi(nir, rd), lo=-0.2, hi=0.8)
        elif layer == "ndwi":
            rgb = _colormap_diverging(calculate_ndwi(g, nir), lo=-0.6, hi=0.6, water=True)
        elif layer == "builtup":
            rgb = _colormap_heat(builtup_indicator(rd, g, b, nir))
        else:
            raise ValueError(f"unknown layer '{layer}'")
        img = Image.fromarray((rgb * 255).astype(np.uint8))
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()


def _colormap_diverging(v: np.ndarray, lo: float, hi: float, water: bool = False) -> np.ndarray:
    x = np.clip((v - lo) / (hi - lo + 1e-9), 0, 1)
    if water:  # brown -> white -> blue
        r = 0.55 + 0.45 * (1 - x) - 0.5 * np.maximum(x - 0.5, 0)
        g = 0.45 + 0.4 * (1 - np.abs(x - 0.5) * 2) * 0.5
        b_ = 0.25 + 0.75 * x
    else:      # red/brown -> yellow -> green
        r = np.clip(1.6 * (1 - x), 0, 1) * 0.8 + 0.1
        g = np.clip(1.5 * x + 0.15, 0, 1) * 0.85
        b_ = np.full_like(x, 0.14)
    return np.stack([r, g, b_], axis=-1)


def _colormap_heat(v: np.ndarray) -> np.ndarray:
    x = np.clip(v, 0, 1)
    r = np.clip(2.4 * x, 0, 1)
    g = np.clip(1.4 * x - 0.15, 0, 1)
    b_ = np.clip(0.6 - x, 0, 1) * 0.4 + 0.05
    return np.stack([r, g, b_], axis=-1)


def render_change_png(magnitude: np.ndarray, mask: np.ndarray) -> bytes:
    """Change-heatmap PNG with alpha (transparent where no change)."""
    x = np.clip(magnitude, 0, 1)
    r = np.clip(2.2 * x, 0, 1)
    g = np.clip(1.2 * x - 0.1, 0, 1) * 0.6
    b_ = np.clip(0.9 - 1.5 * x, 0, 1)
    alpha = np.where(mask, np.clip(0.35 + x, 0, 1), np.clip(x * 0.55, 0, 0.45))
    rgba = np.stack([r, g, b_, alpha], axis=-1)
    img = Image.fromarray((rgba * 255).astype(np.uint8), mode="RGBA")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()
