"""Location search.

1. Coordinate parsing ("28.61, 77.21" / "28.61 N 77.21 E") — exact.
2. Built-in offline gazetteer of major cities (verifiable public-domain
   coordinates, rounded to 2 decimals) so demo mode works with no network.
3. Optional online geocoding via OSM Nominatim when the network allows —
   results are labelled with their source; failures return honestly.
"""
from __future__ import annotations

import re

import httpx

# Public-domain coordinates (approximate city centers, 2-dp precision).
GAZETTEER: list[dict] = [
    {"name": "Delhi, India", "lat": 28.61, "lon": 77.21},
    {"name": "Mumbai, India", "lat": 19.08, "lon": 72.88},
    {"name": "Bengaluru, India", "lat": 12.97, "lon": 77.59},
    {"name": "Chennai, India", "lat": 13.08, "lon": 80.27},
    {"name": "Kolkata, India", "lat": 22.57, "lon": 88.36},
    {"name": "Hyderabad, India", "lat": 17.39, "lon": 78.49},
    {"name": "London, United Kingdom", "lat": 51.51, "lon": -0.13},
    {"name": "New York, USA", "lat": 40.71, "lon": -74.01},
    {"name": "Tokyo, Japan", "lat": 35.68, "lon": 139.69},
    {"name": "Paris, France", "lat": 48.86, "lon": 2.35},
    {"name": "Cairo, Egypt", "lat": 30.04, "lon": 31.24},
    {"name": "São Paulo, Brazil", "lat": -23.55, "lon": -46.63},
    {"name": "Sydney, Australia", "lat": -33.87, "lon": 151.21},
    {"name": "Nairobi, Kenya", "lat": -1.29, "lon": 36.82},
    {"name": "Singapore", "lat": 1.35, "lon": 103.82},
    {"name": "Dubai, UAE", "lat": 25.20, "lon": 55.27},
    {"name": "Vardan Basin (DEMO — synthetic study area)", "lat": 28.61, "lon": 77.21,
     "demo": True},
]

COORD_RE = re.compile(
    r"^\s*(-?\d+(?:\.\d+)?)\s*°?\s*([NnSs])?\s*[,;/ ]\s*(-?\d+(?:\.\d+)?)\s*°?\s*([EeWw])?\s*$")


def parse_coordinates(q: str) -> dict | None:
    m = COORD_RE.match(q)
    if not m:
        return None
    lat, ns, lon, ew = float(m.group(1)), m.group(2), float(m.group(3)), m.group(4)
    if ns and ns.lower() == "s":
        lat = -abs(lat)
    if ew and ew.lower() == "w":
        lon = -abs(lon)
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    return {"name": f"Coordinates {lat:.4f}, {lon:.4f}", "lat": lat, "lon": lon,
            "source": "coordinate input (exact)"}


def search_location(q: str, allow_network: bool = True) -> list[dict]:
    coord = parse_coordinates(q)
    if coord:
        return [coord]
    ql = q.lower().strip()
    hits = [{**g, "source": "built-in gazetteer (offline)"}
            for g in GAZETTEER if ql in g["name"].lower()]
    if hits:
        return hits[:8]
    if allow_network:
        try:
            r = httpx.get("https://nominatim.openstreetmap.org/search",
                          params={"q": q, "format": "json", "limit": 5},
                          headers={"User-Agent": "orbital-eye-research-prototype"},
                          timeout=6.0)
            r.raise_for_status()
            return [{"name": it["display_name"], "lat": float(it["lat"]),
                     "lon": float(it["lon"]),
                     "source": "OSM Nominatim (© OpenStreetMap contributors, ODbL)"}
                    for it in r.json()][:8]
        except Exception:
            pass
    return []
