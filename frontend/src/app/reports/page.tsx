"use client";
import { useEffect, useState } from "react";
import Badge from "@/components/Badge";
import { api } from "@/lib/api";

export default function Reports() {
  const [reports, setReports] = useState<any[]>([]);
  const [selected, setSelected] = useState<any | null>(null);
  const [md, setMd] = useState<string>("");

  useEffect(() => {
    api.reports().then((r) => setReports(r.reports)).catch(() => {});
  }, []);

  const open = async (r: any) => {
    setSelected(r);
    const res = await fetch(`/api/reports/${r.investigation_id}/export?fmt=markdown`);
    setMd(await res.text());
  };

  return (
    <div className="flex h-full">
      <div className="w-96 shrink-0 overflow-y-auto border-r border-ink-700 bg-ink-950 p-4 text-xs">
        <div className="label mb-2">Investigation reports</div>
        {reports.length === 0 && (
          <div className="text-[10px] text-mute">
            No reports yet. Run an investigation from the Investigate page — each run persists a
            full report here.
          </div>
        )}
        {reports.map((r) => (
          <button key={r.id} onClick={() => open(r)}
            className={`mb-1.5 block w-full border p-2.5 text-left ${selected?.id === r.id ? "border-accent-dim" : "border-ink-700 hover:border-ink-600"}`}>
            <div className="flex items-center justify-between">
              <span className="font-bold text-paper">{r.investigation_id}</span>
              {r.summary?.synthetic && <Badge kind="SYNTHETIC" />}
            </div>
            <div className="mt-1 text-[10px] text-mute">
              {r.summary?.regions_detected} regions · {r.summary?.changed_area_km2} km² changed ·
              veg {r.summary?.veg_delta_pp > 0 ? "+" : ""}{r.summary?.veg_delta_pp} pp
            </div>
            <div className="text-[9px] text-mute">{new Date(r.created_at).toLocaleString()}</div>
          </button>
        ))}
      </div>
      <div className="min-w-0 flex-1 overflow-y-auto p-5">
        {!selected && <div className="text-xs text-mute">Select a report.</div>}
        {selected && (
          <>
            <div className="mb-3 flex gap-1.5">
              {(["markdown", "json", "csv", "geojson"] as const).map((f) => (
                <a key={f} href={`/api/reports/${selected.investigation_id}/export?fmt=${f}`} className="btn">
                  Download {f}
                </a>
              ))}
            </div>
            <pre className="max-w-4xl whitespace-pre-wrap break-words border border-ink-700 bg-ink-900 p-5 text-[11px] leading-relaxed text-paper">
              {md}
            </pre>
          </>
        )}
      </div>
    </div>
  );
}
