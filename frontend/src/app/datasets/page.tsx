"use client";
import { useEffect, useState } from "react";
import Badge from "@/components/Badge";
import { api, DEMO_BBOX, previewUrl, Scene } from "@/lib/api";

export default function Datasets() {
  const [providers, setProviders] = useState<any[]>([]);
  const [scenes, setScenes] = useState<Scene[]>([]);
  const [prov, setProv] = useState<Scene | null>(null);

  useEffect(() => {
    api.health().then((h) => setProviders(h.components.providers)).catch(() => {});
    api.scenes(DEMO_BBOX).then((r) => setScenes(r.scenes)).catch(() => {});
  }, []);

  return (
    <div className="h-full overflow-y-auto p-5 text-xs">
      <div className="label">Imagery providers</div>
      <div className="mt-2 grid max-w-4xl grid-cols-1 gap-2 md:grid-cols-3">
        {providers.map((p) => (
          <div key={p.name} className="panel p-3">
            <div className="flex items-center justify-between">
              <span className="font-bold uppercase tracking-widest text-paper">{p.name}</span>
              <span className={`h-2 w-2 rounded-full ${p.available ? "bg-emerald-400" : "bg-ink-600"}`} />
            </div>
            <div className="mt-1"><Badge kind={p.data_class} /></div>
            <p className="mt-1.5 text-[10px] leading-relaxed text-mute">{p.detail}</p>
          </div>
        ))}
      </div>

      <div className="label mt-8">Demo dataset — Vardan Basin scene catalogue</div>
      <p className="mt-1 max-w-3xl text-[10px] leading-relaxed text-mute">
        SYNTHETIC DEMONSTRATION DATA. Seven deterministic, procedurally generated annual scenes
        encoding a scripted land-cover story (river narrowing, forest clearing, built-up growth, a
        2022 linear structure and a 2023 abrupt clearing anomaly). Full generation code:
        backend/app/providers/demo.py. License CC0.
      </p>
      <div className="mt-3 grid max-w-6xl grid-cols-2 gap-3 md:grid-cols-4 lg:grid-cols-7">
        {scenes.map((s) => (
          <button key={s.scene_id} onClick={() => setProv(s)} className="group border border-ink-700 text-left hover:border-accent-dim">
            <img src={previewUrl(s.scene_id)} alt={s.scene_id} className="w-full" style={{ imageRendering: "pixelated" }} />
            <div className="p-1.5">
              <div className="text-[10px] font-bold text-paper">{s.acquisition_date.slice(0, 4)}</div>
              <div className="text-[8px] text-mute">{s.scene_id}</div>
            </div>
          </button>
        ))}
      </div>

      <div className="label mt-8">Supported real data paths</div>
      <div className="mt-2 max-w-3xl space-y-2 text-[10px] leading-relaxed text-mute">
        <p><span className="text-paper">LocalRasterProvider</span> — drop GeoTIFF/COG files plus a manifest.json into backend/data/local (requires rasterio). Band mapping, license and provenance are declared per file; data is served as OBSERVED.</p>
        <p><span className="text-paper">STACProvider</span> — set ORBITAL_STAC_API_URL (e.g. a public Earth Search endpoint for Sentinel-2 L2A) to search real catalog metadata. Raster COG windowed reads are on the research roadmap; the provider currently returns catalog metadata + preview asset URLs and never fabricates results when offline.</p>
      </div>

      {prov && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-6" onClick={() => setProv(null)}>
          <div className="panel max-h-[80vh] w-[540px] overflow-y-auto p-4" onClick={(e) => e.stopPropagation()}>
            <div className="flex items-center justify-between">
              <div className="label">Data provenance — {prov.scene_id}</div>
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
            <button onClick={() => setProv(null)} className="btn mt-3">Close</button>
          </div>
        </div>
      )}
    </div>
  );
}
