// Typed API client for the ORBITAL EYE backend (proxied via Next rewrites).

export type BBox = { west: number; south: number; east: number; north: number };

export const DEMO_BBOX: BBox = { west: 77.16, south: 28.56, east: 77.26, north: 28.66 };

export type Scene = {
  scene_id: string;
  provider: string;
  source: string;
  data_class: "OBSERVED" | "SYNTHETIC";
  acquisition_date: string;
  bbox: [number, number, number, number];
  resolution_px: [number, number];
  gsd_m: number | null;
  bands: string[];
  processing_level: string | null;
  license: string | null;
  cloud_cover: number | null;
  notes: string;
};

export type ChangeRegion = {
  region_id: number;
  change_type: string;
  pixel_count: number;
  area_km2: number;
  centroid_lonlat: [number, number];
  bbox_lonlat: [number, number, number, number];
  mean_magnitude: number;
  ndvi_delta: number;
  ndwi_delta: number;
  builtup_delta: number;
  classification_note: string;
};

export type TraceEvent = {
  seq: number;
  t_offset_s: number;
  agent: string;
  event: string;
  status: string;
  duration_ms: number | null;
  inputs: Record<string, unknown>;
  outputs: Record<string, unknown>;
  model: string | null;
  source: string | null;
};

export type EvidenceItem = {
  id: string;
  claim: string;
  kind: string;
  ref_type: string;
  ref: Record<string, unknown>;
  value: number | null;
  highlight_bbox: [number, number, number, number] | null;
};

export type Investigation = {
  investigation_id: string;
  bbox: [number, number, number, number];
  period: [string, string];
  plan: string[];
  scenes: { scene_a: Scene; scene_b: Scene; series: Scene[] };
  vegetation: Record<string, any>;
  water: Record<string, any>;
  builtup: Record<string, any>;
  change: { regions: ChangeRegion[]; [k: string]: any };
  vision: { description: string; model_info: string; caveat: string; detections: any[]; [k: string]: any };
  geospatial: Record<string, any>;
  temporal: { series: any[]; veg_trend_projection: any; [k: string]: any };
  evidence: EvidenceItem[];
  hypotheses: { hypothesis: string; support: string; status: string }[];
  confidence: Record<string, any>;
  report: { markdown: string; summary: Record<string, any> };
  trace: TraceEvent[];
  heatmap_url?: string;
};

export type Anomaly = {
  rank: number;
  period: string;
  z_score: number;
  level: "LOW" | "MEDIUM" | "HIGH";
  change_type: string;
  area_km2: number;
  centroid_lonlat: [number, number];
  bbox_lonlat: [number, number, number, number];
  magnitude: number;
  note: string;
};

async function j<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let msg = `${res.status}`;
    try {
      const body = await res.json();
      msg = body.detail || JSON.stringify(body);
    } catch {}
    throw new Error(msg);
  }
  return res.json();
}

export const api = {
  health: () => fetch("/api/health").then((r) => j<any>(r)),
  scenes: (b: BBox) =>
    fetch(`/api/scenes?west=${b.west}&south=${b.south}&east=${b.east}&north=${b.north}`).then((r) =>
      j<{ count: number; area_km2: number; scenes: Scene[] }>(r)
    ),
  provenance: (id: string) => fetch(`/api/scenes/${id}/provenance`).then((r) => j<Scene>(r)),
  search: (q: string) =>
    fetch(`/api/search?q=${encodeURIComponent(q)}`).then((r) =>
      j<{ results: { name: string; lat: number; lon: number; source: string }[] }>(r)
    ),
  analyzeChange: (bbox: BBox, date_a: string, date_b: string, method = "composite") =>
    fetch("/api/analyze/change", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ bbox, date_a, date_b, method }),
    }).then((r) => j<any>(r)),
  investigate: (bbox: BBox, date_a: string, date_b: string) =>
    fetch("/api/investigate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ bbox, date_a, date_b }),
    }).then((r) => j<Investigation>(r)),
  anomalies: (bbox: BBox) =>
    fetch("/api/anomalies", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ bbox }),
    }).then((r) => j<any>(r)),
  ask: (question: string, investigation_id?: string) =>
    fetch("/api/assistant/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question, investigation_id }),
    }).then((r) => j<{ answer: string; grounding: string[]; kind: string; note?: string }>(r)),
  experiments: () => fetch("/api/experiments").then((r) => j<any>(r)),
  runExperiment: (name: string, bbox: BBox, date_a: string, date_b: string, methods: string[]) =>
    fetch("/api/experiments", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, bbox, date_a, date_b, methods }),
    }).then((r) => j<any>(r)),
  reports: () => fetch("/api/reports").then((r) => j<any>(r)),
  investigations: () => fetch("/api/investigations").then((r) => j<any>(r)),
  getInvestigation: (id: string) => fetch(`/api/investigations/${id}`).then((r) => j<Investigation>(r)),
  annotations: () => fetch("/api/annotations").then((r) => j<any>(r)),
  addAnnotation: (label: string, kind: string, geometry: any, notes = "") =>
    fetch("/api/annotations", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ label, kind, geometry, notes }),
    }).then((r) => j<any>(r)),
  deleteAnnotation: (id: number) => fetch(`/api/annotations/${id}`, { method: "DELETE" }).then((r) => j<any>(r)),
};

export const previewUrl = (sceneId: string, layer = "true_color") =>
  `/api/scenes/${sceneId}/preview.png?layer=${layer}`;

export const LAYERS = [
  { id: "true_color", name: "True Color", cls: "SYNTHETIC/OBSERVED" },
  { id: "false_color", name: "False Color (NIR)", cls: "DERIVED rendering" },
  { id: "ndvi", name: "Vegetation (NDVI)", cls: "DERIVED" },
  { id: "ndwi", name: "Water (NDWI)", cls: "DERIVED" },
  { id: "builtup", name: "Built-up (heuristic)", cls: "DERIVED heuristic" },
] as const;
