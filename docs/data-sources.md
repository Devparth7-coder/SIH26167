# Data sources

## DemoProvider — SYNTHETIC DEMONSTRATION DATA

- Seven annual scenes (2019–2025), 256×256 px, 4 bands (B, G, R, NIR), values in [0,1].
- Fully deterministic (seeded NumPy) → reproducible analyses.
- Scripted story: river narrowing (water loss), progressive forest clearing (vegetation
  loss), growing built-up grid, a linear road-like feature from 2022, and an abrupt 2023
  clearing (the demo anomaly).
- Every scene's metadata contains `data_class="SYNTHETIC"` and the notes string
  "SYNTHETIC DEMONSTRATION DATA — procedurally generated fictional scene."
- License: CC0. The bbox coincides with real coordinates near Delhi purely to give the
  basemap context; the scenes do **not** depict the real place.

## LocalRasterProvider — user-supplied OBSERVED data

- Reads GeoTIFF/COG via rasterio (optional dependency; provider reports unavailable
  without it — it never fakes availability).
- `backend/data/local/manifest.json` declares per-scene: path, acquisition_date, bbox,
  band_indices (1-based, B/G/R/NIR order), reflectance scale, gsd, processing level,
  license, source. Example entry:

```json
[
  {
    "scene_id": "S2A_MSIL2A_20240115_T43RGM_subset",
    "path": "s2_20240115.tif",
    "acquisition_date": "2024-01-15",
    "bbox": [77.10, 28.50, 77.30, 28.70],
    "band_indices": [1, 2, 3, 4],
    "scale": 10000,
    "gsd_m": 10,
    "processing_level": "L2A",
    "license": "Copernicus Sentinel data — free, full and open",
    "source": "ESA Copernicus Sentinel-2, downloaded via Copernicus Data Space"
  }
]
```

## STACProvider — public catalogs (Sentinel-2, Landsat)

- Configured via `ORBITAL_STAC_API_URL` (e.g. `https://earth-search.aws.element84.com/v1`,
  collection `sentinel-2-l2a`).
- `search()` POSTs a standard STAC Item Search and returns real catalog metadata
  (datetime, gsd, cloud cover, license, asset hrefs) labelled OBSERVED.
- On network failure the provider records `last_error` and returns `[]` — surfaced in
  `/api/providers`. Nothing is fabricated.
- Full COG windowed raster reads are on the research roadmap (requires rasterio with
  HTTP range requests); currently the provider supplies metadata + preview asset URLs.

## Licenses of external services used by the frontend

- Basemap tiles: © OpenStreetMap contributors (ODbL); attribution rendered on the map.
- Optional geocoding: OSM Nominatim (ODbL), attributed per result; a built-in offline
  gazetteer of public-domain city coordinates keeps search working without network.
