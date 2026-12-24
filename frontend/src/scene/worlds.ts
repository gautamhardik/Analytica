/**
 * World geometry: pure functions from API data to a target for every point of light.
 *
 * All worlds use the same number of points, so any world can morph into any other. Nothing here
 * is decorative: how many points a shape gets, and where they sit, always encodes a value.
 */
import type { Drift, Executive, Forecast, Geography, Insights, Products, Sales, Segmentation } from "@/lib/api";
import type { Filters } from "@/lib/api";
import { day, month, moneyShort, percent, title } from "@/lib/format";

export const POINTS = 24_000;

export type Vec3 = [number, number, number];

export interface Anchor {
  id: string;
  label: string;
  value?: string;
  position: Vec3;
  group: number;
  filter?: Filters;
}

export interface Layout {
  key: string;
  positions: Float32Array;
  colors: Float32Array;
  sizes: Float32Array;
  groups: Float32Array;
  /** Most important first: when labels collide, later ones are hidden. */
  anchors: Anchor[];
  camera: { position: Vec3; target: Vec3 };
  /** Radians per second of slow rotation. */
  spin: number;
  /** Inner points orbit faster than outer ones. */
  swirl: number;
}

export interface BrazilMap {
  states: string[];
  /** Flat [longitude x100, latitude x100, state index, orders] per zip code. */
  points: number[];
}

/** Checked for colour-blind separation on the app background (see DOCS/PROJECT_CHRONICLE.md). */
export const PERSONA_COLORS = ["#d94a30", "#c4950c", "#0b9384", "#6f7af5"];
export const COLORS = { papaya: "#f0643c", gold: "#f2b632", lagoon: "#1fb5a2", sky: "#8390ff", dust: "#33443f", light: "#f3ede2" };

type RGB = [number, number, number];

export function rgb(hex: string): RGB {
  const n = parseInt(hex.slice(1), 16);
  return [((n >> 16) & 255) / 255, ((n >> 8) & 255) / 255, (n & 255) / 255];
}

const mix = (a: RGB, b: RGB, t: number): RGB => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t];

/** Time runs from cool to warm. */
function timeRamp(t: number): RGB {
  const stops = [COLORS.sky, COLORS.lagoon, COLORS.gold, COLORS.papaya].map(rgb);
  const x = Math.min(Math.max(t, 0), 1) * (stops.length - 1);
  const i = Math.min(Math.floor(x), stops.length - 2);
  return mix(stops[i], stops[i + 1], x - i);
}

/** Magnitude in one hue, from dim to bright. */
const ramp = (low: string, high: string) => (t: number): RGB => mix(rgb(low), rgb(high), Math.min(Math.max(t, 0), 1));
export const REVENUE_RAMP = ["#6b4313", "#ffc845"] as const;
export const PRICE_RAMP = ["#5a1f14", "#ff8f63"] as const;
const heatRamp = ramp(...REVENUE_RAMP);
const priceRamp = ramp(...PRICE_RAMP);

/** Small seeded generator, so a world looks the same on every visit. */
export function seeded(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** Split ``total`` points in proportion to the weights; the parts always add up to ``total``. */
export function allocate(total: number, weights: number[]): number[] {
  const sum = weights.reduce((a, b) => a + b, 0);
  if (sum <= 0) return weights.map((_, i) => (i === 0 ? total : 0));
  const exact = weights.map((w) => (w / sum) * total);
  const counts = exact.map(Math.floor);
  let left = total - counts.reduce((a, b) => a + b, 0);
  const order = exact.map((e, i) => [e - counts[i], i] as const).sort((a, b) => b[0] - a[0]);
  for (const [, i] of order) {
    if (left-- <= 0) break;
    counts[i] += 1;
  }
  return counts;
}

class Builder {
  readonly positions = new Float32Array(POINTS * 3);
  readonly colors = new Float32Array(POINTS * 3);
  readonly sizes = new Float32Array(POINTS);
  readonly groups = new Float32Array(POINTS).fill(-1);
  private count = 0;

  constructor(readonly random: () => number) {}

  get remaining() {
    return POINTS - this.count;
  }

  add(x: number, y: number, z: number, color: RGB, size: number, group: number) {
    if (this.count >= POINTS) return;
    const i = this.count++;
    this.positions.set([x, y, z], i * 3);
    this.colors.set(color, i * 3);
    this.sizes[i] = size;
    this.groups[i] = group;
  }

  /** Unused points become faint dust far out, so every world has the same number. */
  finish(key: string, rest: Pick<Layout, "anchors" | "camera"> & { spin?: number; swirl?: number }): Layout {
    while (this.remaining > 0) {
      const [x, y, z] = this.direction();
      const r = 16 + this.random() * 22;
      this.add(x * r, y * r * 0.6, z * r, rgb(COLORS.dust), 0.5, -1);
    }
    const { positions, colors, sizes, groups } = this;
    return { key, positions, colors, sizes, groups, spin: 0, swirl: 0, ...rest };
  }

  direction(): Vec3 {
    const u = this.random() * 2 - 1;
    const a = this.random() * Math.PI * 2;
    const r = Math.sqrt(1 - u * u);
    return [r * Math.cos(a), u, r * Math.sin(a)];
  }
}

const max = (values: number[]) => values.reduce((a, b) => Math.max(a, b), 0) || 1;

/** Shells of light, one per month from the inside out; points per shell follow the orders. */
export function core(data: Executive): Layout {
  const b = new Builder(seeded(1));
  const months = data.monthly_trend;
  const counts = allocate(POINTS, months.map((m) => m.total_orders));
  months.forEach((_, i) => {
    const t = months.length > 1 ? i / (months.length - 1) : 1;
    for (let n = 0; n < counts[i]; n++) {
      const [x, y, z] = b.direction();
      const r = 0.7 + t * 3.7 + (b.random() - 0.5) * 0.22;
      b.add(x * r, y * r, z * r, timeRamp(t), 0.8 + b.random() * 0.5, i);
    }
  });
  return b.finish("core", { anchors: [], camera: { position: [0, 1.4, 12.5], target: [0, 0, 0] }, spin: 0.03, swirl: 0.5 });
}

/** One column per month on an arc; height and point count follow revenue. */
export function time(data: Sales): Layout {
  const b = new Builder(seeded(2));
  const months = data.monthly_trend;
  const top = max(months.map((m) => m.total_revenue));
  const counts = allocate(POINTS - 1500, months.map((m) => m.total_revenue));
  const anchors: Anchor[] = [];
  months.forEach((m, i) => {
    const t = months.length > 1 ? i / (months.length - 1) : 0.5;
    const angle = (t - 0.5) * 2.1;
    const cx = Math.sin(angle) * 11;
    const cz = 7 - Math.cos(angle) * 11;
    const height = (m.total_revenue / top) * 6;
    const color = m.complete ? timeRamp(t) : rgb("#5d6b66");
    for (let n = 0; n < counts[i]; n++) {
      const a = b.random() * Math.PI * 2;
      const r = Math.sqrt(b.random()) * 0.34;
      b.add(cx + Math.cos(a) * r, b.random() * height, cz + Math.sin(a) * r, color, 0.75 + b.random() * 0.5, i);
    }
    if (m.total_revenue > 0) {
      anchors.push({
        id: m.order_month, label: month(m.order_month), value: moneyShort(m.total_revenue),
        position: [cx, height + 0.35, cz], group: i, filter: { month: m.order_month },
      });
    }
  });
  anchors.sort((x, y) => y.position[1] - x.position[1]);
  return b.finish("time", { anchors, camera: { position: [0, 5.6, 20.5], target: [0, 1, 0] } });
}

const MAP_SCALE = 0.33;
const mapX = (longitude: number) => (longitude + 53.5) * MAP_SCALE;
const mapZ = (latitude: number) => -(latitude + 14.5) * MAP_SCALE;

/** Every zip code of the dataset at its real coordinates; the ground rises with state revenue. */
export function map(brazil: BrazilMap, data: Geography, names: Map<string, string>): Layout {
  const b = new Builder(seeded(3));
  const revenue = new Map(data.states.map((s) => [s.state_code, s.total_revenue]));
  const top = max([...revenue.values()]);
  const heights = brazil.states.map((code) => 2.3 * Math.sqrt((revenue.get(code) ?? 0) / top));
  const centers = brazil.states.map(() => ({ x: 0, z: 0, weight: 0 }));
  const zips = brazil.points.length / 4;
  const p = brazil.points;
  for (let i = 0; i < zips; i++) {
    const state = p[i * 4 + 2];
    const x = mapX(p[i * 4] / 100);
    const z = mapZ(p[i * 4 + 1] / 100);
    const orders = p[i * 4 + 3];
    const share = (revenue.get(brazil.states[state]) ?? 0) / top;
    b.add(x, heights[state] + (b.random() - 0.5) * 0.08, z, heatRamp(0.2 + 0.8 * Math.sqrt(share)),
      // Crowded states get smaller points, or their glow would hide their shape.
      (0.75 + Math.min(Math.sqrt(orders), 6) * 0.12) * (share > 0.2 ? 0.72 : 1.25), state);
    const weight = orders + 0.1;
    centers[state].x += x * weight;
    centers[state].z += z * weight;
    centers[state].weight += weight;
  }
  // The remaining points hang below the surface, so height is readable from the side.
  while (b.remaining > 0) {
    const i = Math.floor(b.random() * zips);
    const state = p[i * 4 + 2];
    b.add(mapX(p[i * 4] / 100), b.random() * heights[state], mapZ(p[i * 4 + 1] / 100), heatRamp(0), 0.42, state);
  }
  const anchors = data.states.flatMap((s): Anchor[] => {
    const group = brazil.states.indexOf(s.state_code);
    if (group < 0) return [];
    const c = centers[group];
    return [{
      id: s.state_code, label: names.get(s.state_code) ?? s.state_code, value: moneyShort(s.total_revenue),
      position: [c.x / c.weight, heights[group] + 0.45, c.z / c.weight], group, filter: { state: s.state_code },
    }];
  });
  return b.finish("map", { anchors, camera: { position: [0.4, 15.5, 7.6], target: [0.4, 0, 0.5] } });
}

/** A planet per category: volume and point count follow revenue, colour follows average price. */
export function products(data: Products): Layout {
  const b = new Builder(seeded(4));
  const top = max(data.categories.map((c) => c.total_revenue));
  const prices = data.categories.map((c) => Math.log(Math.max(c.average_item_price, 1)));
  const low = Math.min(...prices);
  const span = max(prices) - low || 1;
  const counts = allocate(POINTS - 1000, data.categories.map((c) => c.total_revenue));
  const anchors: Anchor[] = [];
  data.categories.forEach((c, i) => {
    const radius = 1.25 * Math.cbrt(c.total_revenue / top);
    const angle = i * 2.399963;
    const distance = i === 0 ? 0 : 1.1 + 1.62 * Math.sqrt(i);
    const center: Vec3 = [Math.cos(angle) * distance, Math.sin(i * 1.7) * 0.9, Math.sin(angle) * distance];
    const color = priceRamp((prices[i] - low) / span);
    for (let n = 0; n < counts[i]; n++) {
      const [x, y, z] = b.direction();
      // Most points form the surface, the rest a thin atmosphere, so a planet reads as a ball.
      const r = radius * (b.random() < 0.8 ? 0.9 + 0.1 * b.random() : 1 + 0.35 * b.random());
      b.add(center[0] + x * r, center[1] + y * r, center[2] + z * r, color, 0.8 + b.random() * 0.5, i);
    }
    anchors.push({
      id: c.product_category, label: title(c.product_category), value: moneyShort(c.total_revenue),
      position: [center[0], center[1] + radius + 0.25, center[2]], group: i, filter: { category: c.product_category },
    });
  });
  return b.finish("products", { anchors: anchors.slice(0, 18), camera: { position: [0, 13, 17], target: [0, -0.6, 1.2] }, spin: 0.02 });
}

/** Sampled customers at their PCA coordinates, coloured by persona; confident members are brighter. */
export function people(data: Segmentation): Layout {
  const b = new Builder(seeded(5));
  const colors = PERSONA_COLORS.map(rgb);
  const copies = Math.max(Math.floor((POINTS - 1000) / data.projection.length), 1);
  // Centre the cloud and size it so 95% of the customers fit the view.
  const size = data.projection.length || 1;
  const mean = data.projection.reduce((m, p) => [m[0] + p.pc1 / size, m[1] + p.pc2 / size, m[2] + p.pc3 / size], [0, 0, 0]);
  const radii = data.projection.map((p) => Math.hypot(p.pc1 - mean[0], p.pc2 - mean[1], p.pc3 - mean[2])).sort((a, c) => a - c);
  const scale = 4.6 / (radii[Math.floor(size * 0.95)] || 1);
  const sums = data.personas.map(() => ({ x: 0, y: 0, z: 0, n: 0 }));
  const index = new Map(data.personas.map((p, i) => [p.cluster_id, i]));
  // Small groups get larger points, or 2% of the customers would be invisible.
  const emphasis = data.personas.map((p) => 1 + 0.9 * Math.exp(-p.customer_share_pct / 5));
  for (const point of data.projection) {
    const group = index.get(point.cluster_id) ?? 0;
    const [x, y, z] = [(point.pc1 - mean[0]) * scale, (point.pc2 - mean[1]) * scale, (point.pc3 - mean[2]) * scale];
    for (let n = 0; n < copies; n++) {
      const [dx, dy, dz] = b.direction();
      const spread = n === 0 ? 0 : 0.16 * b.random();
      b.add(x + dx * spread, y + dy * spread, z + dz * spread, colors[group % colors.length],
        (n === 0 ? 1.6 : 0.6) * (0.6 + 0.6 * point.confidence) * emphasis[group], group);
    }
    const sum = sums[group];
    sum.x += x; sum.y += y; sum.z += z; sum.n += 1;
  }
  const anchors = data.personas.map((p, i): Anchor => ({
    id: String(p.cluster_id), label: p.persona, value: `${percent(p.customer_share_pct)} of customers`,
    position: [sums[i].x / (sums[i].n || 1), sums[i].y / (sums[i].n || 1) + 1.2, sums[i].z / (sums[i].n || 1)], group: i,
  }));
  return b.finish("people", { anchors, camera: { position: [0, 2.6, 14], target: [0, 0, 0] }, spin: 0.07 });
}

export const FUTURE = { actual: 0, predicted: 1, band: 2 };

/** Past days as solid light, the forecast as a line inside the band that held 86% of tested days. */
export function future(data: Forecast): Layout {
  const b = new Builder(seeded(6));
  const past = data.daily_test;
  const ahead = data.daily_forecast;
  const days = past.length + ahead.length;
  const top = max([...past.map((d) => d.actual), ...ahead.map((d) => d.upper)]);
  const x = (i: number) => -8 + (16 * i) / Math.max(days - 1, 1);
  const y = (value: number) => (value / top) * 6;
  const counts = allocate(POINTS * 0.55, past.map((d) => d.actual));
  past.forEach((d, i) => {
    for (let n = 0; n < counts[i]; n++) {
      b.add(x(i) + (b.random() - 0.5) * 0.09, Math.sqrt(b.random()) * y(d.actual), (b.random() - 0.5) * 1.1,
        rgb(COLORS.lagoon), 0.7 + b.random() * 0.4, FUTURE.actual);
    }
    const next = past[i + 1];
    for (let n = 0; next && n < 26; n++) {
      const t = n / 26;
      b.add(x(i + t), y(d.predicted + (next.predicted - d.predicted) * t), 0.75, rgb(COLORS.light), 0.75, FUTURE.predicted);
    }
  });
  const spray = Math.floor((POINTS * 0.26) / Math.max(ahead.length, 1));
  ahead.forEach((d, j) => {
    const i = past.length + j;
    const next = ahead[j + 1];
    for (let n = 0; next && n < 60; n++) {
      const t = n / 60;
      b.add(x(i + t), y(d.forecast + (next.forecast - d.forecast) * t), 0.75, rgb(COLORS.papaya), 1, FUTURE.predicted);
    }
    for (let n = 0; n < spray; n++) {
      b.add(x(i) + (b.random() - 0.5) * 0.16, y(d.lower + b.random() * (d.upper - d.lower)), (b.random() - 0.5) * 1.1,
        rgb("#a8472d"), 0.6, FUTURE.band);
    }
  });
  const last = data.monthly.at(-1);
  const anchors: Anchor[] = [];
  if (past.length) {
    anchors.push({ id: "cutoff", label: "Data ends", value: day(data.metadata.data_cutoff), position: [x(past.length - 1), y(top) + 0.3, 0], group: FUTURE.actual });
    anchors.push({ id: "test", label: "Backtest", value: `${past.length} days, predicted blind`, position: [x(past.length * 0.4), y(top) * 0.92, 0], group: FUTURE.predicted });
  }
  if (last && ahead.length) {
    anchors.push({ id: "forecast", label: `${month(last.month)} forecast`, value: moneyShort(last.forecast_revenue), position: [x(past.length + ahead.length * 0.65), y(top) * 0.98, 0], group: FUTURE.band });
  }
  return b.finish("future", { anchors, camera: { position: [-2.4, 4.6, 14], target: [0, 1.7, 0] } });
}

export const SEVERITY_COLORS: Record<string, string> = { positive: "#3fbf7f", neutral: "#b9c4bf", warning: "#f2b632", critical: "#f0643c" };

/** One star per insight, coloured by severity. */
export function constellation(data: Insights): Layout {
  const b = new Builder(seeded(7));
  const stars = data.insights;
  const each = Math.floor((POINTS * 0.8) / Math.max(stars.length, 1));
  const anchors: Anchor[] = [];
  stars.forEach((star, i) => {
    const t = (i + 0.5) / stars.length;
    const angle = i * 2.399963;
    const center: Vec3 = [Math.cos(angle) * (2.4 + 5.6 * t), (0.5 - t) * 6, Math.sin(angle) * (1.8 + 3 * t)];
    const color = rgb(SEVERITY_COLORS[star.severity] ?? COLORS.light);
    for (let n = 0; n < each; n++) {
      const [x, y, z] = b.direction();
      const r = 0.85 * Math.pow(b.random(), 2.2);
      b.add(center[0] + x * r, center[1] + y * r, center[2] + z * r, color, 0.8 + b.random() * 0.5, i);
    }
    anchors.push({ id: String(i), label: String(i + 1), position: [center[0], center[1] + 1, center[2]], group: i });
  });
  return b.finish("constellation", { anchors, camera: { position: [0, 1.2, 14], target: [0, 0, 0] }, spin: 0.03 });
}

/** A quiet wall of rows behind the tables. */
export function vault(): Layout {
  const b = new Builder(seeded(8));
  const columns = 200;
  for (let i = 0; i < POINTS; i++) {
    const c = i % columns;
    const r = Math.floor(i / columns);
    b.add((c - columns / 2) * 0.14, (r - 60) * 0.14, -5 + Math.sin(c * 0.09) * 1.1 + Math.cos(r * 0.12) * 0.7, rgb("#2c5f57"), 0.55, -1);
  }
  return b.finish("vault", { anchors: [], camera: { position: [0, 0.5, 11], target: [0, 0, -3] } });
}

/** A ring with one arc per checked feature; an arc lifts as its feature drifts from training. */
export function engine(drift: Drift | undefined): Layout {
  const b = new Builder(seeded(9));
  const features = drift?.top_features ?? [];
  const arcs = Math.max(features.length, 1);
  const anchors: Anchor[] = [];
  const total = POINTS - 2000;
  for (let i = 0; i < total; i++) {
    const t = i / total;
    const arc = Math.min(Math.floor(t * arcs), arcs - 1);
    const lift = Math.min(Math.abs(features[arc]?.z_score ?? 0), 4) * 0.55;
    const within = t * arcs - arc;
    const rise = lift * Math.sin(Math.PI * within);
    const a = t * Math.PI * 2;
    const [x, y, z] = b.direction();
    const tube = 0.42 * Math.sqrt(b.random());
    b.add(Math.cos(a) * 4.6 + x * tube, rise + y * tube, Math.sin(a) * 4.6 + z * tube, timeRamp(0.35 + lift / 3), 0.75, arc);
  }
  features.forEach((f, i) => {
    const a = ((i + 0.5) / arcs) * Math.PI * 2;
    anchors.push({
      id: f.feature, label: title(f.feature), value: `${f.z_score > 0 ? "+" : ""}${f.z_score.toFixed(2)} σ`,
      position: [Math.cos(a) * 4.6, Math.min(Math.abs(f.z_score), 4) * 0.55 + 0.8, Math.sin(a) * 4.6], group: i,
    });
  });
  return b.finish("engine", { anchors, camera: { position: [0, 5.5, 12], target: [0, 0.3, 0] }, spin: 0.08 });
}
