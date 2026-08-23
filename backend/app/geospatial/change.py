"""ChangeDetectionEngine — modular baseline change detection.

Every method here is a real computation on the input rasters. Outputs are
DERIVED (index differences, region statistics) or DETECTED (segmented
change regions). Classification of change type is a documented heuristic
with an explicit uncertainty note — never presented as ground truth.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy import ndimage

from app.geospatial.geometry import BBox, pixel_area_km2, pixel_to_lonlat
from app.geospatial.indices import calculate_ndvi, calculate_ndwi, builtup_indicator


@dataclass
class ChangeRegion:
    region_id: int
    change_type: str            # heuristic label
    pixel_count: int
    area_km2: float
    centroid_lonlat: tuple[float, float]
    bbox_lonlat: list[float]
    mean_magnitude: float
    ndvi_delta: float
    ndwi_delta: float
    builtup_delta: float
    classification_note: str = (
        "Change-type label is a spectral heuristic, not a validated land-cover "
        "classification. Verify against imagery."
    )


@dataclass
class ChangeResult:
    method: str
    magnitude: np.ndarray               # per-pixel change magnitude [0,1]
    mask: np.ndarray                    # boolean significant-change mask
    regions: list[ChangeRegion]
    stats: dict = field(default_factory=dict)


class ChangeDetectionEngine:
    """Baseline change detection between two co-registered 4-band rasters.

    Band order convention: (blue, green, red, nir), float arrays in [0, 1].
    """

    METHODS = ("pixel_difference", "ndvi_difference", "ndwi_difference", "ssim", "composite")

    def __init__(self, threshold: float = 0.18, min_region_pixels: int = 24):
        self.threshold = threshold
        self.min_region_pixels = min_region_pixels

    # ---------------- core computations ----------------

    @staticmethod
    def calculate_difference(a: np.ndarray, b: np.ndarray) -> np.ndarray:
        """Mean absolute per-band difference, in [0,1]."""
        return np.clip(np.mean(np.abs(b.astype(np.float64) - a.astype(np.float64)), axis=0), 0, 1)

    @staticmethod
    def ndvi_difference(a: np.ndarray, b: np.ndarray) -> np.ndarray:
        return calculate_ndvi(b[3], b[2]) - calculate_ndvi(a[3], a[2])

    @staticmethod
    def ndwi_difference(a: np.ndarray, b: np.ndarray) -> np.ndarray:
        return calculate_ndwi(b[1], b[3]) - calculate_ndwi(a[1], a[3])

    @staticmethod
    def ssim_map(a: np.ndarray, b: np.ndarray, win: int = 7) -> np.ndarray:
        """Structural dissimilarity (1 - SSIM) on the luminance of both scenes."""
        la = np.mean(a[:3], axis=0)
        lb = np.mean(b[:3], axis=0)
        c1, c2 = 0.01 ** 2, 0.03 ** 2
        mu_a = ndimage.uniform_filter(la, win)
        mu_b = ndimage.uniform_filter(lb, win)
        var_a = ndimage.uniform_filter(la * la, win) - mu_a ** 2
        var_b = ndimage.uniform_filter(lb * lb, win) - mu_b ** 2
        cov = ndimage.uniform_filter(la * lb, win) - mu_a * mu_b
        ssim = ((2 * mu_a * mu_b + c1) * (2 * cov + c2)) / (
            (mu_a ** 2 + mu_b ** 2 + c1) * (var_a + var_b + c2)
        )
        return np.clip((1 - ssim) / 2, 0, 1)

    def composite_magnitude(self, a: np.ndarray, b: np.ndarray) -> np.ndarray:
        """Weighted blend of pixel, NDVI, NDWI and structural change."""
        pd = self.calculate_difference(a, b)
        nd = np.abs(self.ndvi_difference(a, b)) / 2
        wd = np.abs(self.ndwi_difference(a, b)) / 2
        sd = self.ssim_map(a, b)
        return np.clip(0.35 * pd + 0.25 * nd + 0.2 * wd + 0.2 * sd, 0, 1)

    # ---------------- region detection & classification ----------------

    def detect_regions(self, magnitude: np.ndarray, a: np.ndarray, b: np.ndarray,
                       bbox: BBox) -> tuple[np.ndarray, list[ChangeRegion]]:
        mask = magnitude > self.threshold
        mask = ndimage.binary_opening(mask, structure=np.ones((3, 3)))
        labeled, n = ndimage.label(mask)
        h, w = magnitude.shape
        px_km2 = pixel_area_km2(bbox, w, h)

        d_ndvi = self.ndvi_difference(a, b)
        d_ndwi = self.ndwi_difference(a, b)
        d_bu = builtup_indicator(b[2], b[1], b[0], b[3]) - builtup_indicator(a[2], a[1], a[0], a[3])

        regions: list[ChangeRegion] = []
        for i in range(1, n + 1):
            sel = labeled == i
            count = int(sel.sum())
            if count < self.min_region_pixels:
                mask[sel] = False
                continue
            rows, cols = np.nonzero(sel)
            cy, cx = float(rows.mean()), float(cols.mean())
            lon, lat = pixel_to_lonlat(bbox, w, h, cx, cy)
            wlon, nlat = pixel_to_lonlat(bbox, w, h, float(cols.min()), float(rows.min()))
            elon, slat = pixel_to_lonlat(bbox, w, h, float(cols.max()), float(rows.max()))
            nd, wd_, bu = float(d_ndvi[sel].mean()), float(d_ndwi[sel].mean()), float(d_bu[sel].mean())
            regions.append(ChangeRegion(
                region_id=len(regions) + 1,
                change_type=self.classify_change(nd, wd_, bu),
                pixel_count=count,
                area_km2=round(count * px_km2, 4),
                centroid_lonlat=(round(lon, 6), round(lat, 6)),
                bbox_lonlat=[round(v, 6) for v in (wlon, slat, elon, nlat)],
                mean_magnitude=round(float(magnitude[sel].mean()), 4),
                ndvi_delta=round(nd, 4),
                ndwi_delta=round(wd_, 4),
                builtup_delta=round(bu, 4),
            ))
        regions.sort(key=lambda r: r.mean_magnitude * r.area_km2, reverse=True)
        for idx, r in enumerate(regions, start=1):
            r.region_id = idx
        return mask, regions

    @staticmethod
    def classify_change(ndvi_delta: float, ndwi_delta: float, builtup_delta: float) -> str:
        """Heuristic change-type label from index deltas (documented in docs/change-detection.md)."""
        candidates = {
            "vegetation_loss": max(0.0, -ndvi_delta),
            "vegetation_gain": max(0.0, ndvi_delta),
            "water_gain": max(0.0, ndwi_delta),
            "water_loss": max(0.0, -ndwi_delta),
            "builtup_increase": max(0.0, builtup_delta),
        }
        label, score = max(candidates.items(), key=lambda kv: kv[1])
        return label if score > 0.05 else "unclassified_change"

    # ---------------- entry point ----------------

    def run(self, a: np.ndarray, b: np.ndarray, bbox: BBox,
            method: str = "composite") -> ChangeResult:
        if a.shape != b.shape:
            raise ValueError(f"raster shapes differ: {a.shape} vs {b.shape}")
        if method not in self.METHODS:
            raise ValueError(f"unknown method '{method}'; options: {self.METHODS}")

        if method == "pixel_difference":
            mag = self.calculate_difference(a, b)
        elif method == "ndvi_difference":
            mag = np.abs(self.ndvi_difference(a, b)) / 2
        elif method == "ndwi_difference":
            mag = np.abs(self.ndwi_difference(a, b)) / 2
        elif method == "ssim":
            mag = self.ssim_map(a, b)
        else:
            mag = self.composite_magnitude(a, b)

        mask, regions = self.detect_regions(mag, a, b, bbox)
        h, w = mag.shape
        stats = {
            "method": method,
            "threshold": self.threshold,
            "changed_fraction": round(float(mask.mean()), 5),
            "changed_area_km2": round(float(mask.sum()) * pixel_area_km2(bbox, w, h), 4),
            "mean_magnitude": round(float(mag.mean()), 5),
            "max_magnitude": round(float(mag.max()), 5),
            "region_count": len(regions),
            "ndvi_mean_delta": round(float(self.ndvi_difference(a, b).mean()), 5),
            "ndwi_mean_delta": round(float(self.ndwi_difference(a, b).mean()), 5),
        }
        return ChangeResult(method=method, magnitude=mag, mask=mask, regions=regions, stats=stats)
