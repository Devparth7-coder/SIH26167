"""Multi-agent investigation orchestrator.

Each agent is a real unit of computation with explicit inputs/outputs:

  VisionAgent      — runs the configured VisionAnalysisEngine adapter
  ChangeAgent      — runs ChangeDetectionEngine between the two dates
  VegetationAgent  — NDVI before/after + per-year vegetation fraction series
  GeoAgent         — spatial statistics: area, clustering, proximity signals
  TemporalAgent    — full time-series metrics + OLS trend (PREDICTED, labelled)
  EvidenceAgent    — assembles every claim→evidence link with kind labels
  ReportAgent      — renders the structured report (Markdown + JSON)

The orchestrator records an execution trace (timestamped events with
inputs/outputs/duration/status) that the frontend replays live. Nothing
in the trace is simulated: timestamps and durations are real.
"""
from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field, asdict
from typing import Any, Callable

import numpy as np

from app.geospatial.anomaly import trend_projection
from app.geospatial.change import ChangeDetectionEngine
from app.geospatial.geometry import BBox, bbox_area_km2, haversine_m
from app.geospatial.indices import calculate_ndvi, calculate_ndwi, summarize_index, builtup_indicator
from app.providers.base import ImageryProvider
from app.vision.engine import get_vision_adapter


@dataclass
class TraceEvent:
    seq: int
    t_offset_s: float
    agent: str
    event: str
    status: str                    # running | done | failed | skipped
    duration_ms: float | None = None
    inputs: dict = field(default_factory=dict)
    outputs: dict = field(default_factory=dict)
    model: str | None = None
    source: str | None = None


class Trace:
    def __init__(self, on_event=None):
        self.t0 = time.monotonic()
        self.events: list[TraceEvent] = []
        self.on_event = on_event

    def step(self, agent: str, event: str, fn: Callable[[], dict],
             inputs: dict | None = None, model: str | None = None,
             source: str | None = None) -> dict:
        ev = TraceEvent(seq=len(self.events) + 1,
                        t_offset_s=round(time.monotonic() - self.t0, 3),
                        agent=agent, event=event, status="running",
                        inputs=inputs or {}, model=model, source=source)
        self.events.append(ev)
        start = time.monotonic()
        try:
            out = fn()
            ev.outputs = _summ(out)
            ev.status = "done"
            return out
        except Exception as exc:
            ev.status = "failed"
            ev.outputs = {"error": str(exc)}
            raise
        finally:
            ev.duration_ms = round((time.monotonic() - start) * 1000, 1)
            if self.on_event:
                try:
                    self.on_event(asdict(ev))
                except Exception:
                    pass

    def as_dicts(self) -> list[dict]:
        return [asdict(e) for e in self.events]


def _summ(d: Any, depth: int = 0) -> Any:
    """Compact trace-safe summary of step outputs."""
    if isinstance(d, dict):
        return {k: _summ(v, depth + 1) for k, v in list(d.items())[:14]}
    if isinstance(d, list):
        return {"list_len": len(d), "head": _summ(d[0], depth + 1) if d else None} if depth < 2 else f"[{len(d)} items]"
    if isinstance(d, (int, float, str, bool)) or d is None:
        return d
    return str(d)[:120]


class InvestigationOrchestrator:
    """Runs the full OBSERVE→COMPARE→DETECT→INVESTIGATE→EXPLAIN→PREDICT→REPORT chain."""

    def __init__(self, provider: ImageryProvider):
        self.provider = provider
        self.change_engine = ChangeDetectionEngine()
        self.vision = get_vision_adapter()

    def plan(self, bbox: BBox, date_a: str, date_b: str) -> list[str]:
        return [
            f"Load imagery for bbox {[round(v,4) for v in bbox.as_list()]} at {date_a} and {date_b}",
            "Verify scene co-registration (shared grid) and normalization",
            "Compute NDVI / NDWI / built-up indicator for both dates (DERIVED)",
            "Run composite change detection and segment change regions (DETECTED)",
            "Run vision analysis on the later scene (AI DETECTED)",
            "Compute spatial statistics and cluster proximity (DERIVED)",
            "Analyze full temporal series and fit trend (PREDICTED, labelled)",
            "Assemble claim→evidence links with kind labels",
            "Generate hypotheses with explicit uncertainty (INFERRED)",
            "Render structured report",
        ]

    # ------------------------------------------------------------------ run
    def run(self, bbox: BBox, date_a: str, date_b: str, on_event=None) -> dict:
        inv_id = f"INV-{uuid.uuid4().hex[:8].upper()}"
        trace = Trace(on_event=on_event)
        result: dict[str, Any] = {"investigation_id": inv_id,
                                  "bbox": bbox.as_list(),
                                  "period": [date_a, date_b],
                                  "plan": self.plan(bbox, date_a, date_b)}

        # -- Orchestrator: locate scenes
        def locate():
            scenes = self.provider.get_timeseries(bbox)
            if not scenes:
                raise ValueError("No imagery available for this region from the active provider.")
            sa = min(scenes, key=lambda s: abs(_ord(s.acquisition_date) - _ord(date_a)))
            sb = min(scenes, key=lambda s: abs(_ord(s.acquisition_date) - _ord(date_b)))
            if sa.scene_id == sb.scene_id:
                raise ValueError("Date A and Date B resolve to the same scene; widen the period.")
            return {"scene_a": sa.provenance(), "scene_b": sb.provenance(),
                    "series": [s.provenance() for s in scenes]}
        located = trace.step("Orchestrator", "Imagery located", locate,
                             inputs={"bbox": bbox.as_list(), "date_a": date_a, "date_b": date_b},
                             source=self.provider.name)
        scene_a_id = located["scene_a"]["scene_id"]
        scene_b_id = located["scene_b"]["scene_id"]
        result["scenes"] = located

        # -- load rasters
        rasters: dict[str, np.ndarray] = {}
        def load():
            rasters["a"] = self.provider.get_raster(scene_a_id, bbox)
            rasters["b"] = self.provider.get_raster(scene_b_id, bbox)
            if rasters["a"].shape != rasters["b"].shape:
                raise ValueError("Scenes are not co-registered (different shapes).")
            return {"shape": list(rasters["a"].shape), "registered": True}
        trace.step("Orchestrator", "Rasters loaded & registration verified", load,
                   inputs={"scene_a": scene_a_id, "scene_b": scene_b_id})

        a, b = rasters["a"], rasters["b"]

        # -- VegetationAgent
        def vegetation():
            ndvi_a = calculate_ndvi(a[3], a[2]); ndvi_b = calculate_ndvi(b[3], b[2])
            return {
                "kind": "DERIVED",
                "ndvi_before": summarize_index(ndvi_a),
                "ndvi_after": summarize_index(ndvi_b),
                "ndvi_mean_delta": round(float(ndvi_b.mean() - ndvi_a.mean()), 5),
                "veg_fraction_before": round(float((ndvi_a > 0.35).mean()), 5),
                "veg_fraction_after": round(float((ndvi_b > 0.35).mean()), 5),
            }
        veg = trace.step("VegetationAgent", "NDVI computed for both dates", vegetation,
                         model="NDVI = (NIR-RED)/(NIR+RED)")
        result["vegetation"] = veg

        # -- Water (part of GeoAgent scope)
        def water():
            ndwi_a = calculate_ndwi(a[1], a[3]); ndwi_b = calculate_ndwi(b[1], b[3])
            return {"kind": "DERIVED",
                    "water_fraction_before": round(float((ndwi_a > 0.15).mean()), 5),
                    "water_fraction_after": round(float((ndwi_b > 0.15).mean()), 5),
                    "ndwi_mean_delta": round(float(ndwi_b.mean() - ndwi_a.mean()), 5)}
        wat = trace.step("GeoAgent", "NDWI water indicator computed", water,
                         model="NDWI = (G-NIR)/(G+NIR)")
        result["water"] = wat

        # -- built-up
        def builtup():
            bu_a = builtup_indicator(a[2], a[1], a[0], a[3])
            bu_b = builtup_indicator(b[2], b[1], b[0], b[3])
            area = bbox_area_km2(bbox)
            fa, fb = float((bu_a > 0.28).mean()), float((bu_b > 0.28).mean())
            return {"kind": "DERIVED (heuristic index — see docs/change-detection.md)",
                    "builtup_area_km2_before": round(fa * area, 3),
                    "builtup_area_km2_after": round(fb * area, 3),
                    "builtup_area_km2_delta": round((fb - fa) * area, 3)}
        bu = trace.step("GeoAgent", "Built-up indicator compared", builtup,
                        model="heuristic built-up index v1")
        result["builtup"] = bu

        # -- ChangeAgent
        change_holder: dict = {}
        def change():
            res = self.change_engine.run(a, b, bbox, method="composite")
            change_holder["res"] = res
            return {"kind": "DETECTED", **res.stats,
                    "regions": [asdict(r) for r in res.regions[:10]]}
        chg = trace.step("ChangeAgent", "Composite change detection", change,
                         model="ChangeDetectionEngine composite (pixel+NDVI+NDWI+SSIM)")
        result["change"] = chg

        # -- VisionAgent
        def vision():
            vr = self.vision.analyze(b, bbox, located["scene_b"])
            return {"kind": "AI DETECTED", "adapter": vr.adapter, "model_info": vr.model_info,
                    "description": vr.description, "caveat": vr.caveat,
                    "detections": [asdict(d) for d in vr.detections]}
        vis = trace.step("VisionAgent", "Vision analysis of later scene", vision,
                         model=self.vision.name)
        result["vision"] = vis

        # -- GeoAgent spatial statistics
        def geo():
            regions = change_holder["res"].regions
            out = {"kind": "DERIVED", "study_area_km2": round(bbox_area_km2(bbox), 3),
                   "change_region_count": len(regions)}
            if len(regions) >= 2:
                c0, c1 = regions[0].centroid_lonlat, regions[1].centroid_lonlat
                out["top2_region_separation_m"] = round(haversine_m(c0[0], c0[1], c1[0], c1[1]), 1)
            if regions:
                out["largest_region_km2"] = regions[0].area_km2
                out["clustered"] = bool(len(regions) >= 3 and out.get(
                    "top2_region_separation_m", 1e9) < 4000)
            return out
        geo_out = trace.step("GeoAgent", "Spatial statistics & clustering", geo)
        result["geospatial"] = geo_out

        # -- TemporalAgent
        def temporal():
            series = []
            for sp in located["series"]:
                rr = self.provider.get_raster(sp["scene_id"], bbox)
                ndvi = calculate_ndvi(rr[3], rr[2])
                ndwi = calculate_ndwi(rr[1], rr[3])
                bui = builtup_indicator(rr[2], rr[1], rr[0], rr[3])
                series.append({"date": sp["acquisition_date"],
                               "scene_id": sp["scene_id"],
                               "ndvi_mean": round(float(ndvi.mean()), 5),
                               "veg_fraction": round(float((ndvi > 0.35).mean()), 5),
                               "water_fraction": round(float((ndwi > 0.15).mean()), 5),
                               "builtup_fraction": round(float((bui > 0.28).mean()), 5)})
            proj = trend_projection([p["veg_fraction"] for p in series],
                                    [p["date"] for p in series])
            return {"kind": "DERIVED (series) + PREDICTED (projection)",
                    "series": series, "veg_trend_projection": proj}
        temp = trace.step("TemporalAgent", "Time-series metrics & trend fit", temporal,
                          model="OLS linear trend")
        result["temporal"] = temp

        # -- EvidenceAgent
        def evidence():
            return {"items": build_evidence(result, scene_a_id, scene_b_id)}
        ev = trace.step("EvidenceAgent", "Evidence links assembled", evidence)
        result["evidence"] = ev["items"]

        # -- Hypotheses (INFERRED)
        def hypotheses():
            return {"kind": "INFERRED", "hypotheses": build_hypotheses(result)}
        hyp = trace.step("Orchestrator", "Hypotheses generated", hypotheses)
        result["hypotheses"] = hyp["hypotheses"]

        # -- Confidence (documented heuristic)
        def confidence():
            return build_confidence(result, located)
        result["confidence"] = trace.step("EvidenceAgent", "Confidence assessment", confidence)

        # -- ReportAgent
        def report():
            from app.reports.generator import generate_report
            return generate_report(result, provider_name=self.provider.name)
        result["report"] = trace.step("ReportAgent", "Report rendered", report)

        result["trace"] = trace.as_dicts()
        result["change_arrays"] = {
            "magnitude": change_holder["res"].magnitude,
            "mask": change_holder["res"].mask,
        }
        return result


def _ord(date_str: str) -> int:
    y, m, d = (int(x) for x in date_str.split("-")[:3])
    return y * 372 + m * 31 + d


# ---------------------------------------------------------------- evidence
def build_evidence(result: dict, scene_a: str, scene_b: str) -> list[dict]:
    items: list[dict] = []
    def add(claim, kind, ref_type, ref, value=None, region=None):
        items.append({"id": f"E{len(items)+1:02d}", "claim": claim, "kind": kind,
                      "ref_type": ref_type, "ref": ref, "value": value,
                      "highlight_bbox": region})
    veg = result["vegetation"]
    dv = veg["veg_fraction_after"] - veg["veg_fraction_before"]
    if abs(dv) > 0.01:
        add(f"Vegetation fraction changed by {dv*100:+.1f} percentage points",
            "DERIVED", "index_comparison", {"scene_a": scene_a, "scene_b": scene_b,
            "metric": "NDVI>0.35 fraction"}, round(dv, 5))
    wat = result["water"]
    dw = wat["water_fraction_after"] - wat["water_fraction_before"]
    if abs(dw) > 0.003:
        add(f"Water-indicator fraction changed by {dw*100:+.2f} percentage points",
            "DERIVED", "index_comparison", {"metric": "NDWI>0.15 fraction"}, round(dw, 5))
    bu = result["builtup"]
    if abs(bu["builtup_area_km2_delta"]) > 0.05:
        add(f"Built-up indicator area changed by {bu['builtup_area_km2_delta']:+.2f} km²",
            "DERIVED", "heuristic_index", {"metric": "builtup indicator >0.28"},
            bu["builtup_area_km2_delta"])
    for r in result["change"]["regions"][:5]:
        add(f"Change region #{r['region_id']}: {r['change_type']} "
            f"({r['area_km2']} km², magnitude {r['mean_magnitude']})",
            "DETECTED", "change_region", {"region_id": r["region_id"],
            "scene_a": scene_a, "scene_b": scene_b}, r["mean_magnitude"],
            region=r["bbox_lonlat"])
    for d in result["vision"]["detections"][:4]:
        add(f"Vision: {d['label']} (score {d['score']}, {d['score_basis']})",
            d["kind"], "vision_detection", {"adapter": result["vision"]["adapter"]},
            d["score"], region=d.get("evidence_bbox"))
    return items


# --------------------------------------------------------------- hypotheses
def build_hypotheses(result: dict) -> list[dict]:
    veg = result["vegetation"]; bu = result["builtup"]; wat = result["water"]
    dv = veg["veg_fraction_after"] - veg["veg_fraction_before"]
    dbu = bu["builtup_area_km2_delta"]
    dw = wat["water_fraction_after"] - wat["water_fraction_before"]
    hyps = []
    if dv < -0.02 and dbu > 0.1:
        hyps.append({"hypothesis": "Land-use transformation (vegetation → built-up)",
                     "support": "Vegetation fraction fell while built-up indicator rose over the same period.",
                     "status": "consistent with evidence — NOT confirmed"})
    if dv < -0.02 and dbu <= 0.1:
        hyps.append({"hypothesis": "Vegetation clearing or agricultural conversion",
                     "support": "NDVI decline without matching built-up increase.",
                     "status": "consistent with evidence — NOT confirmed"})
    if abs(dv) <= 0.02:
        hyps.append({"hypothesis": "Seasonal/radiometric variation only",
                     "support": "Vegetation change is within ±2 pp; differences may reflect "
                                "acquisition conditions.",
                     "status": "plausible — cannot be excluded"})
    if dw < -0.005:
        hyps.append({"hypothesis": "Water body reduction (drawdown, channel narrowing, or drought)",
                     "support": "NDWI-indicated water fraction decreased.",
                     "status": "consistent with evidence — cause undetermined"})
    if dw > 0.005:
        hyps.append({"hypothesis": "Water expansion (impoundment, flood, or seasonal high water)",
                     "support": "NDWI-indicated water fraction increased.",
                     "status": "consistent with evidence — cause undetermined"})
    hyps.append({"hypothesis": "Sensor/illumination artefact",
                 "support": "Always considered: radiometric drift between acquisitions can "
                            "mimic change.",
                 "status": "mitigated by index-based methods but not eliminated"})
    return hyps


# --------------------------------------------------------------- confidence
def build_confidence(result: dict, located: dict) -> dict:
    """Documented heuristic — each component's basis is stated explicitly."""
    n_scenes = len(located["series"])
    temporal_cov = "HIGH" if n_scenes >= 5 else "MEDIUM" if n_scenes >= 3 else "LOW"
    synthetic = located["scene_a"]["data_class"] == "SYNTHETIC"
    changed = result["change"]["changed_fraction"]
    n_regions = result["change"]["region_count"]
    evidence_strength = ("HIGH" if n_regions >= 3 and changed > 0.02
                         else "MEDIUM" if n_regions >= 1 else "LOW")
    vision_scores = [d["score"] for d in result["vision"]["detections"]] or [0.0]
    return {
        "model_score": round(float(np.mean(vision_scores)), 3),
        "model_score_basis": result["vision"]["detections"][0]["score_basis"]
        if result["vision"]["detections"] else "no detections",
        "data_quality": "SYNTHETIC (demo)" if synthetic else "OBSERVED",
        "temporal_coverage": temporal_cov,
        "temporal_coverage_basis": f"{n_scenes} scenes in series (≥5 HIGH, ≥3 MEDIUM)",
        "evidence_strength": evidence_strength,
        "evidence_strength_basis": f"{n_regions} detected regions, "
                                   f"{changed*100:.1f}% of area changed",
        "note": "Components are independent and must not be combined into a single "
                "'accuracy' number. Heuristic thresholds documented in docs/ai-system.md.",
    }
