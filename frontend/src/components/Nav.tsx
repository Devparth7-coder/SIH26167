"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

const ROUTES = [
  ["/explore", "Explore"],
  ["/investigate", "Investigate"],
  ["/anomaly", "Anomaly"],
  ["/timeline", "Timeline"],
  ["/research", "Research"],
  ["/reports", "Reports"],
  ["/datasets", "Datasets"],
  ["/settings", "Settings"],
] as const;

export default function Nav() {
  const path = usePathname();
  const [online, setOnline] = useState<boolean | null>(null);
  useEffect(() => {
    api.health().then(() => setOnline(true)).catch(() => setOnline(false));
    const t = setInterval(() => api.health().then(() => setOnline(true)).catch(() => setOnline(false)), 30000);
    return () => clearInterval(t);
  }, []);
  return (
    <header className="flex h-11 shrink-0 items-center gap-5 border-b border-ink-700 bg-ink-950 px-4">
      <Link href="/" className="flex items-center gap-2">
        <span className="inline-block h-2.5 w-2.5 rounded-full border border-accent-dim bg-accent/30" />
        <span className="font-mono text-xs font-bold tracking-[0.3em] text-paper">ORBITAL EYE</span>
      </Link>
      <nav className="flex gap-1 overflow-x-auto">
        {ROUTES.map(([href, name]) => (
          <Link
            key={href}
            href={href}
            className={`px-2.5 py-1 font-mono text-[10px] uppercase tracking-[0.18em] transition-colors ${
              path?.startsWith(href) ? "text-accent" : "text-mute hover:text-paper"
            }`}
          >
            {name}
          </Link>
        ))}
      </nav>
      <div className="ml-auto flex items-center gap-3">
        <span className="border border-yellow-700/60 px-2 py-0.5 font-mono text-[9px] uppercase tracking-[0.15em] text-yellow-500">
          Demo Mode · Synthetic Data
        </span>
        <span className="flex items-center gap-1.5 font-mono text-[10px] uppercase tracking-widest text-mute">
          System
          <span
            className={`pulse-dot inline-block h-1.5 w-1.5 rounded-full ${
              online === null ? "bg-mute" : online ? "bg-emerald-400" : "bg-rose-500"
            }`}
          />
          {online === null ? "…" : online ? "Online" : "Offline"}
        </span>
      </div>
    </header>
  );
}
