# Change detection

`ChangeDetectionEngine` (backend/app/geospatial/change.py) implements five baselines on
co-registered 4-band rasters (B, G, R, NIR in [0,1]):

| Method | Definition |
|---|---|
| `pixel_difference` | mean absolute per-band difference |
| `ndvi_difference` | |ΔNDVI| / 2, NDVI = (NIR−RED)/(NIR+RED) |
| `ndwi_difference` | |ΔNDWI| / 2, NDWI = (G−NIR)/(G+NIR) (McFeeters 1996) |
| `ssim` | structural dissimilarity (1−SSIM)/2 on luminance, 7×7 uniform windows |
| `composite` | 0.35·pixel + 0.25·NDVI + 0.20·NDWI + 0.20·SSIM |

Pipeline: magnitude map → threshold (default 0.18) → 3×3 binary opening →
connected-component labelling → minimum-region filter (24 px) → per-region statistics
(area via spherical pixel-area approximation, centroid/bbox in EPSG:4326).

## Change-type classification — a documented heuristic

Each region is labelled by the largest index delta among:
vegetation_loss/gain (−/+ΔNDVI), water_loss/gain (∓ΔNDWI), builtup_increase (+Δbuiltup),
with a 0.05 minimum, else `unclassified_change`. Every region carries a
`classification_note` stating this is a spectral heuristic, not validated land cover.

## Built-up indicator

True NDBI needs SWIR, which 4-band data lacks. We use a documented heuristic:
`(1−NDVI⁺)·(1−NDWI⁺)·min(1, 1.6·brightness)` — labelled "DERIVED (heuristic)" in all
outputs and reports.

## Anomaly engine

For each consecutive scene pair, run composite detection; score each region
`s = magnitude · √area`; compute robust z-scores against the median/MAD of all scores in
the series (σ* = 1.4826·MAD). Levels: LOW ≥ 1.0, MEDIUM ≥ 1.5, HIGH ≥ 2.5. An anomaly is
a statistical outlier vs the region's own temporal baseline — the API and UI repeat that
no causal claim is made.

## Prediction

Ordinary least squares on annual vegetation fraction, projected 2 years with a ±2·RMSE
residual band, R² and slope reported. Always labelled PREDICTED / "NOT OBSERVATION" with
a disclaimer that linear extrapolation cannot capture regime changes.

## Known limitations

- Thresholds (0.18 magnitude; NDVI 0.35; NDWI 0.15) are conventional but scene-dependent.
- No radiometric normalization beyond index formulations; illumination drift can
  contribute to apparent change (stated in every report's limitations section).
- Registration is verified only by grid identity (same shape/bbox); real multi-sensor
  co-registration is on the roadmap.
