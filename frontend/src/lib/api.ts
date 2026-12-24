/**
 * API client. Response types are generated from the backend contract (npm run types).
 *
 * A failed request is an error and is shown as one. Snapshot data is used only when the app was
 * built with NEXT_PUBLIC_DEMO_MODE=true, and the UI then says so on every screen.
 */
import type { components } from "./schema";

type Schemas = components["schemas"];
export type Executive = Schemas["ExecutiveResponse"];
export type Sales = Schemas["SalesResponse"];
export type Customers = Schemas["CustomersResponse"];
export type CustomerProfile = Schemas["CustomerProfile"];
export type Reconciliation = Schemas["ReconciliationResponse"];
export type Products = Schemas["ProductsResponse"];
export type Geography = Schemas["GeographyResponse"];
export type Insights = Schemas["InsightsResponse"];
export type Segmentation = Schemas["SegmentationResponse"];
export type Forecast = Schemas["ForecastResponse"];
export type Drift = Schemas["DriftReport"];
export type Briefing = Schemas["ExecutiveReport"];
export type FilterOptions = Schemas["FilterOptions"];
export type Reports = Schemas["ReportsListResponse"];
export type ReportPage = Schemas["ReportPage"];
export type ReportColumn = Schemas["ReportColumn"];
export type Health = Schemas["Health"];
export type KPI = Schemas["KPICard"];
export type Insight = Schemas["Insight"];
export type MonthlyPoint = Schemas["MonthlyPoint"];

export const DEMO = process.env.NEXT_PUBLIC_DEMO_MODE === "true";
export const API_BASE = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api/v1").replace(/\/$/, "");
const TIMEOUT_MS = 20_000;

export const FILTER_KEYS = ["month", "state", "category", "segment", "seller"] as const;
export type FilterKey = (typeof FILTER_KEYS)[number];
export type Filters = Partial<Record<FilterKey, string>>;

export class ApiError extends Error {
  constructor(message: string, readonly status: number) {
    super(message);
    this.name = "ApiError";
  }
}

export function queryString(filters: Filters): string {
  const params = new URLSearchParams();
  for (const key of FILTER_KEYS) if (filters[key]) params.set(key, filters[key]);
  const text = params.toString();
  return text ? `?${text}` : "";
}

async function fromApi<T>(path: string, signal?: AbortSignal): Promise<T> {
  const timeout = AbortSignal.timeout(TIMEOUT_MS);
  let response: Response;
  try {
    response = await fetch(`${API_BASE}/${path}`, { signal: signal ? AbortSignal.any([signal, timeout]) : timeout });
  } catch (error) {
    if (signal?.aborted) throw error;
    throw new ApiError(timeout.aborted ? "The API took too long to answer." : "The API cannot be reached.", 0);
  }
  const body = await response.json().catch(() => null);
  if (path === "health" && body?.status) return body as T; // 503 still carries the details
  if (!response.ok || !body?.success) {
    throw new ApiError(body?.message ?? `The API answered with status ${response.status}.`, response.status);
  }
  return body.data as T;
}

type Snapshot = Record<string, unknown>;
const snapshots = new Map<string, Promise<Snapshot>>();

export function snapshotName(filters: Filters): string {
  const active = FILTER_KEYS.find((key) => filters[key]);
  return active ? `${active}-${filters[active]}`.toLowerCase().replace(/[^a-z0-9_-]/g, "") : "all";
}

function loadSnapshot(name: string): Promise<Snapshot> {
  let snapshot = snapshots.get(name);
  if (!snapshot) {
    snapshot = fetch(`/demo/${name}.json`).then((response) => {
      if (!response.ok) throw new ApiError("The demo snapshot has no data for this filter.", 404);
      return response.json() as Promise<Snapshot>;
    });
    snapshot.catch(() => snapshots.delete(name));
    snapshots.set(name, snapshot);
  }
  return snapshot;
}

async function fromSnapshot<T>(path: string, filters: Filters): Promise<T> {
  const data = (await loadSnapshot(snapshotName(filters)))[path];
  if (data === undefined) throw new ApiError("This is not part of the demo snapshot.", 404);
  return data as T;
}

export function get<T>(path: string, filters: Filters = {}, signal?: AbortSignal): Promise<T> {
  return DEMO ? fromSnapshot<T>(path, filters) : fromApi<T>(path + queryString(filters), signal);
}

export async function getReportPage(id: string, page: number, pageSize: number, signal?: AbortSignal): Promise<ReportPage> {
  if (!DEMO) return fromApi<ReportPage>(`reports/${id}/data?page=${page}&page_size=${pageSize}`, signal);
  const all = await fromSnapshot<ReportPage>(`reports/${id}/data`, {});
  const total = all.rows.length;
  return {
    columns: all.columns,
    rows: all.rows.slice((page - 1) * pageSize, page * pageSize),
    pagination: { page, page_size: pageSize, total_items: total, total_pages: Math.ceil(total / pageSize) },
  };
}

export const exportUrl = (id: string) => `${API_BASE}/reports/${id}/export`;

export async function search(q: string, options: FilterOptions): Promise<Schemas["SearchResult"][]> {
  if (!DEMO) return (await fromApi<Schemas["SearchResponse"]>(`search?q=${encodeURIComponent(q)}`)).results;
  const needle = q.toLowerCase();
  const match = (kind: "state" | "category", items: FilterOptions["states"]) =>
    items
      .filter((o) => o.label.toLowerCase().includes(needle) || o.value.toLowerCase().includes(needle))
      .map((o) => ({ kind, value: o.value, label: o.label }));
  const months = options.months
    .filter((m) => m.month.includes(needle))
    .map((m) => ({ kind: "month" as const, value: m.month, label: m.month }));
  return [...months, ...match("state", options.states), ...match("category", options.categories)].slice(0, 12);
}
