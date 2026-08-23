import numpy as np
import pytest

from app.geospatial.change import ChangeDetectionEngine
from app.geospatial.geometry import BBox
from app.geospatial.anomaly import find_anomalies, trend_projection
from app.providers.demo import DemoProvider, DEMO_BBOX
from app.providers.registry import get_registry


@pytest.fixture(scope="module")
def demo():
    return DemoProvider()


def test_demo_search_labels_synthetic(demo):
    scenes = demo.search(DEMO_BBOX)
    assert len(scenes) == 7
    assert all(s.data_class == "SYNTHETIC" for s in scenes)
    assert all("SYNTHETIC" in s.notes for s in scenes)


def test_demo_search_outside_region_empty(demo):
    assert demo.search(BBox(0, 0, 1, 1)) == []


def test_demo_date_filtering(demo):
    scenes = demo.search(DEMO_BBOX, date_from="2021-01-01", date_to="2023-12-31")
    years = sorted(int(s.acquisition_date[:4]) for s in scenes)
    assert years == [2021, 2022, 2023]


def test_demo_raster_shape_and_range(demo):
    r = demo.get_raster("DEMO-VARDAN-2021")
    assert r.shape == (4, 256, 256)
    assert r.dtype == np.float32
    assert float(r.min()) >= 0 and float(r.max()) <= 1


def test_demo_deterministic(demo):
    a = demo.get_raster("DEMO-VARDAN-2022")
    b = DemoProvider().get_raster("DEMO-VARDAN-2022")
    assert np.array_equal(a, b)


def test_demo_unknown_scene_raises(demo):
    with pytest.raises(KeyError):
        demo.get_metadata("DEMO-VARDAN-1999")


def test_demo_subwindow(demo):
    sub = BBox(77.18, 28.58, 77.22, 28.62)
    r = demo.get_raster("DEMO-VARDAN-2021", sub)
    assert r.shape[0] == 4 and r.shape[1] < 256 and r.shape[2] < 256


def test_previews_render(demo):
    for layer in ("true_color", "false_color", "ndvi", "ndwi", "builtup"):
        png = demo.get_preview("DEMO-VARDAN-2023", layer)
        assert png[:8] == b"\x89PNG\r\n\x1a\n"
    with pytest.raises(ValueError):
        demo.get_preview("DEMO-VARDAN-2023", "nonexistent_layer")


def test_change_engine_detects_scripted_story(demo):
    a = demo.get_raster("DEMO-VARDAN-2019")
    b = demo.get_raster("DEMO-VARDAN-2025")
    res = ChangeDetectionEngine().run(a, b, DEMO_BBOX, method="composite")
    assert res.stats["region_count"] >= 1
    assert res.stats["changed_area_km2"] > 0
    # scripted vegetation loss must appear
    assert res.stats["ndvi_mean_delta"] < 0
    types = {r.change_type for r in res.regions}
    assert types & {"vegetation_loss", "builtup_increase", "water_loss", "unclassified_change"}


def test_change_engine_identical_scenes_no_change(demo):
    a = demo.get_raster("DEMO-VARDAN-2021")
    res = ChangeDetectionEngine().run(a, a.copy(), DEMO_BBOX)
    assert res.stats["region_count"] == 0
    assert res.stats["changed_fraction"] == 0


def test_change_engine_shape_mismatch(demo):
    a = demo.get_raster("DEMO-VARDAN-2021")
    with pytest.raises(ValueError):
        ChangeDetectionEngine().run(a, a[:, :100, :100], DEMO_BBOX)


def test_change_engine_unknown_method(demo):
    a = demo.get_raster("DEMO-VARDAN-2021")
    with pytest.raises(ValueError):
        ChangeDetectionEngine().run(a, a, DEMO_BBOX, method="magic")


def test_all_methods_run(demo):
    a = demo.get_raster("DEMO-VARDAN-2020")
    b = demo.get_raster("DEMO-VARDAN-2024")
    for m in ChangeDetectionEngine.METHODS:
        res = ChangeDetectionEngine().run(a, b, DEMO_BBOX, method=m)
        assert res.magnitude.shape == (256, 256)


def test_anomaly_engine(demo):
    out = find_anomalies(demo, DEMO_BBOX)
    assert out["pairs_analyzed"] == 6
    assert out["baseline"]["method"] == "median/MAD robust z-score"
    assert len(out["anomalies"]) >= 1
    for a in out["anomalies"]:
        assert a.level in {"LOW", "MEDIUM", "HIGH"}
        assert "Not a claim about cause" in a.note


def test_trend_projection_labelled_predicted():
    proj = trend_projection([0.5, 0.45, 0.4, 0.35], ["2019-01-01", "2020-01-01",
                                                     "2021-01-01", "2022-01-01"])
    assert proj["kind"] == "PREDICTED"
    assert proj["slope_per_year"] < 0
    assert "NOT OBSERVATION" in proj["disclaimer"]
    assert proj["projection"][0]["lower"] <= proj["projection"][0]["projected"]


def test_trend_projection_insufficient_data():
    assert "error" in trend_projection([0.5, 0.4], ["2019-01-01", "2020-01-01"])


def test_registry_resolution():
    reg = get_registry()
    assert reg.resolve("DEMO-VARDAN-2021").name == "demo"
    assert reg.resolve("stac:S2B_x").name == "stac"
    status = {p["name"]: p for p in reg.all_status()}
    assert status["demo"]["available"] is True
    assert "SYNTHETIC" in status["demo"]["detail"]
