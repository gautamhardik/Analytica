import type { UseQueryResult } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup } from "@testing-library/react";
import { useApp } from "@/lib/store";
import { Bars, Loaded } from "./kit";

afterEach(() => { cleanup(); useApp.setState({ filters: {} }); });

const query = <T,>(part: Partial<UseQueryResult<T>>) => ({ data: undefined, error: null, refetch: vi.fn(), ...part }) as unknown as UseQueryResult<T>;

describe("Loaded", () => {
  it("shows an error with a way to retry, even when old data exists", () => {
    const failed = query<string>({ error: new Error("The API cannot be reached."), data: "old" });
    render(<Loaded query={failed}>{(d) => <p>{d}</p>}</Loaded>);
    expect(screen.getByRole("alert")).toHaveTextContent("The API cannot be reached.");
    expect(screen.queryByText("old")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(failed.refetch).toHaveBeenCalled();
  });
  it("shows data when there is some", () => {
    render(<Loaded query={query({ data: "fresh" })}>{(d) => <p>{d}</p>}</Loaded>);
    expect(screen.getByText("fresh")).toBeInTheDocument();
  });
});

describe("Bars", () => {
  const items = Array.from({ length: 10 }, (_, i) => ({ id: `c${i}`, label: `Category ${i}`, value: 10 - i, text: String(10 - i) }));
  it("filters the app when a row is picked and shows which one is active", () => {
    render(<Bars items={items} filterKey="category" />);
    fireEvent.click(screen.getByRole("button", { name: /Category 2/ }));
    expect(useApp.getState().filters).toEqual({ category: "c2" });
    expect(screen.getByRole("button", { name: /Category 2/ })).toHaveAttribute("aria-pressed", "true");
  });
  it("starts short and expands", () => {
    render(<Bars items={items} />);
    expect(screen.getAllByRole("listitem")).toHaveLength(8);
    fireEvent.click(screen.getByRole("button", { name: "Show all 10" }));
    expect(screen.getAllByRole("listitem")).toHaveLength(10);
  });
  it("says so when there is nothing", () => {
    render(<Bars items={[]} />);
    expect(screen.getByText("No sales for these filters.")).toBeInTheDocument();
  });
});
