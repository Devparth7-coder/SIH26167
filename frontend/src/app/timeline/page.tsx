"use client";
import { useEffect, useMemo, useRef, useState } from "react";
import Badge from "@/components/Badge";
import { api, DEMO_BBOX, LAYERS, previewUrl, Scene } from "@/lib/api";

export default function Timeline() {
  const [scenes, setScenes] = useState<Scene[]>([]);
  const [left, setLeft] = useState("2021");
  const [right, setRight] = useState("2025");
  const [layer, setLayer] = useState("true_color");
  const [swipe, setSwipe] = useState(50);
  const [mode, setMode] = useState<"swipe" | "side">("swipe");
  const [change, setChange] = useState<any | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const containerRef = useRef<HTMLDivElement>(null);
  const dragging = useRef(false);

  useEffect(() => {
    api.scenes(DEMO_BBOX).then((r) => setScenes(r.scenes)).catch(() => {});
  }, []);

  const sceneL = useMemo(() => scenes.find((s) => s.acquisition_date.startsWith(left)), [scenes, left]);
  const sceneR = useMemo(() => scenes.find((s) => s.acquisition_date.startsWith(right)), [scenes, right]);
  const years = useMemo(() => scenes.map((s) => s.acquisition_date.slice(0, 4)), [scenes]);

  const analyze = async () => {
    if (!sceneL || !sceneR) return;
    setBusy(true);
    setError(null);
    try {
      const r = await api.analyzeChange(DEMO_BBOX, sceneL.acquisition_date, sceneR.acquisition_date);
      setChange(r);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  const onMove = (clientX: number) => {
    if (!dragging.current || !containerRef.current) return;
    const rect = containerRef.current.getBoundingClientRect();
    setSwipe(Math.max(2, Math.min(98, ((clientX - rect.left) / rect.width) * 100)));
  };

  return (
    <div className="flex h-full">
      <div className="flex min-w-0 flex-1 flex-col p-4">
        <div className="mb-3 flex flex-wrap items-center gap-3">
          <div className="label">Temporal comparison</div>
          <select value={layer} onChange={(e) => setLayer(e.target.value)}
            className="border border-ink-700 bg-ink-900 px-2 py-1 text-[11px] outline-none">
            {LAYERS.map((l) => <option key={l.id} value={l.id}>{l.name}</option>)}
          </select>
          <div className="flex border border-ink-700">
            {(["swipe", "side"] as const).map((m) => (
              <button key={m} onClick={() => setMode(m)}
                className={`px-3 py-1 text-[10px] uppercase tracking-widest ${mode === m ? "bg-accent-faint text-accent" : "text-mute"}`}>
                {m === "swipe" ? "Swipe" : "Side by side"}
              </button>
            ))}
          </div>
          <button onClick={analyze} disabled={busy || !sceneL || !sceneR} className="btn btn-primary ml-auto">
            {busy ? "Analyzing…" : "Analyze change"}
          </button>
        </div>

        {/* viewer */}
        <div className="relative min-h-0 flex-1 border border-ink-700 bg-ink-900">
          {sceneL && sceneR && mode === "swipe" && (
            <div
              ref={containerRef}
              className="relative h-full w-full select-none overflow-hidden"
              onMouseMove={(e) => onMove(e.clientX)}
              onMouseUp={() => (dragging.current = false)}
              onMouseLeave={() => (dragging.current = false)}
              onTouchMove={(e) => onMove(e.touches[0].clientX)}
              onTouchEnd={() => (dragging.current = false)}
            >
              <img src={previewUrl(sceneR.scene_id, layer)} alt={`${right} scene`}
                className="absolute inset-0 h-full w-full object-contain" style={{ imageRendering: "pixelated" }} draggable={false} />
              <div className="absolute inset-0 overflow-hidden" style={{ width: `${swipe}%` }}>
                <img src={previewUrl(sceneL.scene_id, layer)} alt={`${left} scene`}
                  className="h-full object-contain" draggable={false}
                  style={{ width: containerRef.current?.clientWidth ?? "100%", maxWidth: "none", imageRendering: "pixelated" }} />
              </div>
              <div
                className="absolute top-0 z-10 flex h-full w-1 cursor-ew-resize items-center bg-accent"
                style={{ left: `${swipe}%` }}
                onMouseDown={() => (dragging.current = true)}
                onTouchStart={() => (dragging.current = true)}
                role="slider" aria-label="comparison divider" aria-valuenow={Math.round(swipe)}
              >
                <span className="-ml-2.5 flex h-6 w-6 items-center justify-center rounded-full border border-accent bg-ink-950 text-[9px] text-accent">⇔</span>
              </div>
              <span className="absolute left-2 top-2 border border-ink-600 bg-ink-950/80 px-2 py-0.5 text-[10px] text-paper">{left} · {sceneL.scene_id}</span>
              <span className="absolute right-2 top-2 border border-ink-600 bg-ink-950/80 px-2 py-0.5 text-[10px] text-paper">{right} · {sceneR.scene_id}</span>
              <span className="absolute bottom-2 right-2"><Badge kind="SYNTHETIC" /></span>
            </div>
          )}
          {sceneL && sceneR && mode === "side" && (
            <div className="grid h-full grid-cols-2 gap-px bg-ink-700">
              {[{ s: sceneL, y: left }, { s: sceneR, y: right }].map(({ s, y }) => (
                <div key={y} className="relative bg-ink-900">
                  <img src={previewUrl(s.scene_id, layer)} alt={`${y} scene`}
                    className="h-full w-full object-contain" style={{ imageRendering: "pixelated" }} />
                  <span className="absolute left-2 top-2 border border-ink-600 bg-ink-950/80 px-2 py-0.5 text-[10px] text-paper">{y} · {s.acquisition_date}</span>
                </div>
              ))}
            </div>
          )}
          {(!sceneL || !sceneR) && (
            <div className="flex h-full items-center justify-center text-xs text-mute">Loading scenes…</div>
          )}
        </div>

        {/* timeline scrubber */}
        <div className="mt-3 flex items-center gap-2">
          <span className="label">Left</span>
          {years.map((y) => (
            <button key={`l${y}`} onClick={() => setLeft(y)}
              className={`border px-2 py-1 text-[10px] ${left === y ? "border-accent-dim text-accent" : "border-ink-700 text-mute"}`}>{y}</button>
          ))}
          <span className="label ml-4">Right</span>
          {years.map((y) => (
            <button key={`r${y}`} onClick={() => setRight(y)}
              className={`border px-2 py-1 text-[10px] ${right === y ? "border-accent-dim text-accent" : "border-ink-700 text-mute"}`}>{y}</button>
          ))}
        </div>
        {error && <div className="mt-2 text-[10px] text-rose-400">{error}</div>}
      </div>

      {/* change results */}
      <aside className="w-80 shrink-0 overflow-y-auto border-l border-ink-700 bg-ink-950 p-3 text-xs">
        <div className="label">Change detection result</div>
        {!change && <div className="mt-2 text-[10px] text-mute">Run &quot;Analyze change&quot; to compute the difference between the two selected dates. Output is computed from the rasters — nothing is precomputed.</div>}
        {change && (
          <div className="mt-2 space-y-3">
            <div className="flex items-center gap-2"><Badge kind="DETECTED" /><Badge kind="SYNTHETIC" /></div>
            <img src={change.heatmap_url} alt="change heatmap" className="w-full border border-ink-700 bg-ink-900" style={{ imageRendering: "pixelated" }} />
            <table className="w-full text-[10px]">
              <tbody>
                {Object.entries(change.stats).map(([k, v]) => (
                  <tr key={k} className="border-b border-ink-800">
                    <td className="py-1 pr-2 uppercase tracking-wider text-mute">{k.replace(/_/g, " ")}</td>
                    <td className="py-1 text-paper">{String(v)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <div className="label">Regions</div>
            {change.regions.slice(0, 8).map((r: any) => (
              <div key={r.region_id} className="border border-ink-800 p-1.5 text-[10px]">
                <span className="text-paper">#{r.region_id} {r.change_type.replace(/_/g, " ")}</span>
                <span className="float-right text-mute">{r.area_km2} km²</span>
              </div>
            ))}
            <div className="text-[9px] italic text-mute">{change.note}</div>
          </div>
        )}
      </aside>
    </div>
  );
}
