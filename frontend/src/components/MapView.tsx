"use client";
import { useEffect, useRef } from "react";
import maplibregl from "maplibre-gl";
import { DEMO_BBOX, previewUrl } from "@/lib/api";

export type MapOverlay = {
  id: string;
  url: string; // image URL
  bbox: [number, number, number, number]; // w,s,e,n
  opacity?: number;
};

type Props = {
  center?: [number, number];
  zoom?: number;
  overlays?: MapOverlay[];
  highlights?: { bbox: [number, number, number, number]; label?: string; color?: string }[];
  selection?: [number, number, number, number] | null;
  onClick?: (lon: number, lat: number) => void;
  onBoxSelect?: (bbox: [number, number, number, number]) => void;
  flyTo?: { lon: number; lat: number; zoom?: number } | null;
  className?: string;
};

const BASE_STYLE: maplibregl.StyleSpecification = {
  version: 8,
  sources: {
    osm: {
      type: "raster",
      tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"],
      tileSize: 256,
      attribution: "© OpenStreetMap contributors",
    },
  },
  layers: [
    { id: "bg", type: "background", paint: { "background-color": "#0a0e12" } },
    {
      id: "osm",
      type: "raster",
      source: "osm",
      paint: { "raster-saturation": -0.85, "raster-brightness-max": 0.62, "raster-contrast": 0.12 },
    },
  ],
};

export default function MapView({
  center = [77.21, 28.61],
  zoom = 11.4,
  overlays = [],
  highlights = [],
  selection = null,
  onClick,
  onBoxSelect,
  flyTo,
  className = "",
}: Props) {
  const el = useRef<HTMLDivElement>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const readyRef = useRef(false);
  const boxStart = useRef<[number, number] | null>(null);

  useEffect(() => {
    if (!el.current || mapRef.current) return;
    const map = new maplibregl.Map({
      container: el.current,
      style: BASE_STYLE,
      center,
      zoom,
      attributionControl: { compact: true },
    });
    map.addControl(new maplibregl.NavigationControl({ visualizePitch: true }), "top-right");
    map.addControl(new maplibregl.ScaleControl({ unit: "metric" }), "bottom-left");
    map.on("load", () => {
      readyRef.current = true;
      sync(map);
    });
    map.on("click", (e) => {
      if (onClick) onClick(e.lngLat.lng, e.lngLat.lat);
    });
    // shift-drag box selection
    map.on("mousedown", (e) => {
      if (!e.originalEvent.shiftKey || !onBoxSelect) return;
      e.preventDefault();
      boxStart.current = [e.lngLat.lng, e.lngLat.lat];
    });
    map.on("mouseup", (e) => {
      if (!boxStart.current || !onBoxSelect) return;
      const [x0, y0] = boxStart.current;
      boxStart.current = null;
      const w = Math.min(x0, e.lngLat.lng);
      const east = Math.max(x0, e.lngLat.lng);
      const s = Math.min(y0, e.lngLat.lat);
      const n = Math.max(y0, e.lngLat.lat);
      if (east - w > 0.001 && n - s > 0.001) onBoxSelect([w, s, east, n]);
    });
    mapRef.current = map;
    return () => {
      map.remove();
      mapRef.current = null;
      readyRef.current = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const sync = (map: maplibregl.Map) => {
    // overlays
    const wanted = new Set(overlays.map((o) => `ov-${o.id}`));
    // remove stale
    for (const layerId of map.getStyle().layers.map((l) => l.id)) {
      if (layerId.startsWith("ov-") && !wanted.has(layerId)) {
        map.removeLayer(layerId);
        if (map.getSource(layerId)) map.removeSource(layerId);
      }
    }
    for (const o of overlays) {
      const id = `ov-${o.id}`;
      const coords: [[number, number], [number, number], [number, number], [number, number]] = [
        [o.bbox[0], o.bbox[3]],
        [o.bbox[2], o.bbox[3]],
        [o.bbox[2], o.bbox[1]],
        [o.bbox[0], o.bbox[1]],
      ];
      const src = map.getSource(id) as maplibregl.ImageSource | undefined;
      if (src) {
        src.updateImage({ url: o.url, coordinates: coords });
      } else {
        map.addSource(id, { type: "image", url: o.url, coordinates: coords });
        map.addLayer({ id, type: "raster", source: id, paint: { "raster-opacity": o.opacity ?? 1 } });
      }
      map.setPaintProperty(id, "raster-opacity", o.opacity ?? 1);
    }
    // highlights + selection as GeoJSON
    const feats: GeoJSON.Feature[] = highlights.map((h, i) => ({
      type: "Feature",
      properties: { label: h.label ?? `#${i + 1}`, color: h.color ?? "#f59e0b" },
      geometry: {
        type: "Polygon",
        coordinates: [
          [
            [h.bbox[0], h.bbox[1]],
            [h.bbox[2], h.bbox[1]],
            [h.bbox[2], h.bbox[3]],
            [h.bbox[0], h.bbox[3]],
            [h.bbox[0], h.bbox[1]],
          ],
        ],
      },
    }));
    if (selection) {
      feats.push({
        type: "Feature",
        properties: { label: "selection", color: "#4cc3e8" },
        geometry: {
          type: "Polygon",
          coordinates: [
            [
              [selection[0], selection[1]],
              [selection[2], selection[1]],
              [selection[2], selection[3]],
              [selection[0], selection[3]],
              [selection[0], selection[1]],
            ],
          ],
        },
      });
    }
    const data: GeoJSON.FeatureCollection = { type: "FeatureCollection", features: feats };
    const src = map.getSource("hl") as maplibregl.GeoJSONSource | undefined;
    if (src) src.setData(data);
    else {
      map.addSource("hl", { type: "geojson", data });
      map.addLayer({
        id: "hl-line",
        type: "line",
        source: "hl",
        paint: { "line-color": ["get", "color"], "line-width": 1.6, "line-dasharray": [2, 1.5] },
      });
      map.addLayer({
        id: "hl-fill",
        type: "fill",
        source: "hl",
        paint: { "fill-color": ["get", "color"], "fill-opacity": 0.07 },
      });
    }
  };

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !readyRef.current) return;
    sync(map);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [overlays, highlights, selection]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !flyTo) return;
    map.flyTo({ center: [flyTo.lon, flyTo.lat], zoom: flyTo.zoom ?? 12, duration: 1600 });
  }, [flyTo]);

  return <div ref={el} className={`h-full w-full ${className}`} />;
}

export const demoOverlay = (sceneId: string, layer: string, opacity = 1): MapOverlay => ({
  id: `${sceneId}-${layer}`,
  url: previewUrl(sceneId, layer),
  bbox: [DEMO_BBOX.west, DEMO_BBOX.south, DEMO_BBOX.east, DEMO_BBOX.north],
  opacity,
});
