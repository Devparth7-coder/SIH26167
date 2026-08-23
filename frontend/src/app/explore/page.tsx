"use client";
import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import MapView, { demoOverlay, MapOverlay } from "@/components/MapView";
import Badge from "@/components/Badge";
import { api, DEMO_BBOX, LAYERS, previewUrl, Scene } from "@/lib/api";

const YEARS = [2019, 2020, 2021, 2022, 2023, 2024, 2025];

export default function Explore() {
  const [scenes, setScenes] = useState<Scene[]>([]);
  const [year, setYear] = useState(2025);
  const [layer, setLayer] = useState<string>("true_color");
  const [opacity, setOpacity] = useState(1);
  const [flyTo, setFlyTo] = useState<{ lon: number; lat: number; zoom?: number } | null>(null);
  const [q, setQ] = useState("");
  const [searchResults, setSearchResults] = useState<{ name: string; lat: number; lon: number; source: string }[]>([]);
  const [cursor, setCursor] = useState<[number, number] | null>(null);
  const [selection, setSelection] = useState<[number, number, number, number] | null>(null);
  const [regionInfo, setRegionInfo] = useState<{ count: number; area_km2: number } | null>(null);
  const [prov, setProv] = useState<Scene | null>(null);
  const [annLabel, setAnnLabel] = useState("");
  const [annotations, setAnnotations] = useState<any[]>([]);
  const [note, setNote] = useState<string | null>(null);

  useEffect(() => {
    api.scenes(DEMO_BBOX).then((r) => setScenes(r.scenes)).catch(() => {});
    refreshAnnotations();
  }, []);

  const refreshAnnotations = () =>
    api.annotations().then((fc) => setAnnotations(fc.features ?? [])).catch(() => {});

  const scene = useMemo(
    () => scenes.find((s) => s.acquisition_date.startsWith(String(year))) ?? null,
    [scenes, year]
  );

  const overlays: MapOverlay[] = useMemo(
    () => (scene ? [demoOverlay(scene.scene_id, layer, opacity)] : []),
    [scene, layer, opacity]
  );

  const annotationHighlights = useMemo(
    () =>
      annotations
        .filter((f) => f.geometry?.type === "Polygon")
        .map((f) => {
          const cs = f.geometry.coordinates[0] as [number, number][];
          const lons = cs.map((c) => c[0]);
          const lats = cs.map((c) => c[1]);
          return {
            bbox: [Math.min(...lons), Math.min(...lats), Math.max(...lons), Math.max(...lats)] as [number, number, number, number],
            label: f.properties?.label,
            color: "#a78bfa",
          };
        }),
    [annotations]
  );

  const doSearch = useCallback(async () => {
    if (!q.trim()) return;
    try {
      const r = await api.search(q);
      setSearchResults(r.results);
      if (r.results[0]) setFlyTo({ lon: r.results[0].lon, lat: r.results[0].lat, zoom: 11 });
    } catch {
      setSearchResults([]);
    }
  }, [q]);

  const onBoxSelect = useCallback(async (bbox: [number, number, number, number]) => {
    setSelection(bbox);
    try {
      const r = await api.scenes({ west: bbox[0], south: bbox[1], east: bbox[2], north: bbox[3] });
      setRegionInfo({ count: r.count, area_km2: r.area_km2 });
    } catch {
      setRegionInfo(null);
    }
  }, []);

  const saveAnnotation = async () => {
    if (!selection || !annLabel.trim()) return;
    const [w, s, e, n] = selection;
    await api.addAnnotation(annLabel.trim(), "rectangle", {
      type: "Polygon",
      coordinates: [[[w, s], [e, s], [e, n], [w, n], [w, s]]],
    });
    setAnnLabel("");
    setNote("Annotation saved.");
    refreshAnnotations();
  };

  const exportAnnotations = () => {
    const blob = new Blob([JSON.stringify({ type: "FeatureCollection", features: annotations }, null, 2)], {
      type: "application/geo+json",
    });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "orbital-eye-annotations.geojson";
    a.click();
  };

  return (
    <div className="flex h-full">
      {/* MAP */}
      <div className="relative min-w-0 flex-1">
        <MapView
          overlays={overlays}
          highlights={annotationHighlights}
          selection={selection}
          flyTo={flyTo}
          onClick={(lon, lat) => setCursor([lon, lat])}
          onBoxSelect={onBoxSelect}
        />
        {/* search overlay */}
        <div className="absolute left-3 top-3 z-10 w-72">
          <div className="panel flex">
            <input
              value={q}
              onChange={(e) => setQ(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && doSearch()}
              placeholder="Search Earth — city, place, or lat, lon"
              className="w-full bg-transparent px-3 py-2 text-xs text-paper placeholder-mute outline-none"
            />
            <button onClick={doSearch} className="btn border-0 border-l border-ink-700">
              Go
            </button>
          </div>
          {searchResults.length > 0 && (
            <div className="panel mt-1 max-h-48 overflow-y-auto">
              {searchResults.map((r, i) => (
                <button
                  key={i}
                  onClick={() => {
                    setFlyTo({ lon: r.lon, lat: r.lat, zoom: 11 });
                    setSearchResults([]);
                  }}
                  className="block w-full px-3 py-2 text-left text-[11px] text-paper hover:bg-ink-800"
                >
                  {r.name}
                  <span className="block text-[9px] text-mute">
                    {r.lat.toFixed(4)}, {r.lon.toFixed(4)} · {r.source}
                  </span>
                </button>
              ))}
            </div>
          )}
        </div>
        {/* coordinates + hint */}
        <div className="absolute bottom-6 left-3 z-10 space-y-1">
          {cursor && (
            <div className="panel px-2 py-1 text-[10px] text-accent">
              {cursor[1].toFixed(5)} N · {cursor[0].toFixed(5)} E
            </div>
          )}
          <div className="panel px-2 py-1 text-[10px] text-mute">
            Shift + drag to select a region · click for coordinates
          </div>
        </div>
        {/* demo footprint jump */}
        <div className="absolute right-3 bottom-6 z-10">
          <button
            onClick={() => setFlyTo({ lon: 77.21, lat: 28.61, zoom: 11.6 })}
            className="btn"
          >
            Jump to demo study area
          </button>
        </div>
      </div>

      {/* SIDEBAR */}
      <aside className="flex w-80 shrink-0 flex-col overflow-y-auto border-l border-ink-700 bg-ink-950 p-3 text-xs">
        <div className="label">Imagery layer</div>
        <div className="mt-1.5 space-y-1">
          {LAYERS.map((l) => (
            <button
              key={l.id}
              onClick={() => setLayer(l.id)}
              className={`flex w-full items-center justify-between border px-2 py-1.5 text-left text-[11px] transition-colors ${
                layer === l.id ? "border-accent-dim bg-accent-faint text-accent" : "border-ink-700 text-mute hover:text-paper"
              }`}
            >
              {l.name}
              <span className="text-[8px] uppercase opacity-60">{l.cls}</span>
            </button>
          ))}
        </div>

        <div className="label mt-4">Layer opacity — {(opacity * 100).toFixed(0)}%</div>
        <input
          type="range"
          min={0}
          max={1}
          step={0.05}
          value={opacity}
          onChange={(e) => setOpacity(Number(e.target.value))}
          className="mt-1 w-full accent-[#4cc3e8]"
        />

        <div className="label mt-4">Timeline — {year}</div>
        <div className="mt-1.5 flex gap-1">
          {YEARS.map((y) => (
            <button
              key={y}
              onClick={() => setYear(y)}
              className={`flex-1 border py-1 text-[10px] ${
                y === year ? "border-accent-dim bg-accent-faint text-accent" : "border-ink-700 text-mute hover:text-paper"
              }`}
            >
              {String(y).slice(2)}
            </button>
          ))}
        </div>

        {scene && (
          <div className="panel mt-4 p-2.5">
            <div className="flex items-center justify-between">
              <div className="label">Active scene</div>
              <Badge kind={scene.data_class} />
            </div>
            <div className="mt-1.5 text-[11px] text-paper">{scene.scene_id}</div>
            <div className="mt-1 space-y-0.5 text-[10px] text-mute">
              <div>Acquired: {scene.acquisition_date}</div>
              <div>GSD: {scene.gsd_m} m · {scene.resolution_px?.join("×")} px</div>
              <div>Provider: {scene.provider}</div>
            </div>
            <button onClick={() => api.provenance(scene.scene_id).then(setProv)} className="btn mt-2 w-full">
              View data provenance
            </button>
          </div>
        )}

        {selection && (
          <div className="panel mt-3 p-2.5">
            <div className="label">Selected region</div>
            <div className="mt-1 text-[10px] text-mute">
              [{selection.map((v) => v.toFixed(4)).join(", ")}]
            </div>
            {regionInfo && (
              <div className="mt-1 text-[10px] text-mute">
                Area {regionInfo.area_km2} km² · {regionInfo.count} scenes available
              </div>
            )}
            <div className="mt-2 flex gap-1.5">
              <input
                value={annLabel}
                onChange={(e) => setAnnLabel(e.target.value)}
                placeholder="Annotation label"
                className="w-full border border-ink-700 bg-ink-900 px-2 py-1 text-[10px] outline-none focus:border-accent-dim"
              />
              <button onClick={saveAnnotation} className="btn" disabled={!annLabel.trim()}>
                Save
              </button>
            </div>
            <div className="mt-2 flex gap-1.5">
              <Link
                href={`/investigate?bbox=${selection.join(",")}`}
                className="btn btn-primary flex-1 text-center"
              >
                What happened here?
              </Link>
            </div>
          </div>
        )}

        <div className="mt-3 flex items-center justify-between">
          <div className="label">Annotations ({annotations.length})</div>
          {annotations.length > 0 && (
            <button onClick={exportAnnotations} className="text-[9px] uppercase tracking-widest text-accent hover:underline">
              Export GeoJSON
            </button>
          )}
        </div>
        <div className="mt-1 space-y-1">
          {annotations.slice(0, 8).map((f) => (
            <div key={f.id} className="flex items-center justify-between border border-ink-700 px-2 py-1 text-[10px]">
              <span className="text-paper">{f.properties?.label}</span>
              <button
                onClick={() => api.deleteAnnotation(f.id).then(refreshAnnotations)}
                className="text-mute hover:text-rose-400"
                aria-label={`delete ${f.properties?.label}`}
              >
                ✕
              </button>
            </div>
          ))}
        </div>
        {note && <div className="mt-2 text-[10px] text-emerald-400">{note}</div>}
      </aside>

      {/* provenance modal */}
      {prov && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-6" onClick={() => setProv(null)}>
          <div className="panel max-h-[80vh] w-[560px] overflow-y-auto p-4" onClick={(e) => e.stopPropagation()}>
            <div className="flex items-center justify-between">
              <div className="label">Data provenance</div>
              <Badge kind={prov.data_class} />
            </div>
            <table className="mt-3 w-full text-[11px]">
              <tbody>
                {Object.entries(prov).map(([k, v]) => (
                  <tr key={k} className="border-b border-ink-800">
                    <td className="py-1.5 pr-3 uppercase tracking-wider text-mute">{k}</td>
                    <td className="py-1.5 text-paper">{Array.isArray(v) ? v.join(", ") : String(v ?? "—")}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <div className="mt-3 flex justify-between">
              <img src={previewUrl(prov.scene_id)} alt="preview" className="h-28 border border-ink-700" />
              <button onClick={() => setProv(null)} className="btn self-end">Close</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
