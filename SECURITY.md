# Security Policy

**Project:** ORBITAL EYE — AI Earth Observation & Investigation System (SIH26167)
**Security owner / maintainer:** Dev Parth ([@Devparth7-coder](https://github.com/Devparth7-coder))
**Status:** Research prototype — not yet hardened for hostile production environments.

---

## Reporting a vulnerability

Please report vulnerabilities **privately** — do not open a public issue for
exploitable bugs.

1. **Preferred:** GitHub → repository **Security** tab → **"Report a vulnerability"**
   (private advisory to the maintainer).
2. **Alternative:** open a GitHub issue titled `[SECURITY] contact request`
   *without technical details*, and the maintainer (Dev Parth) will arrange a
   private channel.

Please include: affected endpoint/component, reproduction steps or PoC, impact
assessment, and suggested fix if known.

| Stage | Target |
|---|---|
| Acknowledgement | within 72 hours |
| Triage & severity assessment | within 7 days |
| Fix or documented mitigation | within 30 days for HIGH/CRITICAL |
| Credit | reporters credited in release notes unless anonymity requested |

## Supported versions

| Version | Supported |
|---|---|
| `main` branch (latest) | ✅ security fixes |
| anything older | ❌ upgrade to `main` |

## Scope

**In scope**
- FastAPI backend (`backend/app/**`): API endpoints, SSE stream, file/manifest
  handling, provider integrations (STAC/local raster), report exports.
- Next.js frontend (`frontend/src/**`): XSS, injection via rendered
  investigation/report content, proxy configuration.
- Deployment configuration (`infra/docker-compose.yml`, `render.yaml`,
  Dockerfiles, `.env.example`).

**Out of scope**
- Vulnerabilities in third-party services (OpenStreetMap tiles/Nominatim,
  public STAC APIs, Render/Docker infrastructure) — report those upstream.
- The synthetic demo dataset (it contains no sensitive data by construction).
- Denial of service by exceeding the documented rate limits on a free-tier
  deployment.

## Security measures currently implemented

- **Secrets:** environment-only configuration (`ORBITAL_*` prefix); no secrets
  in code; `.env` is git-ignored; `.env.example` ships placeholders only.
- **Authentication:** optional API-key guard (`ORBITAL_API_KEY`) on all
  mutating endpoints (POST/PUT/DELETE). Empty key = open demo mode.
- **Rate limiting:** per-IP sliding-window limiter
  (`ORBITAL_RATE_LIMIT_PER_MINUTE`, default 240/min).
- **Input validation:** strict Pydantic schemas on every request body — bbox
  range/ordering checks, ISO-date validation, GeoJSON geometry type
  whitelist, string length limits.
- **SQL injection:** SQLAlchemy ORM with parameterized queries throughout; no
  raw SQL string interpolation.
- **File handling:** local rasters are read only from the declared data
  directory via an explicit manifest; upload size ceiling
  (`ORBITAL_MAX_UPLOAD_MB`).
- **Output honesty controls:** AI/derived outputs are labelled and evidence-
  linked, which also limits injection of fabricated content into reports.

## Known limitations (prototype — documented, not hidden)

These are acknowledged gaps appropriate for a research prototype; treat them
as hardening TODOs before any production use:

1. No user authentication/authorization system (only the optional API key);
   production requires OIDC/SSO, per-object authorization and audit logging.
2. CORS is permissive in development mode; restrict via reverse proxy in
   production.
3. Rate limiting is in-memory per instance — use an edge/WAF limiter when
   horizontally scaled.
4. SQLite demo storage has no encryption at rest; use managed Postgres with
   TLS in production.
5. In-memory artifact cache (change heatmaps) is unauthenticated by artifact
   ID (UUID-random, non-enumerable, but ephemeral).
6. Dependency scanning/SBOM generation is not yet wired into CI.

## Responsible disclosure

Good-faith security research against your **own deployment** of this software
is welcome. Do not test against third-party deployments without permission.
Do not access, modify or exfiltrate data that is not yours. The maintainer
commits to not pursuing action against researchers acting in good faith under
this policy.

---
*Maintained by Dev Parth. Last reviewed: 2026-08-23.*
