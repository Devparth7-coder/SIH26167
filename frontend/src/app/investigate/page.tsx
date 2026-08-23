"use client";
import { Suspense, useMemo, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import MapView from "@/components/MapView";
import Badge from "@/components/Badge";
import { api, DEMO_BBOX, Investigation, TraceEvent } from "@/lib/api";

const AGENT_ORDER = ["Orchestrator", "VegetationAgent", "GeoAgent", "ChangeAgent", "VisionAgent", "TemporalAgent", "EvidenceAgent", "ReportAgent"];

export default function Page() {
  return (
    <Suspense>
      <Investigate />
    </Suspense>
  );
}

function Investigate() {
  const params = useSearchParams();
  const initialBbox = useMemo(() => {
    const raw = params.get("bbox");
    if (raw) {
      const p = raw.split(",").map(Number);
      if (p.length === 4 && p.every((v) => Number.isFinite(v))) {
        return { west: p[0], south: p[1], east: p[2], north: p[3] };
      }
    }
    return DEMO_BBOX;
  }, [params]);

  const [bbox, setBbox] = useState(initialBbox);
  const [dateA, setDateA] = useState("2021-10-15");
  const [dateB, setDateB] = useState("2025-10-15");
  const [running, setRunning] = useState(false);
  const [plan, setPlan] = useState<string[]>([]);
  const [trace, setTrace] = useState<TraceEvent[]>([]);
  const [inv, setInv] = useState<Investigation | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [selectedEvent, setSelectedEvent] = useState<TraceEvent | null>(null);
  const [highlight, setHighlight] = useState<[number, number, number, number] | null>(null);
  const [question, setQuestion] = useState("");
  const [qa, setQa] = useState<{ q: string; a: string; kind: string; grounding: string[] }[]>([]);
  const [tab, setTab] = useState<"findings" | "evidence" | "trace" | "report">("findings");
  const esRef = useRef<EventSource | null>(null);

  const start = () => {
    setRunning(true);
    setError(null);
    setInv(null);
    setTrace([]);
    setPlan([]);
    setSelectedEvent(null);
    const qs = `west=${bbox.west}&south=${bbox.south}&east=${bbox.east}&north=${bbox.north}&date_a=${dateA}&date_b=${dateB}`;
    const es = new EventSource(`/api/investigate/stream?${qs}`);
    esRef.current = es;
    es.addEventListener("plan", (e) => setPlan(JSON.parse((e as MessageEvent).data).plan));
    es.addEventListener("trace", (e) => {
      const ev = JSON.parse((e as MessageEvent).data) as TraceEvent;
      setTrace((t) => [...t.filter((x) => x.seq !== ev.seq), ev].sort((a, b) => a.seq - b.seq));
    });
    es.addEventListener("report_generated", (e) => {
      setInv(JSON.parse((e as MessageEvent).data));
      setRunning(false);
      setTab("findings");
      es.close();
    });
    es.addEventListener("analysis_failed", (e) => {
      setError(JSON.parse((e as MessageEvent).data).error);
      setRunning(false);
      es.close();
    });
    es.onerror = () => {
      if (!inv) setError((prev) => prev ?? "Stream interrupted — check that the region has imagery.");
      setRunning(false);
      es.close();
    };
  };

  const ask = async () => {
    if (!question.trim() || !inv) return;
    const q = question.trim();
    setQuestion("");
    try {
      const r = await api.ask(q, inv.investigation_id);
      setQa((prev) => [...prev, { q, a: r.answer, kind: r.kind, grounding: r.grounding }]);
    } catch (e: any) {
      setQa((prev) => [...prev, { q, a: `Error: ${e.message}`, kind: "SYSTEM", grounding: [] }]);
    }
  };

  const activeAgents = new Set(trace.map((t) => t.agent));
  const doneCount = trace.filter((t) => t.status === "done").length;

  const highlights = useMemo(() => {
    const hs: { bbox: [number, number, number, number]; label?: string; color?: string }[] = [];
    if (inv) {
      for (const r of inv.change.regions.slice(0, 6)) {
        hs.push({ bbox: r.bbox_lonlat, label: `#${r.region_id} ${r.change_type}`, color: "#f59e0b" });
      }
    }
    if (highlight) hs.push({ bbox: highlight, label: "evidence", color: "#4cc3e8" });
    return hs;
  }, [inv, highlight]);

  return (
    <div className="flex h-full">
      {/* left: map + controls */}
      <div className="relative min-w-0 flex-1">
        <MapView
          center={[(bbox.west + bbox.east) / 2, (bbox.south + bbox.north) / 2]}
          zoom={11.4}
          selection={[bbox.west, bbox.south, bbox.east, bbox.north]}
          highlights={highlights}
          overlays={
            inv?.heatmap_url
              ? [{ id: "chg", url: inv.heatmap_url, bbox: [DEMO_BBOX.west, DEMO_BBOX.south, DEMO_BBOX.east, DEMO_BBOX.north], opacity: 0.85 }]
              : []
          }
          onBoxSelect={(b) => setBbox({ west: b[0], south: b[1], east: b[2], north: b[3] })}
        />
        <div className="panel absolute left-3 top-3 z-10 w-72 p-3">
          <div className="label">Investigation setup</div>
          <div className="mt-2 grid grid-cols-2 gap-2">
            <label className="block">
              <span className="text-[9px] uppercase tracking-widest text-mute">Date A</span>
              <input type="date" value={dateA} onChange={(e) => setDateA(e.target.value)}
                className="mt-0.5 w-full border border-ink-700 bg-ink-900 px-2 py-1 text-[11px] outline-none focus:border-accent-dim" />
            </label>
            <label className="block">
              <span className="text-[9px] uppercase tracking-widest text-mute">Date B</span>
              <input type="date" value={dateB} onChange={(e) => setDateB(e.target.value)}
                className="mt-0.5 w-full border border-ink-700 bg-ink-900 px-2 py-1 text-[11px] outline-none focus:border-accent-dim" />
            </label>
          </div>
          <div className="mt-1.5 text-[9px] text-mute">
            Region: [{[bbox.west, bbox.south, bbox.east, bbox.north].map((v) => v.toFixed(3)).join(", ")}]
            <br />Shift+drag on map to change.
          </div>
          <button onClick={start} disabled={running} className="btn btn-primary mt-2.5 w-full py-2">
            {running ? "Investigating…" : "What happened here?"}
          </button>
          {error && <div className="mt-2 border border-rose-900 bg-rose-950/40 p-2 text-[10px] text-rose-400">{error}</div>}
        </div>

        {/* agent pipeline visual */}
        {(running || trace.length > 0) && (
          <div className="panel absolute bottom-6 left-3 z-10 flex items-center gap-1 px-3 py-2">
            {AGENT_ORDER.map((a, i) => {
              const evs = trace.filter((t) => t.agent === a);
              const state = evs.some((e) => e.status === "failed")
                ? "failed"
                : evs.length > 0
                ? "done"
                : running
                ? "pending"
                : "idle";
              return (
                <div key={a} className="flex items-center gap-1">
                  {i > 0 && <span className="text-[8px] text-ink-600">→</span>}
                  <span
                    className={`px-1.5 py-0.5 text-[8px] uppercase tracking-wider ${
                      state === "done"
                        ? "border border-accent-dim text-accent"
                        : state === "failed"
                        ? "border border-rose-700 text-rose-400"
                        : "border border-ink-700 text-mute"
                    } ${running && state === "pending" ? "pulse-dot" : ""}`}
                  >
                    {a.replace("Agent", "")}
                  </span>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* right: results panel */}
      <aside className="flex w-[430px] shrink-0 flex-col border-l border-ink-700 bg-ink-950">
        <div className="flex border-b border-ink-700">
          {(["findings", "evidence", "trace", "report"] as const).map((t) => (
            <button key={t} onClick={() => setTab(t)}
              className={`flex-1 py-2 text-[10px] uppercase tracking-[0.18em] ${tab === t ? "bg-ink-850 text-accent" : "text-mute hover:text-paper"}`}>
              {t}
              {t === "trace" && trace.length > 0 && <span className="ml-1 text-accent">({doneCount})</span>}
            </button>
          ))}
        </div>
        <div className="min-h-0 flex-1 overflow-y-auto p-3 text-xs">
          {!inv && !running && trace.length === 0 && (
            <div className="space-y-3 text-mute">
              <p className="text-[11px] leading-relaxed">
                Select a region and period, then run <span className="text-accent">WHAT HAPPENED HERE?</span> —
                the multi-agent pipeline compares imagery, computes NDVI/NDWI/built-up indices,
                detects and classifies change regions, generates hypotheses, and produces an
                evidence-backed report.
              </p>
              <div className="border border-yellow-800/50 p-2 text-[10px] text-yellow-600">
                DEMO MODE — analysis runs on SYNTHETIC DEMONSTRATION DATA (fictional Vardan Basin).
              </div>
            </div>
          )}

          {running && plan.length > 0 && !inv && (
            <div>
              <div className="label mb-2">Investigation plan</div>
              <ol className="space-y-1">
                {plan.map((p, i) => (
                  <li key={i} className="flex gap-2 text-[10px] text-mute">
                    <span className="text-accent">{String(i + 1).padStart(2, "0")}</span>
                    {p}
                  </li>
                ))}
              </ol>
              <div className="label mb-1 mt-4">Live trace</div>
              <TraceList trace={trace} onSelect={setSelectedEvent} />
            </div>
          )}

          {tab === "trace" && trace.length > 0 && !running && (
            <TraceList trace={trace} onSelect={setSelectedEvent} />
          )}

          {tab === "findings" && inv && (
            <Findings inv={inv} />
          )}

          {tab === "evidence" && inv && (
            <div className="space-y-1.5">
              <div className="text-[10px] text-mute">Click an item to highlight its region on the map.</div>
              {inv.evidence.map((e) => (
                <button key={e.id} onClick={() => e.highlight_bbox && setHighlight(e.highlight_bbox)}
                  className="block w-full border border-ink-700 p-2 text-left hover:border-accent-dim">
                  <div className="flex items-center justify-between">
                    <span className="font-bold text-accent">{e.id}</span>
                    <Badge kind={e.kind} />
                  </div>
                  <div className="mt-1 text-[11px] text-paper">{e.claim}</div>
                  {e.highlight_bbox && <div className="mt-0.5 text-[9px] text-mute">▸ has map region</div>}
                </button>
              ))}
            </div>
          )}

          {tab === "report" && inv && (
            <div>
              <div className="mb-2 flex flex-wrap gap-1.5">
                {(["markdown", "json", "csv", "geojson"] as const).map((f) => (
                  <a key={f} href={`/api/reports/${inv.investigation_id}/export?fmt=${f}`} className="btn">
                    Export {f}
                  </a>
                ))}
              </div>
              <pre className="whitespace-pre-wrap break-words border border-ink-700 bg-ink-900 p-3 text-[10px] leading-relaxed text-paper">
                {inv.report.markdown}
              </pre>
            </div>
          )}
        </div>

        {/* assistant */}
        {inv && (
          <div className="border-t border-ink-700 p-3">
            <div className="label mb-1.5">Ask the analyst (grounded in this investigation)</div>
            <div className="max-h-40 space-y-2 overflow-y-auto">
              {qa.map((x, i) => (
                <div key={i}>
                  <div className="text-[10px] text-accent">▸ {x.q}</div>
                  <div className="mt-0.5 text-[10px] leading-relaxed text-paper">{x.a}</div>
                  {x.grounding.length > 0 && (
                    <div className="mt-0.5 text-[9px] text-mute">Evidence: {x.grounding.join(", ")}</div>
                  )}
                </div>
              ))}
            </div>
            <div className="mt-2 flex gap-1.5">
              <input value={question} onChange={(e) => setQuestion(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && ask()}
                placeholder="e.g. How has vegetation changed and why?"
                className="w-full border border-ink-700 bg-ink-900 px-2 py-1.5 text-[11px] outline-none focus:border-accent-dim" />
              <button onClick={ask} className="btn">Ask</button>
            </div>
          </div>
        )}
      </aside>

      {/* trace event modal */}
      {selectedEvent && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-6" onClick={() => setSelectedEvent(null)}>
          <div className="panel max-h-[80vh] w-[600px] overflow-y-auto p-4" onClick={(e) => e.stopPropagation()}>
            <div className="flex items-center justify-between">
              <div className="label">Trace event #{selectedEvent.seq} — {selectedEvent.agent}</div>
              <Badge kind={selectedEvent.status === "done" ? "OBSERVED" : "SYSTEM"} className="uppercase" />
            </div>
            <div className="mt-2 text-sm text-paper">{selectedEvent.event}</div>
            <table className="mt-3 w-full text-[10px]">
              <tbody>
                <Row k="t offset" v={`${selectedEvent.t_offset_s}s`} />
                <Row k="duration" v={`${selectedEvent.duration_ms} ms`} />
                <Row k="model" v={selectedEvent.model ?? "—"} />
                <Row k="source" v={selectedEvent.source ?? "—"} />
              </tbody>
            </table>
            <div className="label mt-3">Inputs</div>
            <pre className="mt-1 max-h-32 overflow-auto border border-ink-800 bg-ink-900 p-2 text-[9px] text-mute">{JSON.stringify(selectedEvent.inputs, null, 2)}</pre>
            <div className="label mt-2">Outputs</div>
            <pre className="mt-1 max-h-48 overflow-auto border border-ink-800 bg-ink-900 p-2 text-[9px] text-mute">{JSON.stringify(selectedEvent.outputs, null, 2)}</pre>
            <button onClick={() => setSelectedEvent(null)} className="btn mt-3">Close</button>
          </div>
        </div>
      )}
    </div>
  );
}

function Row({ k, v }: { k: string; v: string }) {
  return (
    <tr className="border-b border-ink-800">
      <td className="py-1 pr-3 uppercase tracking-wider text-mute">{k}</td>
      <td className="py-1 text-paper">{v}</td>
    </tr>
  );
}

function TraceList({ trace, onSelect }: { trace: TraceEvent[]; onSelect: (e: TraceEvent) => void }) {
  return (
    <div className="space-y-1">
      {trace.map((ev) => (
        <button key={ev.seq} onClick={() => onSelect(ev)}
          className="flex w-full items-center gap-2 border border-ink-800 px-2 py-1.5 text-left hover:border-accent-dim">
          <span className="w-12 text-[9px] text-mute">[{ev.t_offset_s.toFixed(2)}s]</span>
          <span className={`h-1.5 w-1.5 rounded-full ${ev.status === "done" ? "bg-emerald-400" : ev.status === "failed" ? "bg-rose-500" : "bg-amber-400"}`} />
          <span className="w-24 shrink-0 text-[9px] uppercase tracking-wider text-accent">{ev.agent.replace("Agent", "")}</span>
          <span className="flex-1 truncate text-[10px] text-paper">{ev.event}</span>
          <span className="text-[9px] text-mute">{ev.duration_ms}ms</span>
        </button>
      ))}
    </div>
  );
}

function Findings({ inv }: { inv: Investigation }) {
  const veg = inv.vegetation;
  const wat = inv.water;
  const bu = inv.builtup;
  const dv = (veg.veg_fraction_after - veg.veg_fraction_before) * 100;
  const dw = (wat.water_fraction_after - wat.water_fraction_before) * 100;
  const proj = inv.temporal?.veg_trend_projection;
  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <span className="font-bold tracking-widest text-paper">{inv.investigation_id}</span>
        {inv.scenes.scene_a.data_class === "SYNTHETIC" && <Badge kind="SYNTHETIC" />}
      </div>

      <div className="grid grid-cols-3 gap-px border border-ink-700 bg-ink-700 text-center">
        <Metric label="Vegetation" value={`${dv >= 0 ? "+" : ""}${dv.toFixed(1)} pp`} kind="DERIVED" bad={dv < -1} />
        <Metric label="Water" value={`${dw >= 0 ? "+" : ""}${dw.toFixed(2)} pp`} kind="DERIVED" bad={dw < -0.3} />
        <Metric label="Built-up" value={`${bu.builtup_area_km2_delta >= 0 ? "+" : ""}${bu.builtup_area_km2_delta} km²`} kind="DERIVED" bad={bu.builtup_area_km2_delta > 0.3} />
      </div>

      <div>
        <div className="label mb-1">Change regions — <Badge kind="DETECTED" /></div>
        {inv.change.regions.slice(0, 5).map((r) => (
          <div key={r.region_id} className="mt-1 flex items-center justify-between border border-ink-800 px-2 py-1 text-[10px]">
            <span className="text-paper">#{r.region_id} {r.change_type.replace(/_/g, " ")}</span>
            <span className="text-mute">{r.area_km2} km² · mag {r.mean_magnitude}</span>
          </div>
        ))}
        <div className="mt-1 text-[9px] italic text-mute">{inv.change.regions[0]?.classification_note}</div>
      </div>

      <div>
        <div className="label mb-1">AI analysis — <Badge kind="AI DETECTED" /></div>
        <div className="border border-ink-800 p-2 text-[10px] leading-relaxed text-paper">{inv.vision.description}</div>
        <div className="mt-1 text-[9px] italic text-mute">{inv.vision.caveat} · {inv.vision.model_info}</div>
      </div>

      <div>
        <div className="label mb-1">Hypotheses — <Badge kind="INFERRED" /></div>
        {inv.hypotheses.map((h, i) => (
          <div key={i} className="mt-1 border border-ink-800 p-2">
            <div className="text-[10px] font-bold text-paper">{i + 1}. {h.hypothesis}</div>
            <div className="text-[9px] text-mute">{h.support}</div>
            <div className="mt-0.5 text-[9px] uppercase tracking-wider text-fuchsia-400">{h.status}</div>
          </div>
        ))}
      </div>

      {proj?.projection && (
        <div>
          <div className="label mb-1">Projection — <Badge kind="PREDICTED" /></div>
          <div className="border border-rose-900/50 p-2 text-[10px] text-paper">
            {proj.projection.map((p: any) => (
              <div key={p.year}>
                {p.year}: vegetation fraction ≈ {p.projected.toFixed(3)}{" "}
                <span className="text-mute">({p.lower.toFixed(3)} – {p.upper.toFixed(3)})</span>
              </div>
            ))}
            <div className="mt-1 text-[9px] italic text-rose-400/80">MODEL PREDICTION — NOT OBSERVATION. {proj.disclaimer}</div>
          </div>
        </div>
      )}

      <div>
        <div className="label mb-1">Confidence (component-wise)</div>
        <table className="w-full text-[10px]">
          <tbody>
            <Row k="Model score" v={`${inv.confidence.model_score} (${inv.confidence.model_score_basis})`} />
            <Row k="Data quality" v={inv.confidence.data_quality} />
            <Row k="Temporal coverage" v={`${inv.confidence.temporal_coverage} — ${inv.confidence.temporal_coverage_basis}`} />
            <Row k="Evidence strength" v={`${inv.confidence.evidence_strength} — ${inv.confidence.evidence_strength_basis}`} />
          </tbody>
        </table>
        <div className="mt-1 text-[9px] italic text-mute">{inv.confidence.note}</div>
      </div>
    </div>
  );
}

function Metric({ label, value, kind, bad }: { label: string; value: string; kind: string; bad?: boolean }) {
  return (
    <div className="bg-ink-900 p-2">
      <div className="text-[8px] uppercase tracking-widest text-mute">{label}</div>
      <div className={`mt-0.5 text-sm font-bold ${bad ? "text-amber-400" : "text-paper"}`}>{value}</div>
      <div className="text-[7px] uppercase tracking-widest text-sky-500">{kind}</div>
    </div>
  );
}
