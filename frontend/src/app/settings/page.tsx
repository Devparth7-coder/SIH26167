"use client";
import { useEffect, useState } from "react";
import Badge from "@/components/Badge";
import { api } from "@/lib/api";

export default function Settings() {
  const [health, setHealth] = useState<any | null>(null);
  const [err, setErr] = useState(false);

  const refresh = () => api.health().then((h) => { setHealth(h); setErr(false); }).catch(() => setErr(true));
  useEffect(() => { refresh(); const t = setInterval(refresh, 15000); return () => clearInterval(t); }, []);

  return (
    <div className="h-full overflow-y-auto p-5 text-xs">
      <div className="label">System health</div>
      <div className="mt-2 grid max-w-3xl grid-cols-2 gap-2 md:grid-cols-3">
        <Stat name="API" ok={!!health} />
        <Stat name="Database" ok={health?.components?.database === "up"} />
        <Stat name="Demo provider" ok={health?.components?.providers?.find((p: any) => p.name === "demo")?.available} />
        <Stat name="Local raster provider" ok={health?.components?.providers?.find((p: any) => p.name === "local")?.available} optional />
        <Stat name="STAC provider" ok={health?.components?.providers?.find((p: any) => p.name === "stac")?.available} optional />
        <Stat name={`Vision adapter (${health?.components?.vision_adapter ?? "…"})`} ok={!!health} />
      </div>
      {err && <div className="mt-3 text-rose-400">Backend unreachable.</div>}

      <div className="label mt-8">Runtime configuration</div>
      <div className="mt-2 max-w-3xl space-y-2 text-[10px] leading-relaxed text-mute">
        <p>Configuration is environment-driven (prefix <span className="text-paper">ORBITAL_</span>) — no secrets are stored in code or exposed via the API. See .env.example in the repository.</p>
        <table className="w-full max-w-xl border border-ink-700 text-[10px]">
          <tbody>
            {[
              ["ORBITAL_DATABASE_URL", "SQLite (demo) / PostgreSQL+PostGIS (Docker)"],
              ["ORBITAL_STAC_API_URL", "optional public STAC endpoint"],
              ["ORBITAL_VISION_ADAPTER", "heuristic (default) | clip (requires torch)"],
              ["ORBITAL_API_KEY", "optional write-endpoint protection"],
              ["ORBITAL_RATE_LIMIT_PER_MINUTE", "per-IP sliding window limit"],
            ].map(([k, v]) => (
              <tr key={k} className="border-b border-ink-800">
                <td className="px-2 py-1.5 text-paper">{k}</td>
                <td className="px-2 py-1.5 text-mute">{v}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="label mt-8">Evidence-class legend</div>
      <div className="mt-2 flex max-w-3xl flex-wrap gap-2">
        {["OBSERVED", "DERIVED", "DETECTED", "AI DETECTED", "INFERRED", "PREDICTED", "SYNTHETIC"].map((k) => (
          <Badge key={k} kind={k} />
        ))}
      </div>
      <div className="mt-2 max-w-3xl space-y-1 text-[10px] text-mute">
        <p><b className="text-emerald-400">OBSERVED</b> — raw sensor/catalog data with provenance.</p>
        <p><b className="text-sky-400">DERIVED</b> — deterministic measurement computed from observed/synthetic rasters (NDVI, area, statistics).</p>
        <p><b className="text-amber-400">DETECTED</b> — output of a detection algorithm (change regions).</p>
        <p><b className="text-orange-400">AI DETECTED</b> — output of a vision model/adapter with score basis stated.</p>
        <p><b className="text-fuchsia-400">INFERRED</b> — hypothesis consistent with evidence; never asserted as fact.</p>
        <p><b className="text-rose-400">PREDICTED</b> — model extrapolation with uncertainty; not observation.</p>
        <p><b className="text-yellow-400">SYNTHETIC</b> — clearly-labelled demonstration data.</p>
      </div>

      <div className="label mt-8">Research roadmap (not yet implemented — honestly labelled)</div>
      <ul className="mt-2 max-w-3xl list-inside list-disc space-y-1 text-[10px] text-mute">
        <li>STAC COG windowed raster reads (rasterio range requests)</li>
        <li>CesiumJS 3D globe navigation mode</li>
        <li>Celery/Redis background job queue for large rasters (Docker services are provisioned)</li>
        <li>Segmentation-model land-cover classification adapter</li>
        <li>PDF report rendering (Markdown/JSON/CSV/GeoJSON exports are implemented)</li>
      </ul>
    </div>
  );
}

function Stat({ name, ok, optional = false }: { name: string; ok?: boolean; optional?: boolean }) {
  return (
    <div className="panel flex items-center justify-between px-3 py-2.5">
      <span className="uppercase tracking-widest text-mute">{name}</span>
      <span className={`h-2 w-2 rounded-full ${ok ? "bg-emerald-400" : optional ? "bg-ink-600" : "bg-rose-500"}`} />
    </div>
  );
}
