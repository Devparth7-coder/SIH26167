"use client";
import { useMemo, useState } from "react";
import MapView from "@/components/MapView";
import Badge from "@/components/Badge";
import Link from "next/link";
import { api, Anomaly, DEMO_BBOX } from "@/lib/api";

const LEVEL_COLOR: Record<string, string> = { HIGH: "#f43f5e", MEDIUM: "#f59e0b", LOW: "#38bdf8" };

export default function AnomalyPage() {
  const [result, setResult] = useState<any | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [selected, setSelected] = useState<Anomaly | null>(null);

  const scan = async () => {
    setBusy(true);
    setError(null);
    try {
      setResult(await api.anomalies(DEMO_BBOX));
    } catch (e: any) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  const highlights = useMemo(
    () =>
      (result?.anomalies ?? []).map((a: Anomaly) => ({
        bbox: a.bbox_lonlat,
        label: `#${a.rank} ${a.level}`,
        color: LEVEL_COLOR[a.level],
      })),
    [result]
  );

  return (
    <div className="flex h-full">
      <div className="relative min-w-0 flex-1">
        <MapView highlights={highlights} selection={selected ? selected.bbox_lonlat : null} />
        <div className="panel absolute left-3 top-3 z-10 w-72 p-3">
          <div className="label">Find something unusual</div>
          <p className="mt-1.5 text-[10px] leading-relaxed text-mute">
            Scans the full scene time series, scores every detected change region against the
            region&apos;s own temporal baseline (median/MAD robust z-score), and ranks statistical
            outliers. An anomaly is an outlier — <span className="text-paper">not</span> automatically a
            disaster, crime, or human-caused event.
          </p>
          <button onClick={scan} disabled={busy} className="btn btn-primary mt-2.5 w-full py-2">
            {busy ? "Scanning 7 scenes…" : "Scan region for anomalies"}
          </button>
          {error && <div className="mt-2 text-[10px] text-rose-400">{error}</div>}
        </div>
        <div className="panel absolute bottom-6 left-3 z-10 px-3 py-2">
          <div className="label mb-1">Legend</div>
          {Object.entries(LEVEL_COLOR).map(([lvl, c]) => (
            <div key={lvl} className="flex items-center gap-2 text-[10px] text-mute">
              <span className="inline-block h-2 w-2" style={{ background: c }} />
              {lvl} anomaly (z {lvl === "HIGH" ? "≥ 2.5" : lvl === "MEDIUM" ? "≥ 1.5" : "≥ 1.0"})
            </div>
          ))}
          <div className="mt-1 flex items-center gap-2 text-[10px] text-mute">
            <span className="inline-block h-2 w-2 border border-ink-600" /> NORMAL (below threshold)
          </div>
        </div>
      </div>

      <aside className="w-96 shrink-0 overflow-y-auto border-l border-ink-700 bg-ink-950 p-3 text-xs">
        <div className="flex items-center justify-between">
          <div className="label">Top anomalies</div>
          {result && <Badge kind={result.data_class} />}
        </div>
        {!result && <div className="mt-2 text-[10px] text-mute">No scan yet.</div>}
        {result && (
          <>
            <div className="mt-2 border border-ink-800 p-2 text-[10px] text-mute">
              Baseline: {result.baseline?.method} · median {result.baseline?.median_score} · σ*{" "}
              {result.baseline?.robust_sigma} · n={result.baseline?.sample_size} ·{" "}
              {result.pairs_analyzed} scene pairs
            </div>
            <div className="mt-2 space-y-2">
              {result.anomalies.map((a: Anomaly) => (
                <button key={a.rank} onClick={() => setSelected(a)}
                  className={`block w-full border p-2.5 text-left transition-colors ${selected?.rank === a.rank ? "border-accent-dim" : "border-ink-700 hover:border-ink-600"}`}>
                  <div className="flex items-center justify-between">
                    <span className="font-bold text-paper">#{String(a.rank).padStart(2, "0")}</span>
                    <Badge kind={a.level} />
                  </div>
                  <div className="mt-1 grid grid-cols-2 gap-x-2 text-[10px] text-mute">
                    <span>Period: {a.period}</span>
                    <span>z-score: <span className="text-paper">{a.z_score}</span></span>
                    <span>Type: {a.change_type.replace(/_/g, " ")}</span>
                    <span>Area: {a.area_km2} km²</span>
                    <span className="col-span-2">Centroid: {a.centroid_lonlat[1].toFixed(4)} N, {a.centroid_lonlat[0].toFixed(4)} E</span>
                  </div>
                  <div className="mt-1 text-[9px] italic text-mute">{a.note}</div>
                  <Link
                    href={`/investigate?bbox=${a.bbox_lonlat.join(",")}`}
                    className="mt-1.5 inline-block text-[9px] uppercase tracking-widest text-accent hover:underline"
                    onClick={(e) => e.stopPropagation()}
                  >
                    Investigate this anomaly →
                  </Link>
                </button>
              ))}
            </div>
            <div className="mt-3 border border-yellow-800/50 p-2 text-[9px] text-yellow-600">{result.note}</div>
          </>
        )}
      </aside>
    </div>
  );
}
