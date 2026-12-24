"use client";

import { useQuery } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { DEMO, get, type CustomerProfile, type Customers, type Reconciliation, type Segmentation } from "@/lib/api";
import { day, decimal, integer, money, moneyShort, percent, title } from "@/lib/format";
import { useFiltered, usePlatform, useWorld } from "@/lib/hooks";
import { people, PERSONA_COLORS } from "@/scene/worlds";
import { Bars, InsightList, Loaded, PlatformNote, Section, Stats, Swatch, Table, World } from "@/ui/kit";

const SEGMENT_NAMES: Record<string, string> = { new: "One-time", repeat: "Repeat", vip: "VIP" };

export default function People() {
  const segmentation = usePlatform<Segmentation>("segmentation");
  const customers = useFiltered<Customers>("customers");
  const reconciliation = usePlatform<Reconciliation>("customers/segments-reconciliation");
  const { data } = segmentation;
  useWorld(useMemo(() => (data ? people(data) : null), [data]));
  const [id, setId] = useState("");
  return (
    <World
      title="Four kinds of customers"
      lead="Customers who buy alike float near each other. The model found the groups from order count, basket, spend and timing alone."
      legend={data?.personas.map((p, i) => <Swatch key={p.cluster_id} color={PERSONA_COLORS[i]} label={p.persona} />)}
    >
      <PlatformNote />
      <Loaded query={segmentation}>
        {(d) => (
          <Section title="Personas" note={`${integer(d.metadata.total_customers)} customers. Separation is ${d.metadata.silhouette_score >= 0.5 ? "strong" : "moderate"} (silhouette ${decimal(d.metadata.silhouette_score)}), so the groups overlap at the edges.`}>
            <Bars items={d.personas.map((p, i) => ({
              id: String(p.cluster_id), label: p.persona, value: p.total_revenue, text: moneyShort(p.total_revenue), color: PERSONA_COLORS[i], group: i,
              detail: `${integer(p.customer_count)} customers, ${money(p.avg_revenue)} each. ${p.recommended_action}`,
            }))} />
          </Section>
        )}
      </Loaded>
      <Loaded query={customers}>
        {(d) => (
          <>
            <Section title="Customers in this view">
              <Stats items={[d.kpis.total_customers, d.kpis.repeat_customers, d.kpis.avg_lifetime_spend, d.kpis.avg_orders_per_customer]} />
              <InsightList items={d.insights} />
            </Section>
            <Section title="How much they spend">
              <Bars items={d.spending_tiers.map((t) => ({
                id: t.tier, label: t.tier, value: t.customer_count, text: integer(t.customer_count), detail: `${moneyShort(t.tier_revenue)} in total`,
              }))} />
            </Section>
            <Section title="Highest spenders" note="Pick an ID to look the customer up.">
              <Table caption="Highest spending customers" head={[{ label: "Customer" }, { label: "Spent", number: true }, { label: "Orders", number: true }]}
                rows={d.top_customers.map((c) => [
                  <button key="id" type="button" className="link mono" onClick={() => setId(c.customer_unique_id)}>{c.customer_unique_id.slice(0, 12)}…</button>,
                  money(c.lifetime_revenue), integer(c.total_orders),
                ])} />
            </Section>
          </>
        )}
      </Loaded>
      <Lookup id={id} setId={setId} />
      <Loaded query={reconciliation}>
        {(d) => (
          <Section title="Rules against the model" note={`${percent(d.overall_agreement)} of customers sit in the most common rule segment of their persona.`}>
            <Table caption="Customers per rule segment and persona" head={[{ label: "Persona" }, ...Object.keys(d.segment_totals).map((s) => ({ label: SEGMENT_NAMES[s] ?? s, number: true }))]}
              rows={d.personas.map((persona) => [persona, ...Object.keys(d.segment_totals).map((s) =>
                integer(d.matrix.find((c) => c.persona === persona && c.rule_segment === s)?.customer_count ?? 0))])} />
          </Section>
        )}
      </Loaded>
    </World>
  );
}

function Lookup({ id, setId }: { id: string; setId: (id: string) => void }) {
  const wanted = id.trim().toLowerCase();
  const valid = /^[0-9a-f]{32}$/.test(wanted);
  const query = useQuery({
    queryKey: ["customer", wanted], enabled: valid,
    queryFn: ({ signal }) => get<CustomerProfile>(`customers/${wanted}`, {}, signal),
  });
  return (
    <Section title="Look up a customer" note={DEMO ? "The demo has the 20 highest spenders." : undefined}>
      <input className="field mono" type="text" aria-label="Customer ID" placeholder="32-character customer ID" value={id} maxLength={40} onChange={(e) => setId(e.target.value)} />
      {wanted && !valid && <p className="hint">An ID has 32 characters, 0-9 and a-f.</p>}
      {valid && (query.error
        ? <p className="error" role="alert">{"status" in query.error && query.error.status === 404 ? "No customer has this ID." : query.error.message}</p>
        : query.data ? (
          <dl className="facts">
            <div><dt>Persona</dt><dd>{query.data.persona ?? "Not assigned"}</dd></div>
            <div><dt>Segment</dt><dd>{SEGMENT_NAMES[query.data.segment] ?? query.data.segment}</dd></div>
            <div><dt>Spent</dt><dd>{money(query.data.total_revenue)}</dd></div>
            <div><dt>Orders</dt><dd>{integer(query.data.total_orders)}</dd></div>
            <div><dt>Last order</dt><dd>{day(query.data.last_order_date)}</dd></div>
            <div><dt>Bought</dt><dd>{query.data.purchased_categories.map(title).join(", ")}</dd></div>
          </dl>
        ) : <p className="hint" role="status">Looking…</p>)}
    </Section>
  );
}
