# Deployment

## Local development (zero external services)

```bash
cd backend
pip install -r requirements.txt
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
# tests
python -m pytest tests -q

cd ../frontend
npm install
npm run dev            # http://localhost:3000, /api proxied to :8000
```

## Docker Compose (full stack)

```bash
cp .env.example .env       # CHANGE the default passwords
cd infra
docker compose up --build
# frontend  :3000   backend :8000   minio console :9001
```

Services: frontend (Next.js), backend (FastAPI), worker (Redis queue consumer),
postgres (postgis/postgis:16-3.4), redis, minio.

## PostGIS notes

Demo mode stores geometries as GeoJSON (SQLite-compatible). Against Postgres, the same
models run unchanged; to move hot columns to native PostGIS geometry:

```sql
CREATE EXTENSION IF NOT EXISTS postgis;
ALTER TABLE annotations ADD COLUMN geom geometry(Geometry, 4326);
UPDATE annotations SET geom = ST_SetSRID(ST_GeomFromGeoJSON(geometry::text), 4326);
CREATE INDEX annotations_geom_idx ON annotations USING GIST (geom);
```

Schema management: `Base.metadata.create_all` bootstraps the demo; introduce Alembic
before any production schema evolution.

## Security checklist implemented

- Secrets only via environment (`ORBITAL_*`); `.env` git-ignored; `.env.example` has
  placeholders only.
- Optional `ORBITAL_API_KEY` guard on all mutating endpoints.
- Per-IP sliding-window rate limiting.
- Strict Pydantic validation on every request body (bbox ranges, ISO dates, GeoJSON
  geometry types, length limits).
- SQLAlchemy ORM → parameterized queries throughout.
- Upload size limit configuration (`ORBITAL_MAX_UPLOAD_MB`) for the local-raster path.
- CORS open in dev; restrict via reverse proxy in production.
