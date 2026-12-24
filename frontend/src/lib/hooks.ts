"use client";

import { useQuery, type UseQueryResult } from "@tanstack/react-query";
import { useEffect, useSyncExternalStore } from "react";
import type { Layout } from "@/scene/worlds";
import { get, type Filters } from "./api";
import { useApp } from "./store";

const REDUCED = "(prefers-reduced-motion: reduce)";

export function useReducedMotion(): boolean {
  return useSyncExternalStore(
    (notify) => {
      const query = window.matchMedia(REDUCED);
      query.addEventListener("change", notify);
      return () => query.removeEventListener("change", notify);
    },
    () => window.matchMedia(REDUCED).matches,
    () => false,
  );
}

/** API data for the current filters. Keeps the previous data on screen while new data loads. */
export function useFiltered<T>(path: string): UseQueryResult<T> {
  const filters = useApp((s) => s.filters);
  return useQuery({
    queryKey: [path, filters],
    queryFn: ({ signal }) => get<T>(path, filters, signal),
    placeholderData: (previous) => previous,
  });
}

/** Data that does not depend on the filters. */
export function usePlatform<T>(path: string, filters: Filters = {}): UseQueryResult<T> {
  return useQuery({ queryKey: [path], queryFn: ({ signal }) => get<T>(path, filters, signal) });
}

/** Send the point cloud to a world. Pass a memoised layout. */
export function useWorld(layout: Layout | null) {
  const setLayout = useApp((s) => s.setLayout);
  useEffect(() => { if (layout) setLayout(layout); }, [layout, setLayout]);
}
