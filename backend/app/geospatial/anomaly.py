"""Anomaly engine — statistical outlier scoring over the scene time series.

Method (documented in docs/change-detection.md):
  1. For each consecutive scene pair, compute composite change magnitude.
  2. Aggregate per-pixel yearly deltas; compute robust z-scores of each
     pair's change statistics against the series' own distribution.
  3. Cluster high-z pixels into candidate anomaly regions.

An anomaly is a STATISTICAL outlier — explicitly NOT a claim of disaster,
crime, or any human cause. Scores are real computed z-scores.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from app.geospatial.change import ChangeDetectionEngine
from app.geospatial.geometry import BBox
from app.providers.base import ImageryProvider


@dataclass
class Anomaly:
    rank: int
    period: str
    z_score: float
    level: str                      # LOW | MEDIUM | HIGH
    change_type: str
    area_km2: float
    centroid_lonlat: tuple[float, float]
    bbox_lonlat: list[float]
    magnitude: float
    note: str = ("Statistically anomalous change relative to this region's own "
                 "temporal baseline. Not a claim about cause.")


def _level(z: float) -> str:
    if z >= 2.5: return "HIGH"
    if z >= 1.5: return "MEDIUM"
    return "LOW"


def find_anomalies(provider: ImageryProvider, bbox: BBox,
                   engine: ChangeDetectionEngine | None = None,
                   top_k: int = 8) -> dict:
    engine = engine or ChangeDetectionEngine()
    scenes = provider.get_timeseries(bbox)
    if len(scenes) < 3:
        return {"anomalies": [], "baseline": None,
                "note": "Need at least 3 scenes to establish a temporal baseline."}

    pair_results = []
    for s0, s1 in zip(scenes, scenes[1:]):
        a = provider.get_raster(s0.scene_id, bbox)
        b = provider.get_raster(s1.scene_id, bbox)
        res = engine.run(a, b, bbox, method="composite")
        pair_results.append((f"{s0.acquisition_date} → {s1.acquisition_date}", res))

    # Baseline: distribution of per-region (magnitude * area) across all pairs
    scores = []
    for period, res in pair_results:
        for r in res.regions:
            scores.append(r.mean_magnitude * np.sqrt(max(r.area_km2, 1e-6)))
    if not scores:
        return {"anomalies": [], "baseline": None, "note": "No change regions detected in series."}
    med = float(np.median(scores))
    mad = float(np.median(np.abs(np.array(scores) - med))) or 1e-6
    robust_sigma = 1.4826 * mad

    anomalies: list[Anomaly] = []
    for period, res in pair_results:
        for r in res.regions:
            s = r.mean_magnitude * np.sqrt(max(r.area_km2, 1e-6))
            z = (s - med) / robust_sigma
            if z < 1.0:
                continue
            anomalies.append(Anomaly(
                rank=0, period=period, z_score=round(float(z), 2), level=_level(z),
                change_type=r.change_type, area_km2=r.area_km2,
                centroid_lonlat=r.centroid_lonlat, bbox_lonlat=r.bbox_lonlat,
                magnitude=r.mean_magnitude,
            ))
    anomalies.sort(key=lambda a: a.z_score, reverse=True)
    anomalies = anomalies[:top_k]
    for i, a in enumerate(anomalies, 1):
        a.rank = i
    return {
        "anomalies": anomalies,
        "baseline": {"median_score": round(med, 4), "robust_sigma": round(robust_sigma, 4),
                     "sample_size": len(scores), "method": "median/MAD robust z-score"},
        "pairs_analyzed": len(pair_results),
        "note": "Anomaly = statistical outlier vs this region's own change baseline. "
                "No causal claim is made.",
    }


def trend_projection(values: list[float], dates: list[str], horizon: int = 2) -> dict:
    """Linear least-squares trend + projection with residual-based uncertainty.

    MODEL PREDICTION — NOT OBSERVATION. Returned with explicit uncertainty
    band (±2 RMSE of the fit residuals) and the fit diagnostics.
    """
    if len(values) < 3:
        return {"error": "Need at least 3 observations to fit a trend."}
    years = np.array([int(d[:4]) for d in dates], dtype=float)
    v = np.array(values, dtype=float)
    slope, intercept = np.polyfit(years, v, 1)
    fitted = slope * years + intercept
    rmse = float(np.sqrt(np.mean((v - fitted) ** 2)))
    ss_res = float(np.sum((v - fitted) ** 2))
    ss_tot = float(np.sum((v - v.mean()) ** 2)) or 1e-12
    r2 = 1 - ss_res / ss_tot
    future_years = [int(years[-1]) + i for i in range(1, horizon + 1)]
    proj = [{"year": y,
             "projected": round(float(slope * y + intercept), 5),
             "lower": round(float(slope * y + intercept - 2 * rmse), 5),
             "upper": round(float(slope * y + intercept + 2 * rmse), 5)}
            for y in future_years]
    return {
        "kind": "PREDICTED",
        "method": "ordinary least squares linear trend",
        "slope_per_year": round(float(slope), 6),
        "r_squared": round(r2, 4),
        "rmse": round(rmse, 5),
        "projection": proj,
        "disclaimer": "MODEL PREDICTION, NOT OBSERVATION. Linear extrapolation assumes "
                      "the historical trend continues; uncertainty band is ±2·RMSE of fit "
                      "residuals and does not capture regime changes.",
    }
