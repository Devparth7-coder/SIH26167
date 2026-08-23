"use client";
import { useEffect, useState } from "react";
import Badge from "@/components/Badge";
import { api, DEMO_BBOX } from "@/lib/api";

const METHODS = ["pixel_difference", "ndvi_difference", "ndwi_difference", "ssim", "composite"];

export default function Research() {
  const [name, setName] = useState("Vegetation Change Detection — method comparison");
  const [dateA, setDateA] = useState("2019-10-15");
  const [dateB, setDateB] = useState("2025-10-15");
  const [methods, setMethods] = useState<string[]>(["pixel_difference", "ndvi_difference", "composite"]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [latest, setLatest] = useState<any | null>(null);
  const [history, setHistory] = useState<any[]>([]);

  const refresh = () => api.experiments().then((r) => setHistory(r.experiments)).catch(() => {});
  useEffect(() => { refresh(); }, []);

  const toggle = (m: string) =>
    setMethods((ms) => (ms.includes(m) ? ms.filter((x) => x !== m) : [...ms, m]));

  const run = async () => {
    setBusy(true);
    setError(null);
    try {
      const r = await api.runExperiment(name, DEMO_BBOX, dateA, dateB, methods);
      setLatest(r);
      refresh();
    } catch (e: any) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  const exportCsv = (exp: any) => {
    const rows = [["method", "runtime_ms", "changed_area_km2", "changed_fraction", "region_count", "mean_magnitude"]];
    for (const r of exp.results) rows.push([r.method, r.runtime_ms, r.changed_area_km2, r.changed_fraction, r.region_count, r.mean_magnitude]);
    const blob = new Blob([rows.map((r) => r.join(",")).join("\n")], { type: "text/csv" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `experiment-${exp.id ?? "latest"}.csv`;
    a.click();
  };

  return (
    <div className="flex h-full overflow-hidden">
      <div className="w-96 shrink-0 overflow-y-auto border-r border-ink-700 bg-ink-950 p-4 text-xs">
        <div className="label">Research lab — new experiment</div>
        <p className="mt-1.5 text-[10px] text-mute">
          Run multiple change-detection methods on the same scene pair and compare their outputs.
          No method is treated as ground truth.
        </p>
        <label className="mt-3 block">
          <span className="text-[9px] uppercase tracking-widest text-mute">Experiment name</span>
          <input value={name} onChange={(e) => setName(e.target.value)}
            className="mt-1 w-full border border-ink-700 bg-ink-900 px-2 py-1.5 outline-none focus:border-accent-dim" />
        </label>
        <div className="mt-3 grid grid-cols-2 gap-2">
          <label className="block">
            <span className="text-[9px] uppercase tracking-widest text-mute">Date A</span>
            <input type="date" value={dateA} onChange={(e) => setDateA(e.target.value)}
              className="mt-1 w-full border border-ink-700 bg-ink-900 px-2 py-1.5 outline-none" />
          </label>
          <label className="block">
            <span className="text-[9px] uppercase tracking-widest text-mute">Date B</span>
            <input type="date" value={dateB} onChange={(e) => setDateB(e.target.value)}
              className="mt-1 w-full border border-ink-700 bg-ink-900 px-2 py-1.5 outline-none" />
          </label>
        </div>
        <div className="label mt-3 mb-1">Methods</div>
        {METHODS.map((m) => (
          <label key={m} className="flex items-center gap-2 py-0.5 text-[11px] text-paper">
            <input type="checkbox" checked={methods.includes(m)} onChange={() => toggle(m)} className="accent-[#4cc3e8]" />
            {m.replace(/_/g, " ")}
          </label>
        ))}
        <div className="mt-1.5 text-[9px] text-mute">Dataset: Vardan Basin demo region (SYNTHETIC)</div>
        <button onClick={run} disabled={busy || methods.length === 0} className="btn btn-primary mt-3 w-full py-2">
          {busy ? "Running…" : "Run experiment"}
        </button>
        {error && <div className="mt-2 text-[10px] text-rose-400">{error}</div>}

        <div className="label mt-6 mb-1">Past experiments</div>
        {history.map((h) => (
          <button key={h.id} onClick={() => setLatest(h)}
            className="mb-1 block w-full border border-ink-800 p-2 text-left text-[10px] hover:border-accent-dim">
            <span className="text-paper">{h.name}</span>
            <span className="block text-mute">{h.date_a} → {h.date_b} · {h.methods.length} methods</span>
          </button>
        ))}
      </div>

      <div className="min-w-0 flex-1 overflow-y-auto p-5 text-xs">
        <div className="flex items-center gap-3">
          <div className="label">Results</div>
          <Badge kind="SYNTHETIC" />
          {latest && (
            <button onClick={() => exportCsv(latest)} className="btn ml-auto">Export CSV</button>
          )}
        </div>
        {!latest && <div className="mt-3 text-mute">Run or select an experiment.</div>}
        {latest && (
          <>
            <table className="mt-3 w-full border border-ink-700 text-[11px]">
              <thead>
                <tr className="bg-ink-850 text-left text-[9px] uppercase tracking-widest text-mute">
                  {["Method", "Runtime (ms)", "Changed area (km²)", "Changed fraction", "Regions", "Mean magnitude"].map((h) => (
                    <th key={h} className="border-b border-ink-700 px-3 py-2">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {latest.results.map((r: any) => (
                  <tr key={r.method} className="border-b border-ink-800 text-paper">
                    <td className="px-3 py-2 font-bold">{r.method.replace(/_/g, " ")}</td>
                    <td className="px-3 py-2">{r.runtime_ms}</td>
                    <td className="px-3 py-2">{r.changed_area_km2}</td>
                    <td className="px-3 py-2">{(r.changed_fraction * 100).toFixed(2)}%</td>
                    <td className="px-3 py-2">{r.region_count}</td>
                    <td className="px-3 py-2">{r.mean_magnitude}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            {/* bar comparison */}
            <div className="label mt-6 mb-2">Changed-area comparison</div>
            <div className="space-y-2">
              {latest.results.map((r: any) => {
                const max = Math.max(...latest.results.map((x: any) => x.changed_area_km2), 0.001);
                return (
                  <div key={r.method} className="flex items-center gap-3">
                    <span className="w-36 text-[10px] text-mute">{r.method.replace(/_/g, " ")}</span>
                    <div className="h-4 flex-1 border border-ink-700 bg-ink-900">
                      <div className="h-full bg-accent/40" style={{ width: `${(r.changed_area_km2 / max) * 100}%` }} />
                    </div>
                    <span className="w-20 text-right text-[10px] text-paper">{r.changed_area_km2} km²</span>
                  </div>
                );
              })}
            </div>
            <div className="mt-4 border border-ink-800 p-2 text-[10px] italic text-mute">
              {latest.note ?? "Scores are per-method outputs on the same scene pair; no method is assumed to be ground truth."}
            </div>
          </>
        )}
      </div>
    </div>
  );
}
