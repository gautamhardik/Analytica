"use client";

import { useQuery } from "@tanstack/react-query";
import { useMemo } from "react";
import type { FilterOptions, Geography } from "@/lib/api";
import { integer, money, moneyShort, percent } from "@/lib/format";
import { useFiltered, usePlatform, useWorld } from "@/lib/hooks";
import { useApp } from "@/lib/store";
import { map, REVENUE_RAMP, type BrazilMap } from "@/scene/worlds";
import { Bars, InsightList, Loaded, Section, Stats, Swatch, Table, World } from "@/ui/kit";

async function loadBrazil(): Promise<BrazilMap> {
  const response = await fetch("/data/brazil.json");
  if (!response.ok) throw new Error("The map coordinates could not be loaded.");
  return response.json();
}

export default function BrazilPage() {
  const query = useFiltered<Geography>("geography");
  const brazil = useQuery({ queryKey: ["brazil"], queryFn: loadBrazil, staleTime: Infinity });
  const { data: options } = usePlatform<FilterOptions>("filters");
  const selected = useApp((s) => s.filters.state);
  const names = useMemo(() => new Map(options?.states.map((s) => [s.value, s.label])), [options]);
  const { data } = query;
  useWorld(useMemo(() => (data && brazil.data ? map(brazil.data, data, names) : null), [data, brazil.data, names]));
  const state = data?.states.find((s) => s.state_code === selected);
  const name = (code: string) => names.get(code) ?? code;
  return (
    <World
      title={state ? name(state.state_code) : "Where Brazil buys"}
      lead="19,004 zip codes at their real coordinates. The ground rises with revenue; pick a state to follow it everywhere."
      legend={<><Swatch color={REVENUE_RAMP[0]} label="Low revenue" /><Swatch color={REVENUE_RAMP[1]} label="High revenue" /></>}
    >
      {brazil.error && <p className="error" role="alert">{brazil.error.message}</p>}
      <Loaded query={query}>
        {(d) => (
          <>
            {state && (
              <Section title={name(state.state_code)}>
                <dl className="stats">
                  <div><dt>Revenue</dt><dd>{moneyShort(state.total_revenue)}</dd></div>
                  <div><dt>Orders</dt><dd>{integer(state.total_orders)}</dd></div>
                  <div><dt>Freight share</dt><dd>{percent((state.total_freight_cost / state.total_revenue) * 100)}</dd></div>
                </dl>
              </Section>
            )}
            <Section title={state ? "The whole country" : "At a glance"}>
              <Stats items={[d.kpis.total_revenue, d.kpis.total_freight, d.kpis.total_states]} />
            </Section>
            <Section title="What stands out"><InsightList items={d.insights} /></Section>
            <Section title="States by revenue">
              <Bars filterKey="state" items={d.states.map((s) => ({
                id: s.state_code, label: name(s.state_code), value: s.total_revenue, text: moneyShort(s.total_revenue),
                detail: `${percent(s.revenue_share_pct)} of revenue`,
              }))} />
            </Section>
            <Section title="What delivery costs" note="Freight as a share of what customers pay, order value included.">
              <Table caption="Freight by state" head={[{ label: "State" }, { label: "Freight", number: true }, { label: "Share", number: true }, { label: "Per order", number: true }]}
                rows={[...d.states].filter((s) => s.total_revenue > 0)
                  .sort((a, b) => b.total_freight_cost / b.total_revenue - a.total_freight_cost / a.total_revenue)
                  .map((s) => [name(s.state_code), money(s.total_freight_cost), percent((s.total_freight_cost / s.total_revenue) * 100), money(s.total_freight_cost / s.total_orders)])} />
            </Section>
          </>
        )}
      </Loaded>
    </World>
  );
}
