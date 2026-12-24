"use client";

import Link from "next/link";
import { useMemo } from "react";
import type { Executive } from "@/lib/api";
import { integer, moneyShort, percent, title } from "@/lib/format";
import { useFiltered, useWorld } from "@/lib/hooks";
import { COLORS, core, POINTS } from "@/scene/worlds";
import { Bars, InsightList, Loaded, Section, Stats, Swatch, World } from "@/ui/kit";

export default function Marketplace() {
  const query = useFiltered<Executive>("executive");
  const { data } = query;
  useWorld(useMemo(() => (data ? core(data) : null), [data]));
  const orders = data?.kpis.total_orders.value ?? 0;
  return (
    <World
      title={data ? data.kpis.total_revenue.formatted : "Analytica"}
      lead={data && (orders > 0
        ? <>{data.kpis.total_orders.formatted} orders on the Olist marketplace. Each light stands for about {orders < POINTS ? "one order or less" : `${integer(Math.round(orders / POINTS))} orders`}, the oldest at the centre. <Link href="/time/">Unroll them in time</Link></>
        : "No sales match these filters.")}
      legend={<><Swatch color={COLORS.sky} label="Late 2016" /><Swatch color={COLORS.lagoon} label="Mid 2017" /><Swatch color={COLORS.gold} label="Early 2018" /><Swatch color={COLORS.papaya} label="Aug 2018" /></>}
    >
      <Loaded query={query}>
        {(d) => (
          <>
            <Stats items={[d.kpis.total_orders, d.kpis.total_customers, d.kpis.average_order_value]} />
            <Section title="What stands out"><InsightList items={d.insights} /></Section>
            <Section title="Leading categories">
              <Bars filterKey="category" items={d.top_categories.map((c) => ({
                id: c.product_category, label: title(c.product_category), value: c.total_revenue,
                text: moneyShort(c.total_revenue), detail: `${percent(c.revenue_share_pct)} of revenue`,
              }))} />
            </Section>
          </>
        )}
      </Loaded>
    </World>
  );
}
