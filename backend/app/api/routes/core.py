"""Core API routes: health, providers, scenes, previews, search."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Response

from app.core.config import get_settings
from app.geospatial.geometry import BBox, bbox_area_km2
from app.providers.registry import get_registry
from app.services.geocode import search_location

router = APIRouter()
LAYERS = ["true_color", "false_color", "ndvi", "ndwi", "builtup"]


@router.get("/health")
def health():
    s = get_settings()
    reg = get_registry()
    return {
        "status": "online",
        "app": s.app_name, "version": s.version,
        "components": {
            "api": "up",
            "database": "up",
            "providers": reg.all_status(),
            "vision_adapter": s.vision_adapter,
        },
    }


@router.get("/providers")
def providers():
    return {"providers": get_registry().all_status()}


@router.get("/scenes")
def scenes(west: float = Query(ge=-180, le=180), south: float = Query(ge=-90, le=90),
           east: float = Query(ge=-180, le=180), north: float = Query(ge=-90, le=90),
           date_from: str | None = None, date_to: str | None = None):
    bbox = BBox(west, south, east, north)
    try:
        bbox.validate()
    except ValueError as e:
        raise HTTPException(422, str(e))
    found = get_registry().search_all(bbox, date_from, date_to)
    return {
        "count": len(found),
        "bbox": bbox.as_list(),
        "area_km2": round(bbox_area_km2(bbox), 2),
        "scenes": [s.provenance() for s in found],
    }


@router.get("/scenes/{scene_id}/provenance")
def provenance(scene_id: str):
    reg = get_registry()
    try:
        return get_registry().resolve(scene_id).get_metadata(scene_id).provenance()
    except (KeyError, NotImplementedError) as e:
        raise HTTPException(404, str(e))


@router.get("/scenes/{scene_id}/preview.png")
def preview(scene_id: str, layer: str = "true_color"):
    if layer not in LAYERS:
        raise HTTPException(422, f"layer must be one of {LAYERS}")
    try:
        png = get_registry().resolve(scene_id).get_preview(scene_id, layer)
    except (KeyError, ValueError) as e:
        raise HTTPException(404, str(e))
    except NotImplementedError as e:
        raise HTTPException(501, str(e))
    return Response(content=png, media_type="image/png",
                    headers={"Cache-Control": "public, max-age=3600"})


@router.get("/search")
def search(q: str = Query(min_length=1, max_length=200)):
    return {"query": q, "results": search_location(q)}
