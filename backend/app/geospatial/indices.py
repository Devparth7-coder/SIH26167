"""Spectral indices — DERIVED products computed from raster bands.

Formulas are the standard published definitions. Outputs are labelled
DERIVED throughout the API; they are measurements computed from imagery,
not AI interpretations.
"""
from __future__ import annotations

import numpy as np

EPS = 1e-9


def calculate_ndvi(nir: np.ndarray, red: np.ndarray) -> np.ndarray:
    """NDVI = (NIR - RED) / (NIR + RED), clipped to [-1, 1]."""
    nir = nir.astype(np.float64)
    red = red.astype(np.float64)
    ndvi = (nir - red) / np.maximum(nir + red, EPS)
    return np.clip(ndvi, -1.0, 1.0)


def calculate_ndwi(green: np.ndarray, nir: np.ndarray) -> np.ndarray:
    """NDWI (McFeeters 1996) = (GREEN - NIR) / (GREEN + NIR), clipped to [-1, 1]."""
    green = green.astype(np.float64)
    nir = nir.astype(np.float64)
    ndwi = (green - nir) / np.maximum(green + nir, EPS)
    return np.clip(ndwi, -1.0, 1.0)


def builtup_indicator(red: np.ndarray, green: np.ndarray, blue: np.ndarray,
                      nir: np.ndarray) -> np.ndarray:
    """Heuristic built-up indicator in [0, 1].

    NOTE: true NDBI requires a SWIR band which is not always available.
    This is a documented HEURISTIC combining low NDVI, low NDWI and high
    visible brightness. It is labelled DERIVED (heuristic) in the API and
    must not be presented as a calibrated land-cover classification.
    """
    ndvi = calculate_ndvi(nir, red)
    ndwi = calculate_ndwi(green, nir)
    brightness = (red.astype(np.float64) + green + blue) / 3.0
    score = (1 - np.clip(ndvi, 0, 1)) * (1 - np.clip(ndwi, 0, 1)) * np.clip(brightness * 1.6, 0, 1)
    return np.clip(score, 0.0, 1.0)


def summarize_index(index: np.ndarray) -> dict:
    """Basic statistics for a derived index array."""
    return {
        "mean": float(np.mean(index)),
        "std": float(np.std(index)),
        "min": float(np.min(index)),
        "max": float(np.max(index)),
        "p10": float(np.percentile(index, 10)),
        "p90": float(np.percentile(index, 90)),
    }
