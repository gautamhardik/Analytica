"use client";

import { useEffect, useRef, useState } from "react";
import type { FilterKey, FilterOptions } from "@/lib/api";
import { month, title } from "@/lib/format";
import { usePlatform } from "@/lib/hooks";
import { play } from "@/lib/sound";
import { useApp } from "@/lib/store";
import { Glyph } from "./glyph";

export function filterLabel(key: FilterKey, value: string, options?: FilterOptions): string {
  const named = (list?: FilterOptions["states"]) => list?.find((o) => o.value === value)?.label;
  switch (key) {
    case "month": return month(value);
    case "state": return named(options?.states) ?? value;
    case "category": return title(value);
    case "segment": return named(options?.segments) ?? title(value);
    case "seller": return `Seller ${named(options?.sellers) ?? value.slice(0, 8)}`;
  }
}

/** What the whole app is looking at, in words; opens the pickers. */
export function Lens() {
  const filters = useApp((s) => s.filters);
  const toggleFilter = useApp((s) => s.toggleFilter);
  const clearFilters = useApp((s) => s.clearFilters);
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const { data: options, error } = usePlatform<FilterOptions>("filters");
  const active = Object.entries(filters) as [FilterKey, string][];

  useEffect(() => {
    if (!open) return;
    const close = (event: Event) => {
      if (event instanceof KeyboardEvent ? event.key === "Escape" : !root.current?.contains(event.target as Node)) setOpen(false);
    };
    document.addEventListener("pointerdown", close);
    document.addEventListener("keydown", close);
    return () => {
      document.removeEventListener("pointerdown", close);
      document.removeEventListener("keydown", close);
    };
  }, [open]);

  const pick = (key: FilterKey, value: string) => { play("select"); toggleFilter(key, value); };
  const pickers: { key: FilterKey; name: string; items: { value: string; label: string }[] }[] = options ? [
    { key: "month", name: "Month", items: options.months.map((m) => ({ value: m.month, label: month(m.month) + (m.complete ? "" : " (partial)") })) },
    { key: "state", name: "State", items: options.states },
    { key: "category", name: "Category", items: options.categories },
    { key: "seller", name: "Seller (top 100)", items: options.sellers.map((s) => ({ value: s.value, label: `${s.label} ${s.hint ?? ""}` })) },
  ] : [];

  return (
    <div className="lens" ref={root}>
      <button type="button" className="lens-summary" aria-expanded={open} aria-controls="lens-panel" onClick={() => setOpen(!open)}>
        {active.length ? active.map(([key, value]) => filterLabel(key, value, options)).join(" · ") : <>Everything<span className="wide-only">, Sep 2016 to Sep 2018</span></>}
      </button>
      {active.length > 0 && (
        <button type="button" className="tool icon" aria-label="Clear all filters" onClick={clearFilters}><Glyph name="close" /></button>
      )}
      {open && (
        <div className="lens-panel" id="lens-panel">
          {error ? <p className="error">The filters could not be loaded. {error.message}</p> : null}
          {options && (
            <fieldset>
              <legend>Customers</legend>
              <div className="choices">
                {options.segments.map((s) => (
                  <button key={s.value} type="button" aria-pressed={filters.segment === s.value} title={s.hint ?? undefined} onClick={() => pick("segment", s.value)}>
                    {s.label}
                  </button>
                ))}
              </div>
            </fieldset>
          )}
          <div className="pickers">
            {pickers.map(({ key, name, items }) => (
              <label key={key}>
                {name}
                <select value={filters[key] ?? ""} onChange={(e) => pick(key, e.target.value || filters[key]!)}>
                  <option value="">All</option>
                  {items.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
                </select>
              </label>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
