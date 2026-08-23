import math

import numpy as np
import pytest

from app.geospatial.geometry import (BBox, bbox_area_km2, haversine_m,
                                     lonlat_to_web_mercator, web_mercator_to_lonlat,
                                     pixel_to_lonlat)
from app.geospatial.indices import calculate_ndvi, calculate_ndwi, builtup_indicator


def test_bbox_validation():
    BBox(0, 0, 1, 1).validate()
    with pytest.raises(ValueError):
        BBox(1, 0, 0, 1).validate()      # west >= east
    with pytest.raises(ValueError):
        BBox(-200, 0, 1, 1).validate()   # lon out of range
    with pytest.raises(ValueError):
        BBox(0, 95, 1, 96).validate()    # lat out of range


def test_bbox_intersection():
    a = BBox(0, 0, 10, 10)
    b = BBox(5, 5, 15, 15)
    inter = a.intersection(b)
    assert inter == BBox(5, 5, 10, 10)
    assert a.intersection(BBox(20, 20, 30, 30)) is None
    # touching edges count as intersecting (closed boxes)
    assert a.intersects(BBox(10, 0, 20, 10))


def test_web_mercator_roundtrip():
    for lon, lat in [(0, 0), (77.209, 28.6139), (-122.4, 37.77), (179.9, -84.9)]:
        x, y = lonlat_to_web_mercator(lon, lat)
        lon2, lat2 = web_mercator_to_lonlat(x, y)
        assert math.isclose(lon, lon2, abs_tol=1e-9)
        assert math.isclose(lat, lat2, abs_tol=1e-9)


def test_haversine_known_distance():
    # Delhi -> Mumbai ≈ 1150-1170 km (great-circle)
    d = haversine_m(77.209, 28.6139, 72.8777, 19.076)
    assert 1_100_000 < d < 1_200_000


def test_bbox_area_reasonable():
    # 1-degree square at equator ≈ 111.19² km² ≈ 12363 km²
    area = bbox_area_km2(BBox(0, -0.5, 1, 0.5))
    assert 12_000 < area < 12_700


def test_pixel_to_lonlat_corners():
    bbox = BBox(0, 0, 10, 10)
    lon, lat = pixel_to_lonlat(bbox, 10, 10, 0, 0)
    assert math.isclose(lon, 0.5) and math.isclose(lat, 9.5)
    lon, lat = pixel_to_lonlat(bbox, 10, 10, 9, 9)
    assert math.isclose(lon, 9.5) and math.isclose(lat, 0.5)


def test_ndvi_bounds_and_signs():
    nir = np.array([[0.5, 0.1]]); red = np.array([[0.1, 0.5]])
    ndvi = calculate_ndvi(nir, red)
    assert ndvi[0, 0] > 0.6 and ndvi[0, 1] < -0.6
    assert np.all(ndvi <= 1) and np.all(ndvi >= -1)


def test_ndvi_zero_division_safe():
    ndvi = calculate_ndvi(np.zeros((2, 2)), np.zeros((2, 2)))
    assert np.all(np.isfinite(ndvi))


def test_ndwi_water_positive():
    green = np.array([[0.14]]); nir = np.array([[0.03]])
    assert calculate_ndwi(green, nir)[0, 0] > 0.5


def test_builtup_indicator_range():
    r = g = b = np.full((4, 4), 0.3); nir = np.full((4, 4), 0.28)
    bu = builtup_indicator(r, g, b, nir)
    assert np.all((bu >= 0) & (bu <= 1))
    # vegetation should score low
    bu_veg = builtup_indicator(np.full((2, 2), 0.05), np.full((2, 2), 0.09),
                               np.full((2, 2), 0.04), np.full((2, 2), 0.45))
    assert float(bu_veg.mean()) < 0.1
