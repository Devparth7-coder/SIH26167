# Architecture

```
                    ORBITAL EYE
                         |
              +----------+----------+
              |                     |
         EXPLORATION            INVESTIGATION
       (Next.js frontend)     (multi-agent backend)
      /explore /timeline       /investigate /anomaly
              |                     |
              +----------+----------+
                         |
                 GEOSPATIAL ENGINE  (backend/app/geospatial)
          geometry.py   indices.py   change.py   anomaly.py
                         |
                 IMAGERY PROVIDERS  (backend/app/providers)
          DemoProvider | LocalRasterProvider | STACProvider
                         |
                 AI REASONING LAYER (backend/app/agents, vision)
     VisionAgent  ChangeAgent  VegetationAgent  GeoAgent  TemporalAgent
                         |
                  EVIDENCE ENGINE  (build_evidence: claim → evidence links)
                         |
                  REPORT GENERATOR (backend/app/reports)
```

## Request flow: "What happened here?"

1. Frontend opens `GET /api/investigate/stream` (SSE).
2. `InvestigationOrchestrator.plan()` is emitted first (`plan` event).
3. The orchestrator runs in a worker thread; every `Trace.step()` completion pushes a
   `trace` SSE event with **real** timestamps, durations, inputs and summarized outputs.
4. Agents execute in order: locate scenes → load & verify registration → Vegetation
   (NDVI) → Geo (NDWI, built-up, spatial stats) → Change (composite detection +
   segmentation) → Vision (adapter) → Temporal (series + OLS trend) → Evidence →
   Hypotheses → Confidence → Report.
5. Final `report_generated` event carries the full investigation payload; the change
   heatmap is rendered server-side to a PNG artifact.
6. Investigation + report persist to the database.

## Honesty layer

- `SceneMeta.data_class` ∈ {OBSERVED, SYNTHETIC} flows from providers into every response.
- Every agent output dict carries a `kind` field (DERIVED / DETECTED / AI DETECTED /
  INFERRED / PREDICTED) which the frontend renders as badges.
- Confidence is component-wise (model score with stated basis, data quality, temporal
  coverage, evidence strength) and explicitly must not be collapsed into one number.

## Storage

- Demo mode: SQLite; heatmap artifacts in-memory.
- Docker: PostgreSQL + PostGIS (postgis/postgis image), Redis job queue, MinIO object
  storage. Geometry columns are stored as GeoJSON in demo mode; the PostGIS migration
  path is documented in deployment.md.

## Frontend

Next.js 14 (app router, TypeScript, Tailwind). MapLibre GL renders the map with a
desaturated OSM base; imagery previews are draped as georeferenced image sources.
The `/api/*` path is proxied to the backend so the browser never needs to reach
another origin. State badges (`Badge.tsx`) implement the evidence-class system.
