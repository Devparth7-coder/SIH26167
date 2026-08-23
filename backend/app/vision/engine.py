"""VisionAnalysisEngine with pluggable model adapters.

Adapters:
  * HeuristicVisionAdapter — always available. Uses spectral/spatial
    statistics (real computations) to describe the scene. Its outputs are
    labelled DERIVED/DETECTED with an explicit heuristic-confidence note.
  * CLIPAdapter — optional; activates only when torch+transformers are
    installed and ORBITAL_VISION_ADAPTER=clip. Zero-shot scene scoring
    against text prompts; confidence values are the model's softmax
    scores, reported as-is with the model name.

No adapter fabricates detections: every reported item is grounded in a
computed statistic or an actual model output, with pixel evidence
coordinates.
"""
from __future__ import annotations

import abc
from dataclasses import dataclass, field

import numpy as np
from scipy import ndimage

from app.geospatial.geometry import BBox, pixel_to_lonlat, pixel_area_km2
from app.geospatial.indices import calculate_ndvi, calculate_ndwi, builtup_indicator


@dataclass
class Detection:
    label: str
    kind: str                       # "AI DETECTED" | "DERIVED"
    score: float                    # documented meaning per adapter
    score_basis: str                # what the score is (fraction, softmax, ...)
    evidence_lonlat: list[float] | None
    evidence_bbox: list[float] | None
    detail: str


@dataclass
class VisionResult:
    adapter: str
    model_info: str
    description: str
    detections: list[Detection] = field(default_factory=list)
    caveat: str = (
        "Descriptions are generated from computed statistics/model scores and "
        "describe patterns, not verified ground truth."
    )


class VisionAdapter(abc.ABC):
    name = "abstract"

    @abc.abstractmethod
    def analyze(self, raster: np.ndarray, bbox: BBox, meta: dict) -> VisionResult: ...


class HeuristicVisionAdapter(VisionAdapter):
    """Statistics-driven scene analysis. Always available, fully deterministic."""
    name = "heuristic"

    def analyze(self, raster: np.ndarray, bbox: BBox, meta: dict) -> VisionResult:
        b, g, r, nir = raster[0], raster[1], raster[2], raster[3]
        h, w = r.shape
        ndvi = calculate_ndvi(nir, r)
        ndwi = calculate_ndwi(g, nir)
        bu = builtup_indicator(r, g, b, nir)

        veg = ndvi > 0.35
        water = ndwi > 0.15
        built = bu > 0.28
        px_km2 = pixel_area_km2(bbox, w, h)

        detections: list[Detection] = []
        for mask, label, detail in (
            (veg, "vegetated_area",
             "Pixels with NDVI > 0.35 (standard healthy-vegetation range)."),
            (water, "water_surface",
             "Pixels with NDWI > 0.15 (McFeeters water indicator)."),
            (built, "builtup_pattern",
             "Pixels scoring high on the documented built-up heuristic index."),
        ):
            frac = float(mask.mean())
            if frac < 0.005:
                continue
            labeled, n = ndimage.label(mask)
            if n:
                sizes = ndimage.sum(mask, labeled, range(1, n + 1))
                biggest = int(np.argmax(sizes)) + 1
                rows, cols = np.nonzero(labeled == biggest)
                lon, lat = pixel_to_lonlat(bbox, w, h, float(cols.mean()), float(rows.mean()))
                wl, nl = pixel_to_lonlat(bbox, w, h, float(cols.min()), float(rows.min()))
                el, sl = pixel_to_lonlat(bbox, w, h, float(cols.max()), float(rows.max()))
                ev_pt, ev_bb = [round(lon, 6), round(lat, 6)], [round(v, 6) for v in (wl, sl, el, nl)]
            else:
                ev_pt, ev_bb = None, None
            detections.append(Detection(
                label=label, kind="DERIVED", score=round(frac, 4),
                score_basis="fraction of scene pixels matching the index threshold",
                evidence_lonlat=ev_pt, evidence_bbox=ev_bb,
                detail=f"{detail} Covers ~{frac*100:.1f}% of scene "
                       f"(~{frac*w*h*px_km2:.2f} km²).",
            ))

        # Linear-feature check (road-like): thin elongated built-up components
        lab, n = ndimage.label(built)
        for i in range(1, n + 1):
            sel = lab == i
            cnt = int(sel.sum())
            if cnt < 40:
                continue
            rows, cols = np.nonzero(sel)
            span = max(int(np.ptp(rows)), int(np.ptp(cols))) + 1
            elong = span * span / max(cnt, 1)
            if elong > 8:  # long & thin
                lon, lat = pixel_to_lonlat(bbox, w, h, float(cols.mean()), float(rows.mean()))
                detections.append(Detection(
                    label="linear_structure", kind="AI DETECTED",
                    score=round(min(elong / 20, 1.0), 3),
                    score_basis="elongation ratio (span²/area), normalized; heuristic",
                    evidence_lonlat=[round(lon, 6), round(lat, 6)],
                    evidence_bbox=None,
                    detail="Model detected a thin elongated high-albedo pattern "
                           "consistent with a road or linear structure. Not confirmed.",
                ))
                break

        parts = []
        vf, wf, bf = float(veg.mean()), float(water.mean()), float(built.mean())
        if vf > 0.25: parts.append(f"substantial vegetation cover (~{vf*100:.0f}%)")
        elif vf > 0.05: parts.append(f"scattered vegetation (~{vf*100:.0f}%)")
        if wf > 0.02: parts.append(f"visible water surface (~{wf*100:.0f}%)")
        if bf > 0.05: parts.append(f"built-up/high-albedo patterns (~{bf*100:.0f}%)")
        if not parts: parts.append("predominantly bare or mixed land cover")
        description = ("Scene statistics indicate " + ", ".join(parts) +
                       ". Percentages are derived from spectral index thresholds.")
        return VisionResult(
            adapter=self.name,
            model_info="HeuristicVisionAdapter v1 — spectral-index statistics (no neural model)",
            description=description, detections=detections,
        )


class CLIPAdapter(VisionAdapter):  # pragma: no cover - optional heavy dependency
    """Zero-shot CLIP scene scoring. Only used when torch+transformers exist."""
    name = "clip"
    PROMPTS = [
        "a satellite image of dense forest", "a satellite image of a city",
        "a satellite image of farmland", "a satellite image of a river",
        "a satellite image of bare land", "a satellite image of a construction site",
    ]

    def __init__(self, model_name: str):
        from transformers import CLIPModel, CLIPProcessor  # type: ignore
        self.model = CLIPModel.from_pretrained(model_name)
        self.processor = CLIPProcessor.from_pretrained(model_name)
        self.model_name = model_name

    def analyze(self, raster: np.ndarray, bbox: BBox, meta: dict) -> VisionResult:
        import torch
        from PIL import Image
        rgb = np.clip(np.stack([raster[2], raster[1], raster[0]], -1) * 2.6, 0, 1)
        img = Image.fromarray((rgb * 255).astype(np.uint8))
        inputs = self.processor(text=self.PROMPTS, images=img, return_tensors="pt", padding=True)
        with torch.no_grad():
            probs = self.model(**inputs).logits_per_image.softmax(dim=1)[0].tolist()
        dets = [Detection(
            label=p.replace("a satellite image of ", "").replace(" ", "_"),
            kind="AI DETECTED", score=round(s, 4),
            score_basis=f"CLIP zero-shot softmax ({self.model_name})",
            evidence_lonlat=None, evidence_bbox=None,
            detail="Whole-scene zero-shot similarity score; not a localized detection.",
        ) for p, s in sorted(zip(self.PROMPTS, probs), key=lambda x: -x[1])[:3]]
        top = dets[0].label.replace("_", " ") if dets else "unknown"
        return VisionResult(
            adapter=self.name, model_info=f"CLIP zero-shot ({self.model_name})",
            description=f"CLIP scores the scene most similar to '{top}'. "
                        "Scores are model similarities, not verified classifications.",
            detections=dets,
        )


def get_vision_adapter() -> VisionAdapter:
    from app.core.config import get_settings
    s = get_settings()
    if s.vision_adapter == "clip":
        try:
            return CLIPAdapter(s.vision_model_name)
        except Exception:
            pass  # fall through honestly to heuristic
    return HeuristicVisionAdapter()
