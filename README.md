# ORBITAL EYE

**AI Earth Observation & Investigation System** — *"Don't just observe Earth. Investigate it."*

A research prototype for SIH26167 ("SatQuery AI — A Vision-Language Assistant for Remote
Sensing"): a geospatial intelligence platform that lets you explore imagery, compare
locations across time, detect change, investigate anomalies, ask grounded questions, and
produce evidence-backed reports.

```
OBSERVE → COMPARE → DETECT → INVESTIGATE → EXPLAIN → PREDICT → REPORT
```

## Scientific honesty — the core product feature

Every output carries an evidence-class badge and the system never blurs them:

| Badge | Meaning |
|---|---|
| `OBSERVED` | Raw sensor/catalog data with full provenance |
| `DERIVED` | Deterministic measurement computed from rasters (NDVI, NDWI, areas, statistics) |
| `DETECTED` | Output of a detection algorithm (segmented change regions) |
| `AI DETECTED` | Vision model/adapter output, with its score basis stated |
| `INFERRED` | Hypothesis consistent with evidence — never asserted as fact |
| `PREDICTED` | Model extrapolation with an uncertainty band — never observation |
| `SYNTHETIC` | Clearly-labelled demonstration data |

The demo dataset ("Vardan Basin") is **SYNTHETIC DEMONSTRATION DATA** — seven
deterministic, procedurally generated annual scenes (2019–2025) with a scripted
land-cover story. It is labelled as such in every scene's metadata, every report, and the
UI header. No real satellite data is fabricated anywhere.

## Quick start (no external services required)

```bash
# backend
cd backend
pip install -r requirements.txt
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000

# frontend (second terminal)
cd frontend
npm install
npm run dev          # http://localhost:3000  (proxies /api → backend)
```

## Docker deployment (frontend + backend + worker + PostGIS + Redis + MinIO)

```bash
cp .env.example .env       # edit passwords!
cd infra
docker compose up --build
```

## Tests

```bash
cd backend && python -m pytest tests -q     # 47 tests
cd frontend && npm run typecheck && npm run build
```

## The 60-second demo

1. Open **/explore** → the map opens on the demo study area. Switch layers
   (True Color / NDVI / NDWI / Built-up), scrub the 2019–2025 timeline.
2. Shift-drag a box → **"What happened here?"**
3. On **/investigate**, watch the *live agent trace* stream (SSE) as
   Vegetation → Geo → Change → Vision → Temporal → Evidence → Report agents run
   real computations (every duration in the trace is a real measurement).
4. Explore Findings / Evidence (click an item → its region highlights on the map) /
   Trace (click an event → real inputs/outputs) / Report (export MD/JSON/CSV/GeoJSON).
5. Ask the grounded assistant: *"How has vegetation changed and why?"* — it answers only
   from computed metrics and cites evidence IDs; unanswerable questions get an honest
   *"I cannot determine this reliably from the available imagery."*
6. **/anomaly** → "Scan region" ranks statistical outliers (median/MAD z-scores) across
   the whole series; the scripted 2023 clearing surfaces as a high anomaly.
7. **/research** → run a method-comparison experiment (5 change-detection baselines,
   real runtimes) and export CSV.

## Repository layout

```
backend/
  app/
    api/routes/      REST + SSE endpoints
    agents/          multi-agent investigation orchestrator + real execution trace
    geospatial/      geometry/CRS math, NDVI/NDWI/built-up indices,
                     ChangeDetectionEngine, anomaly engine, trend projection
    vision/          VisionAnalysisEngine with adapters (heuristic / optional CLIP)
    providers/       ImageryProvider abstraction: Demo, LocalRaster (GeoTIFF/COG), STAC
    reports/         structured Markdown/JSON report generator
    services/        geocoding, grounded assistant
    models/ schemas/ core/  SQLAlchemy, Pydantic, config/db
    workers/         background job runner (Redis queue, Docker)
  tests/             47 tests: geometry, CRS, indices, change detection, providers,
                     anomalies, API contract, honesty labels
frontend/            Next.js + TypeScript + Tailwind + MapLibre GL
docs/                architecture, data sources, pipeline, AI system, change detection,
                     evaluation, limitations, deployment
infra/               docker-compose (frontend/backend/worker/postgis/redis/minio)
```

## Real-data paths

- **LocalRasterProvider** — drop GeoTIFF/COG files + `manifest.json` into
  `backend/data/local` (requires `rasterio`); data is served as `OBSERVED` with declared
  provenance and license.
- **STACProvider** — set `ORBITAL_STAC_API_URL` to a public STAC endpoint (e.g. Earth
  Search Sentinel-2 L2A). Search returns real catalog metadata; when offline it returns
  an empty result with the failure reason — never fabricated scenes.

See `docs/` for architecture, methods, evaluation and limitations. Features that are not
implemented are listed under "Research roadmap" in Settings — there are no fake buttons.
