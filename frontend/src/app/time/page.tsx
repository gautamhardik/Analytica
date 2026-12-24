"use client";

import { useMemo } from "react";
import type { Sales } from "@/lib/api";
import { integer, money, month, moneyShort, percent, title } from "@/lib/format";
import { useFiltered, useWorld } from "@/lib/hooks";
import { useApp } from "@/lib/store";
import { time } from "@/scene/worlds";
import { Bars, InsightList, Loaded, Section, Stats, Swatch, Table, World } from "@/ui/kit";

export default function Time() {
  const query = useFiltered<Sales>("sales");
  const selected = useApp((s) => s.filters.month);
  const { data } = query;
  useWorld(useMemo(() => (data ? time(data) : null), [data]));
  return (
    <World
      title={selected ? month(selected) : "Month by month"}
      lead="Each column is one month and its height is revenue. Pick a column to see only that month everywhere."
      legend={<Swatch color="#5d6b66" label="Partial month: the data starts or stops inside it" />}
    >
      <Loaded query={query}>
        {(d) => (
          <>
            <Stats items={[d.kpis.total_revenue, d.kpis.total_orders, d.kpis.average_order_value]} />
            <Section title="What stands out"><InsightList items={d.insights} /></Section>
            <Section title={selected ? `Categories in ${month(selected)}` : "Categories"}>
              <Bars filterKey="category" items={d.categories.map((c) => ({
                id: c.product_category, label: title(c.product_category), value: c.total_revenue,
                text: moneyShort(c.total_revenue), detail: `${percent(c.revenue_share_pct)} of revenue`,
              }))} />
            </Section>
            <Section title="Every month">
              <Table caption="Monthly sales" head={[{ label: "Month" }, { label: "Revenue", number: true }, { label: "Orders", number: true }, { label: "Per order", number: true }]}
                rows={d.monthly_trend.map((m) => [
                  month(m.order_month) + (m.complete ? "" : " (partial)"), money(m.total_revenue), integer(m.total_orders), money(m.average_order_value),
                ])} />
            </Section>
          </>
        )}
      </Loaded>
    </World>
  );
}
