import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import type { Executive, Forecast, Geography, Insights, Products, Sales, Segmentation, Drift } from "@/lib/api";
import { selectedGroup } from "./point-cloud";
import { allocate, constellation, core, engine, future, map, people, POINTS, products, time, vault, type BrazilMap, type Layout } from "./worlds";

const demo = JSON.parse(readFileSync("public/demo/all.json", "utf8"));
const brazil: BrazilMap = JSON.parse(readFileSync("public/data/brazil.json", "utf8"));
const names = new Map([["SP", "São Paulo"]]);

const worlds: Record<string, () => Layout> = {
  core: () => core(demo.executive as Executive),
  time: () => time(demo.sales as Sales),
  map: () => map(brazil, demo.geography as Geography, names),
  products: () => products(demo.products as Products),
  people: () => people(demo.segmentation as Segmentation),
  future: () => future(demo.forecasting as Forecast),
  constellation: () => constellation(demo.insights as Insights),
  vault: () => vault(),
  engine: () => engine(demo["forecasting/drift"] as Drift),
};

describe("every world", () => {
  it.each(Object.entries(worlds))("%s gives all points a finite place, colour and size", (_, build) => {
    const w = build();
    expect(w.positions).toHaveLength(POINTS * 3);
    expect(w.positions.every(Number.isFinite)).toBe(true);
    expect(w.colors.every((c) => c >= 0 && c <= 1)).toBe(true);
    expect(w.sizes.every((s) => s > 0)).toBe(true);
    expect(w.anchors.every((a) => a.position.every(Number.isFinite))).toBe(true);
  });

  it("looks the same on every visit", () => {
    expect(worlds.map().positions).toEqual(worlds.map().positions);
  });
});

describe("empty data", () => {
  it("still draws something for a filter without sales", () => {
    const months = (demo.sales as Sales).monthly_trend.map((m) => ({ ...m, total_revenue: 0, total_orders: 0 }));
    expect(core({ ...demo.executive, monthly_trend: months }).positions.every(Number.isFinite)).toBe(true);
    expect(time({ ...demo.sales, monthly_trend: months }).anchors).toHaveLength(0);
    expect(products({ ...demo.products, categories: [] }).positions.every(Number.isFinite)).toBe(true);
    expect(map(brazil, { ...demo.geography, states: [] }, names).positions.every(Number.isFinite)).toBe(true);
    expect(constellation({ ...demo.insights, insights: [] }).positions.every(Number.isFinite)).toBe(true);
    expect(engine(undefined).anchors).toHaveLength(0);
  });
});

describe("shapes encode the data", () => {
  it("splits points in proportion and never loses one", () => {
    expect(allocate(10, [1, 1, 1])).toEqual([4, 3, 3]);
    expect(allocate(100, [3, 1])).toEqual([75, 25]);
    expect(allocate(7, [0, 0])).toEqual([7, 0]);
  });

  it("makes a month's column as high as its revenue", () => {
    const sales = demo.sales as Sales;
    const { anchors } = time(sales);
    const height = (m: string) => anchors.find((a) => a.id === m)!.position[1] - 0.35;
    const revenue = (m: string) => sales.monthly_trend.find((x) => x.order_month === m)!.total_revenue;
    expect(height("2017-05") / height("2017-11")).toBeCloseTo(revenue("2017-05") / revenue("2017-11"), 5);
  });

  it("puts São Paulo south-east of Amazonas and higher", () => {
    const { anchors } = worlds.map();
    const at = (id: string) => anchors.find((a) => a.id === id)!.position;
    expect(at("SP")[0]).toBeGreaterThan(at("AM")[0]);
    expect(at("SP")[2]).toBeGreaterThan(at("AM")[2]);
    expect(at("SP")[1]).toBeGreaterThan(at("AM")[1]);
  });

  it("lights the place that is picked as a filter", () => {
    const layout = worlds.map();
    expect(selectedGroup(layout, { state: "SP" })).toBe(brazil.states.indexOf("SP"));
    expect(selectedGroup(layout, { month: "2017-11" })).toBeNull();
    expect(selectedGroup(null, { state: "SP" })).toBeNull();
  });
});
