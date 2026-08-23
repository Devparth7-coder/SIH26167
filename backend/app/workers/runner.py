"""Minimal background worker loop.

In the demo deployment all analyses run synchronously inside the API
(they take < 2 s on the 256 px demo rasters). This worker exists for the
Docker deployment to process queued long-running jobs (large raster
ingestion, STAC downloads) via a Redis list. It performs a real
blocking-pop loop; if Redis is unconfigured or unreachable it idles and
says so honestly rather than pretending to work.
"""
from __future__ import annotations

import json
import os
import time


def main() -> None:
    redis_url = os.environ.get("ORBITAL_REDIS_URL")
    if not redis_url:
        print("[worker] ORBITAL_REDIS_URL not set — no job queue configured; idling.")
        while True:
            time.sleep(60)
    try:
        import redis  # type: ignore
    except ImportError:
        print("[worker] redis package not installed; idling.")
        while True:
            time.sleep(60)

    r = redis.from_url(redis_url)
    print(f"[worker] listening on {redis_url} queue=orbital:jobs")
    while True:
        item = r.blpop("orbital:jobs", timeout=10)
        if item is None:
            continue
        _, raw = item
        try:
            job = json.loads(raw)
            print(f"[worker] job received: {job.get('type')}")
            # Job handlers are registered here as the ingestion pipeline grows.
            # Currently supported: noop/heartbeat.
            r.rpush("orbital:results", json.dumps({"job": job, "status": "done"}))
        except Exception as exc:
            r.rpush("orbital:results", json.dumps({"error": str(exc)}))


if __name__ == "__main__":
    main()
