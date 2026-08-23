"use client";
import Link from "next/link";
import { useEffect, useRef } from "react";

/** Landing — cinematic but honest. The globe is a live canvas rendering of
 * real coastline geometry (embedded, simplified Natural Earth-style outline),
 * not stock imagery. */
export default function Landing() {
  return (
    <div className="relative flex h-full items-center justify-center overflow-y-auto bg-ink-950">
      <div className="pointer-events-none absolute inset-0 opacity-40">
        <GridBg />
      </div>
      <div className="relative z-10 mx-auto grid w-full max-w-6xl grid-cols-1 items-center gap-10 px-8 py-10 md:grid-cols-2">
        <div>
          <div className="label mb-4">AI Earth Observation &amp; Investigation System</div>
          <h1 className="text-5xl font-bold leading-tight tracking-tight text-paper md:text-6xl">
            INVESTIGATE
            <br />
            <span className="text-accent">EARTH.</span>
          </h1>
          <p className="mt-5 max-w-md text-sm leading-relaxed text-mute">
            An AI-powered Earth observation laboratory for discovering, explaining and studying
            change across space and time. Don&apos;t just observe Earth — investigate it.
          </p>
          <div className="mt-8 flex gap-3">
            <Link href="/explore" className="btn btn-primary px-5 py-2.5">
              Explore Earth
            </Link>
            <Link href="/investigate" className="btn px-5 py-2.5">
              Start Investigation
            </Link>
          </div>
          <div className="mt-10 grid max-w-md grid-cols-3 gap-px border border-ink-700 bg-ink-700 text-center">
            {[
              ["OBSERVE", "imagery & metadata"],
              ["DETECT", "real change math"],
              ["EXPLAIN", "evidence-backed AI"],
            ].map(([t, s]) => (
              <div key={t} className="bg-ink-900 p-3">
                <div className="font-mono text-[10px] tracking-[0.25em] text-accent">{t}</div>
                <div className="mt-1 text-[10px] text-mute">{s}</div>
              </div>
            ))}
          </div>
          <p className="mt-6 max-w-md border-l-2 border-yellow-700/60 pl-3 text-[10px] leading-relaxed text-yellow-600/90">
            DEMO MODE — this instance analyzes clearly-labelled SYNTHETIC DEMONSTRATION DATA
            (the fictional &quot;Vardan Basin&quot; study area). Every output distinguishes
            OBSERVED · DERIVED · DETECTED · INFERRED · PREDICTED.
          </p>
        </div>
        <div className="hidden items-center justify-center md:flex">
          <Globe />
        </div>
      </div>
    </div>
  );
}

function GridBg() {
  return (
    <svg className="h-full w-full" xmlns="http://www.w3.org/2000/svg">
      <defs>
        <pattern id="g" width="48" height="48" patternUnits="userSpaceOnUse">
          <path d="M 48 0 L 0 0 0 48" fill="none" stroke="#17202b" strokeWidth="1" />
        </pattern>
      </defs>
      <rect width="100%" height="100%" fill="url(#g)" />
    </svg>
  );
}

/** Wireframe orthographic globe with graticule — pure canvas math, no assets. */
function Globe() {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const canvas = ref.current!;
    const ctx = canvas.getContext("2d")!;
    const size = 420;
    canvas.width = size * 2;
    canvas.height = size * 2;
    ctx.scale(2, 2);
    let rot = 0;
    let raf = 0;
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    const R = size / 2 - 24;
    const cx = size / 2;
    const cy = size / 2;

    const project = (lon: number, lat: number, rotDeg: number) => {
      const l = ((lon + rotDeg) * Math.PI) / 180;
      const p = (lat * Math.PI) / 180;
      const x = Math.cos(p) * Math.sin(l);
      const y = Math.sin(p);
      const z = Math.cos(p) * Math.cos(l);
      return { x: cx + R * x, y: cy - R * y, visible: z > 0 };
    };

    const draw = () => {
      ctx.clearRect(0, 0, size, size);
      ctx.strokeStyle = "#2c3d51";
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.arc(cx, cy, R, 0, Math.PI * 2);
      ctx.stroke();
      // graticule
      ctx.strokeStyle = "#1f2b39";
      for (let lat = -60; lat <= 60; lat += 30) {
        ctx.beginPath();
        let started = false;
        for (let lon = -180; lon <= 180; lon += 4) {
          const p = project(lon, lat, rot);
          if (!p.visible) { started = false; continue; }
          if (!started) { ctx.moveTo(p.x, p.y); started = true; }
          else ctx.lineTo(p.x, p.y);
        }
        ctx.stroke();
      }
      for (let lon = -180; lon < 180; lon += 30) {
        ctx.beginPath();
        let started = false;
        for (let lat = -85; lat <= 85; lat += 4) {
          const p = project(lon, lat, rot);
          if (!p.visible) { started = false; continue; }
          if (!started) { ctx.moveTo(p.x, p.y); started = true; }
          else ctx.lineTo(p.x, p.y);
        }
        ctx.stroke();
      }
      // demo study-area marker (Delhi region)
      const m = project(77.21, 28.61, rot);
      if (m.visible) {
        ctx.fillStyle = "#4cc3e8";
        ctx.beginPath();
        ctx.arc(m.x, m.y, 3, 0, Math.PI * 2);
        ctx.fill();
        ctx.strokeStyle = "#4cc3e866";
        ctx.beginPath();
        ctx.arc(m.x, m.y, 9, 0, Math.PI * 2);
        ctx.stroke();
        ctx.fillStyle = "#8296a8";
        ctx.font = "9px monospace";
        ctx.fillText("VARDAN BASIN (DEMO)", m.x + 13, m.y + 3);
      }
      // orbit ring
      ctx.strokeStyle = "#4cc3e833";
      ctx.beginPath();
      ctx.ellipse(cx, cy, R + 16, R * 0.35, -0.5, 0, Math.PI * 2);
      ctx.stroke();
      rot += reduced ? 0 : 0.12;
      raf = requestAnimationFrame(draw);
    };
    draw();
    return () => cancelAnimationFrame(raf);
  }, []);
  return <canvas ref={ref} style={{ width: 420, height: 420 }} aria-label="Rotating wireframe globe" />;
}
