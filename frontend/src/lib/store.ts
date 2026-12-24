import { create } from "zustand";
import type { Layout } from "@/scene/worlds";
import { DEMO, FILTER_KEYS, type FilterKey, type Filters } from "./api";

interface AppState {
  filters: Filters;
  /** Selecting the active value again clears it. */
  toggleFilter: (key: FilterKey, value: string) => void;
  setFilters: (filters: Filters) => void;
  clearFilters: () => void;

  layout: Layout | null;
  setLayout: (layout: Layout) => void;
  /** Group of points to light up (hovered list row or label); null shows everything. */
  focus: number | null;
  setFocus: (focus: number | null) => void;

  /** The reading panel is showing, so the scene centres itself in the space that is left. */
  panel: boolean;
  setPanel: (panel: boolean) => void;
  sceneFailed: boolean;
  failScene: () => void;
  sound: boolean;
  toggleSound: () => void;
  paletteOpen: boolean;
  setPaletteOpen: (open: boolean) => void;
}

/** The demo snapshot holds one filter at a time, so a new one replaces the last. */
export function nextFilters(current: Filters, key: FilterKey, value: string, single = DEMO): Filters {
  const rest = Object.fromEntries(Object.entries(current).filter(([k]) => k !== key)) as Filters;
  if (current[key] === value) return rest;
  return single ? { [key]: value } : { ...rest, [key]: value };
}

export function readFilters(query: string): Filters {
  const params = new URLSearchParams(query);
  const filters: Filters = {};
  for (const key of FILTER_KEYS) {
    const value = params.get(key);
    if (value) {
      filters[key] = value;
      if (DEMO) break;
    }
  }
  return filters;
}

export const useApp = create<AppState>()((set) => ({
  filters: {},
  toggleFilter: (key, value) => set((s) => ({ filters: nextFilters(s.filters, key, value) })),
  setFilters: (filters) => set({ filters }),
  clearFilters: () => set({ filters: {} }),
  layout: null,
  setLayout: (layout) => set({ layout, focus: null }),
  focus: null,
  setFocus: (focus) => set({ focus }),
  panel: false,
  setPanel: (panel) => set({ panel }),
  sceneFailed: false,
  failScene: () => set({ sceneFailed: true }),
  sound: false,
  toggleSound: () => set((s) => ({ sound: !s.sound })),
  paletteOpen: false,
  setPaletteOpen: (paletteOpen) => set({ paletteOpen }),
}));
