"""Report generator — structured Markdown + JSON investigation reports."""
from __future__ import annotations

from datetime import datetime, timezone


def generate_report(result: dict, provider_name: str) -> dict:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    sa = result["scenes"]["scene_a"]
    sb = result["scenes"]["scene_b"]
    veg, wat, bu = result["vegetation"], result["water"], result["builtup"]
    chg = result["change"]
    dv = (veg["veg_fraction_after"] - veg["veg_fraction_before"]) * 100
    dw = (wat["water_fraction_after"] - wat["water_fraction_before"]) * 100
    synthetic = sa["data_class"] == "SYNTHETIC"

    banner = ("> **SYNTHETIC DEMONSTRATION DATA** — this report analyzes "
              "procedurally generated demo scenes, not real satellite imagery.\n\n"
              if synthetic else "")

    md = f"""# ORBITAL EYE — Investigation Report
**Investigation:** {result['investigation_id']}  ·  **Analysis date:** {now}

{banner}## 1. Executive Summary
Between **{sa['acquisition_date']}** and **{sb['acquisition_date']}**, analysis of the
selected region detected **{chg['region_count']} change region(s)** covering
**{chg['changed_area_km2']} km²** ({chg['changed_fraction']*100:.1f}% of the study area).
Vegetation fraction changed by **{dv:+.1f} pp** (DERIVED), water-indicator fraction by
**{dw:+.2f} pp** (DERIVED), and the built-up heuristic area by
**{bu['builtup_area_km2_delta']:+.2f} km²** (DERIVED, heuristic).
All interpretations below are labelled by evidence class; no causal claim is asserted
as fact.

## 2. Study Area
- Bounding box (EPSG:4326): `{[round(v,4) for v in result['bbox']]}`
- Study area: **{result['geospatial']['study_area_km2']} km²** (DERIVED, spherical approximation)

## 3. Data Sources & Provenance
| | Scene A | Scene B |
|---|---|---|
| Scene ID | {sa['scene_id']} | {sb['scene_id']} |
| Provider | {sa['provider']} | {sb['provider']} |
| Source | {sa['source']} | {sb['source']} |
| Data class | {sa['data_class']} | {sb['data_class']} |
| Acquisition | {sa['acquisition_date']} | {sb['acquisition_date']} |
| GSD (m) | {sa['gsd_m']} | {sb['gsd_m']} |
| License | {sa['license']} | {sb['license']} |

**DATA SOURCE:** {sa['source']} (provider: {provider_name})

## 4. Methods
- NDVI = (NIR−RED)/(NIR+RED); NDWI (McFeeters) = (G−NIR)/(G+NIR) — standard definitions.
- Built-up indicator: documented heuristic (low NDVI × low NDWI × high visible brightness).
- Change detection: composite of per-band difference, |ΔNDVI|, |ΔNDWI| and structural
  dissimilarity (1−SSIM), threshold {chg['threshold']}, morphological cleanup, connected-
  component segmentation.
- Trend: ordinary least squares on annual series; projections labelled PREDICTED.

**MODEL USED:** {result['vision']['model_info']}

## 5. Observed & Derived Changes
| Metric | Before | After | Δ | Class |
|---|---|---|---|---|
| Vegetation fraction (NDVI>0.35) | {veg['veg_fraction_before']:.3f} | {veg['veg_fraction_after']:.3f} | {dv:+.1f} pp | DERIVED |
| Water fraction (NDWI>0.15) | {wat['water_fraction_before']:.3f} | {wat['water_fraction_after']:.3f} | {dw:+.2f} pp | DERIVED |
| Built-up area (heuristic) | {bu['builtup_area_km2_before']} km² | {bu['builtup_area_km2_after']} km² | {bu['builtup_area_km2_delta']:+.2f} km² | DERIVED (heuristic) |
| NDVI mean | {veg['ndvi_before']['mean']:.3f} | {veg['ndvi_after']['mean']:.3f} | {veg['ndvi_mean_delta']:+.4f} | DERIVED |

### Detected change regions (top 5) — DETECTED
""" + "\n".join(
        f"- **#{r['region_id']}** {r['change_type']} — {r['area_km2']} km², "
        f"magnitude {r['mean_magnitude']}, centroid {r['centroid_lonlat']}"
        for r in chg["regions"][:5]
    ) + f"""

*{chg['regions'][0]['classification_note'] if chg['regions'] else 'No regions above threshold.'}*

## 6. AI Analysis — AI DETECTED
{result['vision']['description']}

*{result['vision']['caveat']}*

## 7. Hypotheses — INFERRED
""" + "\n".join(
        f"{i}. **{h['hypothesis']}** — {h['support']} *(status: {h['status']})*"
        for i, h in enumerate(result["hypotheses"], 1)
    ) + f"""

## 8. Prediction — PREDICTED (NOT OBSERVATION)
{_fmt_projection(result['temporal']['veg_trend_projection'])}

## 9. Evidence Register
""" + "\n".join(
        f"- `{e['id']}` [{e['kind']}] {e['claim']}" for e in result["evidence"]
    ) + f"""

## 10. Confidence Assessment
- Model score: **{result['confidence']['model_score']}** ({result['confidence']['model_score_basis']})
- Data quality: **{result['confidence']['data_quality']}**
- Temporal coverage: **{result['confidence']['temporal_coverage']}** ({result['confidence']['temporal_coverage_basis']})
- Evidence strength: **{result['confidence']['evidence_strength']}** ({result['confidence']['evidence_strength_basis']})

{result['confidence']['note']}

## 11. Uncertainty & Limitations
**LIMITATIONS:**
- Change-type labels are spectral heuristics, not validated land-cover classifications.
- The built-up indicator lacks a SWIR band and is a documented approximation.
- Index thresholds (NDVI>0.35, NDWI>0.15) are conventional but scene-dependent.
- No ground-truth validation was performed; all causal statements are hypotheses.
- {"Data is SYNTHETIC demonstration data; results illustrate the pipeline only." if synthetic else "Radiometric differences between acquisitions may contribute to apparent change."}

## 12. Conclusion
The analysis pipeline detected and quantified change between the two dates and
generated hypotheses consistent with — but not proven by — the derived evidence.
Human verification against original imagery is required before any operational
conclusion.

---
*Generated by ORBITAL EYE {result['investigation_id']} · {now} · provider: {provider_name}*
"""
    return {"format": "markdown", "generated_at": now, "markdown": md,
            "summary": {
                "investigation_id": result["investigation_id"],
                "regions_detected": chg["region_count"],
                "changed_area_km2": chg["changed_area_km2"],
                "veg_delta_pp": round(dv, 2),
                "water_delta_pp": round(dw, 2),
                "builtup_delta_km2": bu["builtup_area_km2_delta"],
                "synthetic": synthetic,
            }}


def _fmt_projection(proj: dict) -> str:
    if "error" in proj:
        return f"_No projection: {proj['error']}_"
    rows = "\n".join(
        f"- {p['year']}: vegetation fraction **{p['projected']:.3f}** "
        f"(±2·RMSE band: {p['lower']:.3f} – {p['upper']:.3f})"
        for p in proj["projection"])
    return (f"Method: {proj['method']} (slope {proj['slope_per_year']:+.5f}/yr, "
            f"R²={proj['r_squared']}).\n{rows}\n\n> {proj['disclaimer']}")
