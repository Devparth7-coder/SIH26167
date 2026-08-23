import type { Metadata } from "next";
import "./globals.css";
import "maplibre-gl/dist/maplibre-gl.css";
import Nav from "@/components/Nav";

export const metadata: Metadata = {
  title: "ORBITAL EYE — AI Earth Observation & Investigation System",
  description:
    "An AI-powered Earth observation laboratory for discovering, explaining and studying change across space and time.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="flex h-screen flex-col overflow-hidden font-mono">
        <Nav />
        <main className="min-h-0 flex-1 overflow-hidden">{children}</main>
      </body>
    </html>
  );
}
