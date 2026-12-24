"use client";

import { useMemo } from "react";
import type { Products } from "@/lib/api";
import { integer, money, moneyShort, percent, title } from "@/lib/format";
import { useFiltered, useWorld } from "@/lib/hooks";
import { useApp } from "@/lib/store";
import { PRICE_RAMP, products } from "@/scene/worlds";
import { Bars, InsightList, Loaded, Section, Stats, Swatch, World } from "@/ui/kit";

export default function ProductsPage() {
  const query = useFiltered<Products>("products");
  const selected = useApp((s) => s.filters.category);
  const { data } = query;
  useWorld(useMemo(() => (data ? products(data) : null), [data]));
  return (
    <World
      title={selected ? title(selected) : "Category planets"}
      lead="A planet's volume is its revenue and its brightness the average price. The largest sits in the middle."
      legend={<><Swatch color={PRICE_RAMP[0]} label="Cheap" /><Swatch color={PRICE_RAMP[1]} label="Expensive" /></>}
    >
      <Loaded query={query}>
        {(d) => (
          <>
            <Stats items={[d.kpis.total_revenue, d.kpis.total_items_sold, d.kpis.total_categories]} />
            <Section title="What stands out"><InsightList items={d.insights} /></Section>
            <Section title="Categories">
              <Bars filterKey="category" items={d.categories.map((c, i) => ({
                id: c.product_category, label: title(c.product_category), value: c.total_revenue, text: moneyShort(c.total_revenue), group: i,
                detail: `${integer(c.total_items_sold)} items at ${money(c.average_item_price)}, ${percent(c.revenue_share_pct)} of revenue`,
              }))} />
            </Section>
            <Section title="Top sellers" note="By revenue. Pick one to see only its sales.">
              <Bars filterKey="seller" limit={6} items={d.top_sellers.map((s) => ({
                id: s.seller_id, label: `${title(s.seller_city)} (${s.seller_state})`, value: s.total_revenue_generated,
                text: moneyShort(s.total_revenue_generated), detail: `${integer(s.orders_fulfilled)} orders, seller ${s.seller_id.slice(0, 8)}`,
              }))} />
            </Section>
          </>
        )}
      </Loaded>
    </World>
  );
}
