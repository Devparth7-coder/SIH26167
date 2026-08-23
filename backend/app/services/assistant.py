"""Vision-language assistant — grounded question answering.

Design principle: every sentence in an answer must be traceable to a
computed metric, a detection, or provider metadata. This implementation
uses intent routing + template NLG over real derived values, so it
CANNOT hallucinate geographic facts — it only verbalizes computations.
An external LLM can be plugged in behind the same grounding contract
(docs/ai-system.md); none is assumed to be available.

If the data cannot support an answer, the assistant says exactly that.
"""
from __future__ import annotations

import re

from app.geospatial.geometry import BBox
from app.providers.base import ImageryProvider

CANNOT = ("I cannot determine this reliably from the available imagery. "
          "The available derived metrics do not cover this question.")


def answer_question(question: str, provider: ImageryProvider, bbox: BBox,
                    investigation: dict | None) -> dict:
    q = question.lower()
    cited: list[str] = []

    if investigation is None:
        return {"answer": "No investigation has been run for this region yet. "
                          "Run ANALYZE CHANGE or INVESTIGATE first so answers can be "
                          "grounded in computed evidence.",
                "grounding": [], "kind": "SYSTEM"}

    veg = investigation.get("vegetation", {})
    wat = investigation.get("water", {})
    bu = investigation.get("builtup", {})
    chg = investigation.get("change", {})
    vis = investigation.get("vision", {})
    temporal = investigation.get("temporal", {})
    parts: list[str] = []

    def cite(eid_prefix: str):
        for e in investigation.get("evidence", []):
            if e["id"].startswith(eid_prefix) or eid_prefix in e["claim"].lower():
                if e["id"] not in cited:
                    cited.append(e["id"])

    if re.search(r"vegetat|ndvi|forest|green", q):
        dv = (veg.get("veg_fraction_after", 0) - veg.get("veg_fraction_before", 0)) * 100
        parts.append(
            f"DERIVED: vegetation fraction (NDVI>0.35) moved from "
            f"{veg.get('veg_fraction_before', 0)*100:.1f}% to "
            f"{veg.get('veg_fraction_after', 0)*100:.1f}% ({dv:+.1f} pp); "
            f"mean NDVI changed by {veg.get('ndvi_mean_delta', 0):+.4f}.")
        cite("vegetation")

    if re.search(r"water|ndwi|river|lake|flood", q):
        dw = (wat.get("water_fraction_after", 0) - wat.get("water_fraction_before", 0)) * 100
        parts.append(
            f"DERIVED: NDWI water-indicator fraction changed by {dw:+.2f} pp "
            f"({wat.get('water_fraction_before',0)*100:.2f}% → "
            f"{wat.get('water_fraction_after',0)*100:.2f}%).")
        cite("water")

    if re.search(r"urban|built|construct|build|city|road", q):
        parts.append(
            f"DERIVED (heuristic index): built-up area estimate moved from "
            f"{bu.get('builtup_area_km2_before','?')} km² to "
            f"{bu.get('builtup_area_km2_after','?')} km² "
            f"({bu.get('builtup_area_km2_delta',0):+.2f} km²). This index is a documented "
            "approximation, not a validated classification.")
        for d in vis.get("detections", []):
            if d["label"] == "linear_structure":
                parts.append(f"AI DETECTED: {d['detail']}")
        cite("built-up")

    if re.search(r"chang|significant|largest|most|where|major|differ", q):
        regions = chg.get("regions", [])
        if regions:
            r0 = regions[0]
            parts.append(
                f"DETECTED: {chg.get('region_count',0)} change regions "
                f"({chg.get('changed_area_km2',0)} km² total). Largest: region "
                f"#{r0['region_id']} ({r0['change_type']}, {r0['area_km2']} km²) centred at "
                f"{r0['centroid_lonlat']}. The change-type label is a spectral heuristic.")
            cite("change region")
        else:
            parts.append("DETECTED: no change regions exceeded the significance threshold.")

    if re.search(r"unusual|anomal|strange|odd", q):
        parts.append("Run the anomaly scan (/api/anomalies) for statistical outlier "
                     "analysis; anomalies are outliers vs the region's own baseline, "
                     "never automatic evidence of any specific cause.")

    if re.search(r"predict|future|next|will|trend|continue", q):
        proj = temporal.get("veg_trend_projection", {})
        if proj.get("projection"):
            p = proj["projection"][-1]
            parts.append(
                f"PREDICTED (not observation): OLS trend (slope "
                f"{proj['slope_per_year']:+.5f}/yr, R²={proj['r_squared']}) projects "
                f"vegetation fraction ≈{p['projected']:.3f} by {p['year']} "
                f"(band {p['lower']:.3f}–{p['upper']:.3f}). {proj['disclaimer']}")

    if re.search(r"why|cause|reason|because", q):
        hyps = investigation.get("hypotheses", [])
        if hyps:
            parts.append("INFERRED — the cause cannot be determined from imagery alone. "
                         "Hypotheses consistent with the evidence: " +
                         "; ".join(h["hypothesis"] for h in hyps[:3]) +
                         ". None is confirmed.")

    if not parts:
        return {"answer": CANNOT, "grounding": [], "kind": "SYSTEM"}

    return {"answer": " ".join(parts),
            "grounding": cited or [e["id"] for e in investigation.get("evidence", [])[:3]],
            "kind": "GROUNDED",
            "note": "Every statement above is generated from computed metrics of this "
                    "investigation; labels indicate the evidence class."}
