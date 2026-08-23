const COLORS: Record<string, string> = {
  OBSERVED: "border-emerald-700 text-emerald-400",
  DERIVED: "border-sky-700 text-sky-400",
  DETECTED: "border-amber-700 text-amber-400",
  "AI DETECTED": "border-orange-700 text-orange-400",
  INFERRED: "border-fuchsia-800 text-fuchsia-400",
  PREDICTED: "border-rose-800 text-rose-400",
  SYNTHETIC: "border-yellow-600 text-yellow-400",
  SYSTEM: "border-ink-600 text-mute",
  GROUNDED: "border-sky-700 text-sky-400",
  HIGH: "border-rose-700 text-rose-400",
  MEDIUM: "border-amber-700 text-amber-400",
  LOW: "border-sky-800 text-sky-500",
};

export default function Badge({ kind, className = "" }: { kind: string; className?: string }) {
  const key = Object.keys(COLORS).find((k) => kind.toUpperCase().startsWith(k)) ?? "SYSTEM";
  return (
    <span
      className={`inline-block border px-1.5 py-0.5 font-mono text-[9px] uppercase tracking-[0.15em] ${COLORS[key]} ${className}`}
    >
      {kind}
    </span>
  );
}
