import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, get, queryString, snapshotName } from "./api";

const answer = (status: number, body: unknown) =>
  vi.stubGlobal("fetch", vi.fn(async () => new Response(typeof body === "string" ? body : JSON.stringify(body), { status })));

afterEach(() => vi.unstubAllGlobals());

describe("get", () => {
  it("returns the data inside the envelope", async () => {
    answer(200, { success: true, data: { value: 1 }, message: "OK" });
    await expect(get("executive", { state: "SP" })).resolves.toEqual({ value: 1 });
    expect(vi.mocked(fetch).mock.calls[0][0]).toMatch(/\/executive\?state=SP$/);
  });

  // Regression: failures used to be replaced by bundled sample data without telling anyone.
  it.each([
    [500, { success: false, data: null, message: "An internal server error occurred." }],
    [401, { success: false, data: null, message: "Invalid or missing authorization token" }],
    [503, { success: false, data: null, message: "The data warehouse is unavailable." }],
  ])("reports a %i answer as an error", async (status, body) => {
    answer(status, body);
    const error = await get("executive").catch((e) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ status, message: body.message });
  });

  it("reports a page that is not JSON, and a dead server", async () => {
    answer(502, "<html>Bad gateway</html>");
    await expect(get("executive")).rejects.toThrow("status 502");
    vi.stubGlobal("fetch", vi.fn(async () => { throw new TypeError("Failed to fetch"); }));
    await expect(get("executive")).rejects.toThrow("cannot be reached");
  });

  it("passes on the details of an unhealthy server", async () => {
    answer(503, { status: "unavailable", database: "unavailable" });
    await expect(get("health")).resolves.toMatchObject({ database: "unavailable" });
  });
});

describe("names", () => {
  it("builds queries in a stable order and skips empty filters", () => {
    expect(queryString({ segment: "vip", month: "2017-11" })).toBe("?month=2017-11&segment=vip");
    expect(queryString({})).toBe("");
  });
  it("finds the demo file for a filter", () => {
    expect(snapshotName({})).toBe("all");
    expect(snapshotName({ state: "SP" })).toBe("state-sp");
    expect(snapshotName({ category: "home_appliances_2" })).toBe("category-home_appliances_2");
  });
});
