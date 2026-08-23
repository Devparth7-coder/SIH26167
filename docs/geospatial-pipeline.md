# Geospatial pipeline

## Coordinate handling (backend/app/geospatial/geometry.py)

- All API geometries are EPSG:4326 (lon/lat). Web-Mercator (EPSG:3857) conversion uses
  the exact spherical formulas with the standard ±85.05113° clamp.
- Distances: haversine on the IUGG mean radius (6371008.8 m).
- Areas: spherical approximation — bbox height (haversine along a meridian) × width at
  the mid-latitude. Accurate to <0.5% for extents under ~1°; adequacy and error behavior
  are covered by tests against known values (Delhi–Mumbai distance, 1° equatorial cell).
- Pixel ↔ lon/lat mapping assumes north-up rasters on the scene bbox grid.
- When `pyproj`/`rasterio` are installed (LocalRasterProvider), their CRS machinery is
  used for file I/O; the built-in math keeps demo mode dependency-free.

## Ingestion pipeline (LocalRasterProvider path)

```
DATA SOURCE (GeoTIFF/COG + manifest.json)
 ↓ VALIDATION            file exists, manifest schema, band count
 ↓ METADATA EXTRACTION   dates, bbox, gsd, license from manifest + rasterio tags
 ↓ CRS CHECK             rasterio transform; windowed reads via from_bounds
 ↓ NORMALIZATION         reflectance scaling (default 1/10000, Sentinel-2 L2A style)
 ↓ PREVIEW GENERATION    server-side PNG rendering per layer
 ↓ STORAGE               SQLite/PostGIS records; MinIO for artifacts (Docker)
 ↓ ANALYSIS              same engines as demo data
```

## Performance decisions

- Full-resolution rasters never reach the browser: the backend renders PNG previews and
  change heatmaps server-side and serves them with cache headers; MapLibre drapes them
  as georeferenced images.
- Demo rasters are 256×256 to keep every analysis interactive (<2 s for a full
  7-scene investigation); the provider interface supports windowed reads (`bbox`
  argument) so larger COGs are only read for the requested region.
- Larger jobs are designed to go through the Redis-backed worker (infra provisioned;
  handlers grow with the ingestion pipeline — see workers/runner.py).
