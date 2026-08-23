import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.core.db import init_db

init_db()
client = TestClient(app)

DEMO = {"west": 77.16, "south": 28.56, "east": 77.26, "north": 28.66}


def test_health():
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "online"
    assert any(p["name"] == "demo" and p["available"] for p in body["components"]["providers"])


def test_scenes_listing_and_provenance():
    r = client.get("/api/scenes", params={**DEMO})
    assert r.status_code == 200
    body = r.json()
    assert body["count"] == 7
    scene = body["scenes"][0]
    assert scene["data_class"] == "SYNTHETIC"
    p = client.get(f"/api/scenes/{scene['scene_id']}/provenance")
    assert p.status_code == 200
    assert p.json()["license"]


def test_scenes_invalid_bbox_rejected():
    r = client.get("/api/scenes", params={"west": 10, "south": 0, "east": 5, "north": 1})
    assert r.status_code == 422


def test_empty_region_honest():
    r = client.get("/api/scenes", params={"west": 0, "south": 0, "east": 1, "north": 1})
    assert r.status_code == 200 and r.json()["count"] == 0


def test_preview_layers():
    r = client.get("/api/scenes/DEMO-VARDAN-2023/preview.png", params={"layer": "ndvi"})
    assert r.status_code == 200 and r.headers["content-type"] == "image/png"
    r = client.get("/api/scenes/DEMO-VARDAN-2023/preview.png", params={"layer": "bogus"})
    assert r.status_code == 422


def test_search_coordinates_and_gazetteer():
    r = client.get("/api/search", params={"q": "28.6139, 77.2090"})
    assert r.status_code == 200
    hit = r.json()["results"][0]
    assert abs(hit["lat"] - 28.6139) < 1e-6
    r = client.get("/api/search", params={"q": "delhi"})
    assert any("Delhi" in h["name"] for h in r.json()["results"])


def test_analyze_change():
    r = client.post("/api/analyze/change", json={
        "bbox": DEMO, "date_a": "2019-10-15", "date_b": "2025-10-15",
        "method": "composite"})
    assert r.status_code == 200
    body = r.json()
    assert body["kind"] == "DETECTED"
    assert body["stats"]["region_count"] >= 1
    art = client.get(body["heatmap_url"])
    assert art.status_code == 200 and art.headers["content-type"] == "image/png"


def test_analyze_change_same_scene_rejected():
    r = client.post("/api/analyze/change", json={
        "bbox": DEMO, "date_a": "2021-10-15", "date_b": "2021-10-16"})
    assert r.status_code == 422


def test_analyze_change_invalid_date():
    r = client.post("/api/analyze/change", json={
        "bbox": DEMO, "date_a": "not-a-date", "date_b": "2025-10-15"})
    assert r.status_code == 422


def test_analyze_change_no_imagery():
    r = client.post("/api/analyze/change", json={
        "bbox": {"west": 0, "south": 0, "east": 1, "north": 1},
        "date_a": "2019-10-15", "date_b": "2025-10-15"})
    assert r.status_code == 404


@pytest.fixture(scope="module")
def investigation():
    r = client.post("/api/investigate", json={
        "bbox": DEMO, "date_a": "2021-10-15", "date_b": "2025-10-15"})
    assert r.status_code == 200
    return r.json()


def test_investigation_structure(investigation):
    inv = investigation
    assert inv["investigation_id"].startswith("INV-")
    assert len(inv["trace"]) >= 10
    assert all(ev["status"] == "done" for ev in inv["trace"])
    assert all(ev["duration_ms"] is not None for ev in inv["trace"])
    assert inv["vegetation"]["kind"] == "DERIVED"
    assert inv["vision"]["kind"] == "AI DETECTED"
    assert inv["hypotheses"]
    assert inv["evidence"]
    kinds = {e["kind"] for e in inv["evidence"]}
    assert kinds <= {"OBSERVED", "DERIVED", "DETECTED", "AI DETECTED", "INFERRED", "PREDICTED"}


def test_investigation_confidence_components(investigation):
    c = investigation["confidence"]
    for key in ("model_score", "data_quality", "temporal_coverage", "evidence_strength"):
        assert key in c
    assert "must not be combined" in c["note"]


def test_investigation_report_labels(investigation):
    md = investigation["report"]["markdown"]
    assert "SYNTHETIC DEMONSTRATION DATA" in md
    assert "DATA SOURCE" in md and "MODEL USED" in md and "LIMITATIONS" in md
    assert "PREDICTED (NOT OBSERVATION)" in md


def test_report_exports(investigation):
    inv_id = investigation["investigation_id"]
    for fmt, ctype in [("markdown", "text/markdown"), ("json", "application/json"),
                       ("csv", "text/csv"), ("geojson", "application/geo+json")]:
        r = client.get(f"/api/reports/{inv_id}/export", params={"fmt": fmt})
        assert r.status_code == 200, fmt
        assert ctype in r.headers["content-type"]
    assert client.get(f"/api/reports/{inv_id}/export", params={"fmt": "docx"}).status_code == 422


def test_assistant_grounded_answers(investigation):
    r = client.post("/api/assistant/ask", json={
        "question": "How has vegetation changed and why?",
        "investigation_id": investigation["investigation_id"]})
    assert r.status_code == 200
    body = r.json()
    assert body["kind"] == "GROUNDED"
    assert "DERIVED" in body["answer"]
    assert "INFERRED" in body["answer"]


def test_assistant_refuses_unanswerable(investigation):
    r = client.post("/api/assistant/ask", json={
        "question": "zzzz qqqq xyzabc",
        "investigation_id": investigation["investigation_id"]})
    assert "cannot determine this reliably" in r.json()["answer"]


def test_anomalies_endpoint():
    r = client.post("/api/anomalies", json={"bbox": DEMO})
    assert r.status_code == 200
    body = r.json()
    assert body["data_class"] == "SYNTHETIC"
    assert body["anomalies"]
    assert "No causal claim" in body["note"]


def test_experiments():
    r = client.post("/api/experiments", json={
        "name": "Method comparison", "bbox": DEMO,
        "date_a": "2019-10-15", "date_b": "2025-10-15",
        "methods": ["pixel_difference", "ndvi_difference", "composite"]})
    assert r.status_code == 200
    res = r.json()["results"]
    assert len(res) == 3
    assert all(x["runtime_ms"] > 0 for x in res)
    lst = client.get("/api/experiments")
    assert lst.json()["experiments"]


def test_annotations_crud():
    geom = {"type": "Polygon", "coordinates":
            [[[77.2, 28.6], [77.21, 28.6], [77.21, 28.61], [77.2, 28.61], [77.2, 28.6]]]}
    r = client.post("/api/annotations", json={
        "label": "clearing area", "kind": "polygon", "geometry": geom, "notes": "test"})
    assert r.status_code == 200
    ann_id = r.json()["id"]
    fc = client.get("/api/annotations").json()
    assert any(f["id"] == ann_id for f in fc["features"])
    assert client.delete(f"/api/annotations/{ann_id}").status_code == 200
    assert client.delete(f"/api/annotations/{ann_id}").status_code == 404


def test_annotation_invalid_geometry_rejected():
    r = client.post("/api/annotations", json={
        "label": "bad", "kind": "polygon",
        "geometry": {"type": "LineString", "coordinates": []}})
    assert r.status_code == 422
