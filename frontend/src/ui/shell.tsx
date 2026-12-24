"use client";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import dynamic from "next/dynamic";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import { ApiError, DEMO, queryString } from "@/lib/api";
import { play, setAmbient } from "@/lib/sound";
import { readFilters, useApp } from "@/lib/store";
import { Glyph, type GlyphName } from "./glyph";
import { Lens } from "./lens";
import { Palette } from "./palette";

const Scene = dynamic(() => import("@/scene/scene"), { ssr: false });

export const WORLDS: { href: string; name: string; glyph: GlyphName }[] = [
  { href: "/", name: "Marketplace", glyph: "core" },
  { href: "/time/", name: "Time", glyph: "time" },
  { href: "/map/", name: "Map", glyph: "map" },
  { href: "/products/", name: "Products", glyph: "products" },
  { href: "/people/", name: "People", glyph: "people" },
  { href: "/future/", name: "Future", glyph: "future" },
  { href: "/briefing/", name: "Briefing", glyph: "briefing" },
  { href: "/reports/", name: "Reports", glyph: "reports" },
  { href: "/engine/", name: "Engine", glyph: "engine" },
];

const slash = (path: string) => (path.endsWith("/") ? path : `${path}/`);

/** The address bar always describes the view, so a link to it can be shared. */
function useFiltersInUrl() {
  const pathname = usePathname();
  useEffect(() => {
    const restore = () => useApp.getState().setFilters(readFilters(window.location.search));
    restore();
    window.addEventListener("popstate", restore);
    const unsubscribe = useApp.subscribe((now, before) => { if (now.filters !== before.filters) writeUrl(); });
    return () => {
      window.removeEventListener("popstate", restore);
      unsubscribe();
    };
  }, []);
  useEffect(writeUrl, [pathname]);
}

function writeUrl() {
  const url = window.location.pathname + queryString(useApp.getState().filters);
  if (url !== window.location.pathname + window.location.search) window.history.replaceState(window.history.state, "", url);
}

function webglAvailable(): boolean {
  try {
    return Boolean(document.createElement("canvas").getContext("webgl2"));
  } catch {
    return false;
  }
}

function Frame({ children }: { children: ReactNode }) {
  const pathname = slash(usePathname());
  const sound = useApp((s) => s.sound);
  const toggleSound = useApp((s) => s.toggleSound);
  const sceneFailed = useApp((s) => s.sceneFailed);
  const failScene = useApp((s) => s.failScene);
  const setPaletteOpen = useApp((s) => s.setPaletteOpen);
  useFiltersInUrl();

  useEffect(() => { if (!webglAvailable()) failScene(); }, [failScene]);
  useEffect(() => { setAmbient(sound); }, [sound]);
  useEffect(() => {
    play("travel");
    document.querySelector(".dock [aria-current]")?.scrollIntoView({ block: "nearest", inline: "center" });
  }, [pathname]);
  useEffect(() => {
    const open = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setPaletteOpen(true);
      }
    };
    window.addEventListener("keydown", open);
    return () => window.removeEventListener("keydown", open);
  }, [setPaletteOpen]);

  return (
    <div className={sceneFailed ? "app flat" : "app"}>
      <a className="skip" href="#content">Skip to content</a>
      {!sceneFailed && <Scene />}
      <header className="top">
        <Link href="/" className="brand" aria-label="Analytica home">Analytica</Link>
        <Lens />
        <div className="tools">
          <button type="button" className="tool" onClick={() => setPaletteOpen(true)}>
            <Glyph name="search" /> <span>Search</span> <kbd>Ctrl K</kbd>
          </button>
          <button type="button" className="tool icon" aria-pressed={sound} aria-label={sound ? "Turn sound off" : "Turn sound on"} onClick={toggleSound}>
            <Glyph name={sound ? "sound" : "mute"} />
          </button>
        </div>
      </header>
      {DEMO && <p className="notice" role="note">Demo with saved data<span>. One filter at a time, and long reports show their first 100 rows.</span></p>}
      <main id="content">{children}</main>
      <nav className="dock" aria-label="Worlds">
        {WORLDS.map((world) => (
          <Link
            key={world.href} href={world.href} aria-current={pathname === world.href ? "page" : undefined}
            onPointerEnter={() => play("tick")}
          >
            <Glyph name={world.glyph} />
            <span>{world.name}</span>
          </Link>
        ))}
      </nav>
      <Palette />
    </div>
  );
}

export function Shell({ children }: { children: ReactNode }) {
  const [client] = useState(() => new QueryClient({
    defaultOptions: {
      queries: {
        staleTime: 5 * 60_000,
        refetchOnWindowFocus: false,
        // Retry outages, not answers such as "not found".
        retry: (count, error) => count < 2 && (!(error instanceof ApiError) || error.status === 0 || error.status >= 500),
      },
    },
  }));
  return <QueryClientProvider client={client}><Frame>{children}</Frame></QueryClientProvider>;
}
