"""Analysis routes: change detection, investigation (SSE), anomalies,
assistant, experiments, annotations, reports, exports."""
from __future__ import annotations

import csv
import io
import json
import uuid

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.geospatial.anomaly import find_anomalies
from app.geospatial.change import ChangeDetectionEngine
from app.geospatial.geometry import BBox
from app.models.models import Annotation, Experiment, Investigation, Report
from app.providers.demo import render_change_png
from app.providers.registry import get_registry
from app.schemas.schemas import (AnalyzeChangeRequest, AnnotationIn, AnomalyRequest,
                                 ExperimentRequest, InvestigateRequest)
from app.services.assistant import answer_question
from app.agents.orchestrator import InvestigationOrchestrator

router = APIRouter()

# In-memory artefact cache (PNG heatmaps, full arrays). Persisted records go to DB.
_ARTIFACTS: dict[str, bytes] = {}
_INVESTIGATIONS: dict[str, dict] = {}


def _resolve_provider(bbox: BBox):
    reg = get_registry()
    scenes = reg.search_all(bbox)
    if not scenes:
        raise HTTPException(404, "No imagery available for this region from any provider. "
                                 "In demo mode, use the Vardan Basin demo region "
                                 "(bbox ~ [77.16, 28.56, 77.26, 28.66]).")
    return reg.resolve(scenes[0].scene_id)


def _pick_scene(provider, bbox: BBox, date: str) -> str:
    scenes = provider.get_timeseries(bbox)
    if not scenes:
        raise HTTPException(404, "no scenes for region")
    return min(scenes, key=lambda s: abs(_ord(s.acquisition_date) - _ord(date))).scene_id


def _ord(d: str) -> int:
    y, m, dd = (int(x) for x in d.split("-")[:3])
    return y * 372 + m * 31 + dd


# ------------------------------------------------------------- change
@router.post("/analyze/change")
def analyze_change(req: AnalyzeChangeRequest):
    bbox = BBox(req.bbox.west, req.bbox.south, req.bbox.east, req.bbox.north)
    provider = _resolve_provider(bbox)
    sa = _pick_scene(provider, bbox, req.date_a)
    sb = _pick_scene(provider, bbox, req.date_b)
    if sa == sb:
        raise HTTPException(422, "Both dates resolve to the same scene; widen the period.")
    a = provider.get_raster(sa, bbox)
    b = provider.get_raster(sb, bbox)
    engine = ChangeDetectionEngine()
    try:
        res = engine.run(a, b, bbox, method=req.method)
    except ValueError as e:
        raise HTTPException(422, str(e))
    art_id = uuid.uuid4().hex[:12]
    _ARTIFACTS[art_id] = render_change_png(res.magnitude, res.mask)
    return {
        "kind": "DETECTED",
        "scene_a": provider.get_metadata(sa).provenance(),
        "scene_b": provider.get_metadata(sb).provenance(),
        "stats": res.stats,
        "regions": [vars(r) for r in res.regions],
        "heatmap_url": f"/api/artifacts/{art_id}.png",
        "note": "Change magnitude and regions are computed from the rasters above. "
                "Change-type labels are spectral heuristics.",
    }


@router.get("/artifacts/{art_id}.png")
def artifact(art_id: str):
    if art_id not in _ARTIFACTS:
        raise HTTPException(404, "artifact expired or unknown")
    return Response(_ARTIFACTS[art_id], media_type="image/png")


# -------------------------------------------------------- investigate
@router.post("/investigate")
def investigate(req: InvestigateRequest, db: Session = Depends(get_db)):
    bbox = BBox(req.bbox.west, req.bbox.south, req.bbox.east, req.bbox.north)
    provider = _resolve_provider(bbox)
    orch = InvestigationOrchestrator(provider)
    try:
        result = orch.run(bbox, req.date_a, req.date_b)
    except ValueError as e:
        raise HTTPException(422, str(e))
    arrays = result.pop("change_arrays")
    art_id = uuid.uuid4().hex[:12]
    _ARTIFACTS[art_id] = render_change_png(arrays["magnitude"], arrays["mask"])
    result["heatmap_url"] = f"/api/artifacts/{art_id}.png"
    _INVESTIGATIONS[result["investigation_id"]] = result
    db.add(Investigation(
        investigation_id=result["investigation_id"], bbox=json.dumps(bbox.as_list()),
        date_a=req.date_a, date_b=req.date_b, provider=provider.name,
        result={k: v for k, v in result.items() if k not in ("trace",)},
    ))
    db.add(Report(investigation_id=result["investigation_id"],
                  markdown=result["report"]["markdown"],
                  summary=result["report"]["summary"]))
    db.commit()
    return result


@router.get("/investigations")
def list_investigations(db: Session = Depends(get_db)):
    rows = db.query(Investigation).order_by(Investigation.created_at.desc()).limit(50).all()
    return {"investigations": [
        {"investigation_id": r.investigation_id, "bbox": json.loads(r.bbox),
         "date_a": r.date_a, "date_b": r.date_b, "provider": r.provider,
         "created_at": r.created_at.isoformat()} for r in rows]}


@router.get("/investigations/{inv_id}")
def get_investigation(inv_id: str, db: Session = Depends(get_db)):
    if inv_id in _INVESTIGATIONS:
        return _INVESTIGATIONS[inv_id]
    row = db.query(Investigation).filter_by(investigation_id=inv_id).first()
    if not row:
        raise HTTPException(404, "unknown investigation")
    return row.result


# ----------------------------------------------------------- anomalies
@router.post("/anomalies")
def anomalies(req: AnomalyRequest):
    bbox = BBox(req.bbox.west, req.bbox.south, req.bbox.east, req.bbox.north)
    provider = _resolve_provider(bbox)
    out = find_anomalies(provider, bbox)
    out["anomalies"] = [vars(a) for a in out["anomalies"]]
    out["provider"] = provider.name
    out["data_class"] = ("SYNTHETIC" if provider.name == "demo" else "OBSERVED")
    return out


# ----------------------------------------------------------- assistant
@router.post("/assistant/ask")
def ask(body: dict):
    question = str(body.get("question", "")).strip()
    inv_id = body.get("investigation_id")
    if not question or len(question) > 1000:
        raise HTTPException(422, "question required (1–1000 chars)")
    inv = _INVESTIGATIONS.get(inv_id) if inv_id else None
    if inv is None and _INVESTIGATIONS:
        inv = list(_INVESTIGATIONS.values())[-1]
    bbox = BBox(*inv["bbox"]) if inv else BBox(77.16, 28.56, 77.26, 28.66)
    provider = _resolve_provider(bbox)
    return answer_question(question, provider, bbox, inv)


# ---------------------------------------------------------- experiments
@router.post("/experiments")
def create_experiment(req: ExperimentRequest, db: Session = Depends(get_db)):
    bbox = BBox(req.bbox.west, req.bbox.south, req.bbox.east, req.bbox.north)
    provider = _resolve_provider(bbox)
    sa = _pick_scene(provider, bbox, req.date_a)
    sb = _pick_scene(provider, bbox, req.date_b)
    a = provider.get_raster(sa, bbox)
    b = provider.get_raster(sb, bbox)
    engine = ChangeDetectionEngine()
    import time as _t
    results = []
    for m in req.methods:
        if m not in engine.METHODS:
            raise HTTPException(422, f"unknown method '{m}'; options {engine.METHODS}")
        t0 = _t.monotonic()
        r = engine.run(a, b, bbox, method=m)
        results.append({"method": m,
                        "runtime_ms": round((_t.monotonic() - t0) * 1000, 1),
                        "changed_area_km2": r.stats["changed_area_km2"],
                        "changed_fraction": r.stats["changed_fraction"],
                        "region_count": r.stats["region_count"],
                        "mean_magnitude": r.stats["mean_magnitude"]})
    exp = Experiment(name=req.name, bbox=json.dumps(bbox.as_list()),
                     date_a=req.date_a, date_b=req.date_b,
                     methods=req.methods, results=results)
    db.add(exp); db.commit(); db.refresh(exp)
    return {"id": exp.id, "name": exp.name, "scene_a": sa, "scene_b": sb,
            "results": results,
            "note": "Scores are per-method outputs on the same scene pair; no method is "
                    "assumed to be ground truth."}


@router.get("/experiments")
def list_experiments(db: Session = Depends(get_db)):
    rows = db.query(Experiment).order_by(Experiment.created_at.desc()).limit(50).all()
    return {"experiments": [
        {"id": r.id, "name": r.name, "bbox": json.loads(r.bbox), "date_a": r.date_a,
         "date_b": r.date_b, "methods": r.methods, "results": r.results,
         "created_at": r.created_at.isoformat()} for r in rows]}


# ---------------------------------------------------------- annotations
@router.post("/annotations")
def create_annotation(a: AnnotationIn, db: Session = Depends(get_db)):
    row = Annotation(label=a.label, kind=a.kind, geometry=a.geometry, notes=a.notes)
    db.add(row); db.commit(); db.refresh(row)
    return {"id": row.id, "label": row.label}


@router.get("/annotations")
def list_annotations(db: Session = Depends(get_db)):
    rows = db.query(Annotation).order_by(Annotation.created_at.desc()).limit(200).all()
    return {"type": "FeatureCollection", "features": [
        {"type": "Feature", "id": r.id, "geometry": r.geometry,
         "properties": {"label": r.label, "kind": r.kind, "notes": r.notes,
                        "created_at": r.created_at.isoformat()}} for r in rows]}


@router.delete("/annotations/{ann_id}")
def delete_annotation(ann_id: int, db: Session = Depends(get_db)):
    row = db.get(Annotation, ann_id)
    if not row:
        raise HTTPException(404, "unknown annotation")
    db.delete(row); db.commit()
    return {"deleted": ann_id}


# -------------------------------------------------------------- reports
@router.get("/reports")
def list_reports(db: Session = Depends(get_db)):
    rows = db.query(Report).order_by(Report.created_at.desc()).limit(50).all()
    return {"reports": [{"id": r.id, "investigation_id": r.investigation_id,
                         "summary": r.summary, "created_at": r.created_at.isoformat()}
                        for r in rows]}


@router.get("/reports/{inv_id}/export")
def export_report(inv_id: str, fmt: str = "markdown", db: Session = Depends(get_db)):
    row = db.query(Report).filter_by(investigation_id=inv_id).first()
    if not row:
        raise HTTPException(404, "unknown report")
    if fmt == "markdown":
        return Response(row.markdown, media_type="text/markdown",
                        headers={"Content-Disposition": f"attachment; filename={inv_id}.md"})
    if fmt == "json":
        inv = _INVESTIGATIONS.get(inv_id)
        payload = inv if inv else {"summary": row.summary, "markdown": row.markdown}
        safe = {k: v for k, v in payload.items() if k != "change_arrays"}
        return Response(json.dumps(safe, indent=2, default=str),
                        media_type="application/json",
                        headers={"Content-Disposition": f"attachment; filename={inv_id}.json"})
    if fmt == "csv":
        inv = _INVESTIGATIONS.get(inv_id)
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["region_id", "change_type", "area_km2", "mean_magnitude",
                    "centroid_lon", "centroid_lat", "ndvi_delta", "ndwi_delta"])
        if inv:
            for r in inv["change"]["regions"]:
                w.writerow([r["region_id"], r["change_type"], r["area_km2"],
                            r["mean_magnitude"], r["centroid_lonlat"][0],
                            r["centroid_lonlat"][1], r["ndvi_delta"], r["ndwi_delta"]])
        return Response(buf.getvalue(), media_type="text/csv",
                        headers={"Content-Disposition": f"attachment; filename={inv_id}.csv"})
    if fmt == "geojson":
        inv = _INVESTIGATIONS.get(inv_id)
        feats = []
        if inv:
            for r in inv["change"]["regions"]:
                w_, s_, e_, n_ = r["bbox_lonlat"]
                feats.append({"type": "Feature",
                              "geometry": {"type": "Polygon", "coordinates":
                                           [[[w_, s_], [e_, s_], [e_, n_], [w_, n_], [w_, s_]]]},
                              "properties": {k: r[k] for k in
                                             ("region_id", "change_type", "area_km2",
                                              "mean_magnitude")}})
        return Response(json.dumps({"type": "FeatureCollection", "features": feats}, indent=2),
                        media_type="application/geo+json",
                        headers={"Content-Disposition": f"attachment; filename={inv_id}.geojson"})
    raise HTTPException(422, "fmt must be markdown|json|csv|geojson")


# --------------------------------------------------- investigate (SSE stream)
@router.get("/investigate/stream")
def investigate_stream(west: float, south: float, east: float, north: float,
                       date_a: str, date_b: str, db: Session = Depends(get_db)):
    """Server-Sent Events: streams real trace events as agents execute."""
    try:
        bbox = BBox(west, south, east, north); bbox.validate()
    except ValueError as e:
        raise HTTPException(422, str(e))
    provider = _resolve_provider(bbox)
    orch = InvestigationOrchestrator(provider)

    def gen():
        import queue, threading
        q: queue.Queue = queue.Queue()
        holder: dict = {}

        def on_event(ev: dict):
            q.put(("trace", ev))

        def run():
            try:
                holder["result"] = orch.run(bbox, date_a, date_b, on_event=on_event)
            except Exception as exc:
                holder["error"] = str(exc)
            finally:
                q.put(("__done__", None))

        yield _sse("analysis_started", {"bbox": bbox.as_list(),
                                        "period": [date_a, date_b],
                                        "provider": provider.name})
        yield _sse("plan", {"plan": orch.plan(bbox, date_a, date_b)})
        threading.Thread(target=run, daemon=True).start()
        while True:
            kind, payload = q.get()
            if kind == "__done__":
                break
            yield _sse("trace", payload)
        if "error" in holder:
            yield _sse("analysis_failed", {"error": holder["error"]})
            return
        res = holder["result"]
        arrays = res.pop("change_arrays", None)
        if arrays is not None:
            art_id = uuid.uuid4().hex[:12]
            _ARTIFACTS[art_id] = render_change_png(arrays["magnitude"], arrays["mask"])
            res["heatmap_url"] = f"/api/artifacts/{art_id}.png"
        _INVESTIGATIONS[res["investigation_id"]] = res
        from app.core.db import SessionLocal
        sdb = SessionLocal()
        try:
            sdb.add(Investigation(
                investigation_id=res["investigation_id"], bbox=json.dumps(bbox.as_list()),
                date_a=date_a, date_b=date_b, provider=provider.name,
                result={k: v for k, v in res.items() if k != "trace"}))
            sdb.add(Report(investigation_id=res["investigation_id"],
                           markdown=res["report"]["markdown"],
                           summary=res["report"]["summary"]))
            sdb.commit()
        finally:
            sdb.close()
        yield _sse("report_generated", res)

    return StreamingResponse(gen(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache"})


def _sse(event: str, data) -> str:
    return f"event: {event}\ndata: {json.dumps(data, default=str)}\n\n"
