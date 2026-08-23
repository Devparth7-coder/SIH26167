"""Geometry & CRS utilities.

These are exact, well-known formulas (WGS84 <-> Web Mercator, spherical area).
When pyproj is installed the same operations can be delegated to it; the
built-in math keeps demo mode dependency-free. All outputs are DERIVED values.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

EARTH_RADIUS_M = 6_371_008.8  # mean radius (IUGG)
WEB_MERCATOR_MAX_LAT = 85.05112878


@dataclass(frozen=True)
class BBox:
    """Geographic bounding box in EPSG:4326 (lon/lat degrees)."""
    west: float
    south: float
    east: float
    north: float

    def validate(self) -> None:
        if not (-180 <= self.west <= 180 and -180 <= self.east <= 180):
            raise ValueError("longitude out of range")
        if not (-90 <= self.south <= 90 and -90 <= self.north <= 90):
            raise ValueError("latitude out of range")
        if self.west >= self.east or self.south >= self.north:
            raise ValueError("degenerate bounding box")

    @property
    def center(self) -> tuple[float, float]:
        return ((self.west + self.east) / 2, (self.south + self.north) / 2)

    def as_list(self) -> list[float]:
        return [self.west, self.south, self.east, self.north]

    def intersects(self, other: "BBox") -> bool:
        return not (
            self.east < other.west or self.west > other.east
            or self.north < other.south or self.south > other.north
        )

    def intersection(self, other: "BBox") -> "BBox | None":
        if not self.intersects(other):
            return None
        return BBox(
            max(self.west, other.west), max(self.south, other.south),
            min(self.east, other.east), min(self.north, other.north),
        )

    def to_geojson(self) -> dict:
        w, s, e, n = self.west, self.south, self.east, self.north
        return {
            "type": "Polygon",
            "coordinates": [[[w, s], [e, s], [e, n], [w, n], [w, s]]],
        }


def lonlat_to_web_mercator(lon: float, lat: float) -> tuple[float, float]:
    """EPSG:4326 -> EPSG:3857."""
    lat = max(min(lat, WEB_MERCATOR_MAX_LAT), -WEB_MERCATOR_MAX_LAT)
    x = math.radians(lon) * EARTH_RADIUS_M
    y = math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)) * EARTH_RADIUS_M
    return x, y


def web_mercator_to_lonlat(x: float, y: float) -> tuple[float, float]:
    """EPSG:3857 -> EPSG:4326."""
    lon = math.degrees(x / EARTH_RADIUS_M)
    lat = math.degrees(2 * math.atan(math.exp(y / EARTH_RADIUS_M)) - math.pi / 2)
    return lon, lat


def haversine_m(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    """Great-circle distance in metres."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_M * math.asin(math.sqrt(a))


def bbox_area_km2(bbox: BBox) -> float:
    """Spherical-cap approximation of bbox area — accurate for small extents."""
    lat_m = haversine_m(bbox.west, bbox.south, bbox.west, bbox.north)
    mid_lat = (bbox.south + bbox.north) / 2
    lon_m = haversine_m(bbox.west, mid_lat, bbox.east, mid_lat)
    return (lat_m * lon_m) / 1e6


def pixel_area_km2(bbox: BBox, width: int, height: int) -> float:
    return bbox_area_km2(bbox) / (width * height)


def pixel_to_lonlat(bbox: BBox, width: int, height: int, col: float, row: float) -> tuple[float, float]:
    """Raster pixel (col,row; row 0 = north edge) -> lon/lat of pixel center."""
    lon = bbox.west + (col + 0.5) / width * (bbox.east - bbox.west)
    lat = bbox.north - (row + 0.5) / height * (bbox.north - bbox.south)
    return lon, lat
