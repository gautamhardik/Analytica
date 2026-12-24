import { describe, expect, it } from "vitest";
import { day, integer, money, moneyShort, month, percent, title } from "./format";
import { nextFilters, readFilters } from "./store";

describe("filters", () => {
  it("combines, replaces and clears", () => {
    expect(nextFilters({ state: "SP" }, "month", "2017-11", false)).toEqual({ state: "SP", month: "2017-11" });
    expect(nextFilters({ state: "SP" }, "state", "RJ", false)).toEqual({ state: "RJ" });
    expect(nextFilters({ state: "SP", month: "2017-11" }, "state", "SP", false)).toEqual({ month: "2017-11" });
  });
  it("keeps one at a time in the demo", () => {
    expect(nextFilters({ state: "SP" }, "month", "2017-11", true)).toEqual({ month: "2017-11" });
  });
  it("reads them from the address", () => {
    expect(readFilters("?state=SP&month=2017-11&x=1")).toEqual({ state: "SP", month: "2017-11" });
  });
});

it("formats numbers the way the API does", () => {
  expect(moneyShort(15_843_553.24)).toBe("R$ 15.84M");
  expect(moneyShort(43_210)).toBe("R$ 43.2K");
  expect(money(1234.5)).toBe("R$ 1,234.50");
  expect(integer(98666)).toBe("98,666");
  expect(percent(26.87)).toBe("26.9%");
  expect(month("2017-11")).toBe("Nov 2017");
  expect(day("2018-08-21")).toBe("21 Aug 2018");
  expect(title("health_beauty")).toBe("Health Beauty");
});
