"use client";

import { AnimatePresence, motion } from "motion/react";
import { useEffect, useState, type ReactNode } from "react";
import type { UseQueryResult } from "@tanstack/react-query";
import type { FilterKey, FilterOptions, Insight, KPI } from "@/lib/api";
import { percent, unbroken } from "@/lib/format";
import { usePlatform } from "@/lib/hooks";
import { useApp } from "@/lib/store";
import { filterLabel } from "./lens";

/** A world's words: a headline over the scene and a reading panel beside it. */
export function World({ title, lead, children, legend }: { title: string; lead?: ReactNode; children: ReactNode; legend?: ReactNode }) {
  const [open, setOpen] = useState(true);
  const setPanel = useApp((s) => s.setPanel);
  useEffect(() => {
    setPanel(open);
    return () => setPanel(false);
  }, [open, setPanel]);
  return (
    <>
      <motion.div className="headline" initial={{ opacity: 0, y: 28 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.9, delay: 0.35, ease: [0.2, 0.8, 0.2, 1] }}>
        <h1>{title}</h1>
        {lead && <p>{lead}</p>}
        {legend && <div className="legend">{legend}</div>}
      </motion.div>
      <button type="button" className="panel-toggle" aria-expanded={open} aria-controls="panel" onClick={() => setOpen(!open)}>
        {open ? "Hide details" : "Show details"}
      </button>
      <AnimatePresence initial={false}>
        {open && (
          <motion.div id="panel" className="panel" key="panel" initial={{ opacity: 0, x: 48 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: 48 }}
            transition={{ duration: 0.6, ease: [0.2, 0.8, 0.2, 1] }} tabIndex={0} role="region" aria-label={`${title}: details`}>
            {children}
          </motion.div>
        )}
      </AnimatePresence>
    </>
  );
}

/** Loading, error and data states for one query. Errors are shown, never hidden. */
export function Loaded<T>({ query, children }: { query: UseQueryResult<T>; children: (data: T) => ReactNode }) {
  if (query.error) {
    return (
      <div className="error" role="alert">
        <p>This could not be loaded. {query.error.message}</p>
        <button type="button" onClick={() => void query.refetch()}>Try again</button>
      </div>
    );
  }
  if (query.data === undefined) return <p className="hint" role="status">Loading…</p>;
  return <div className={query.isPlaceholderData ? "stale" : undefined}>{children(query.data)}</div>;
}

export function Section({ title, note, children }: { title: string; note?: ReactNode; children: ReactNode }) {
  return (
    <section>
      <h2>{title}</h2>
      {note && <p className="hint">{note}</p>}
      {children}
    </section>
  );
}

export function Stats({ items }: { items: KPI[] }) {
  return (
    <dl className="stats">
      {items.map((kpi) => (
        <div key={kpi.label}>
          <dt>{kpi.label}</dt>
          <dd>{kpi.formatted}</dd>
          {kpi.change_pct != null && kpi.change_label && (
            <dd className="change">
              {kpi.change_pct > 0 ? "▲" : kpi.change_pct < 0 ? "▼" : "■"} {percent(Math.abs(kpi.change_pct))}{" "}
              <span>{kpi.change_label}</span>
            </dd>
          )}
        </div>
      ))}
    </dl>
  );
}

export interface Bar {
  id: string;
  label: string;
  value: number;
  text: string;
  detail?: string;
  color?: string;
  group?: number;
}

/** Ranked bars. With ``filterKey``, a row is a button that filters the whole app. */
export function Bars({ items, filterKey, limit = 8 }: { items: Bar[]; filterKey?: FilterKey; limit?: number }) {
  const [all, setAll] = useState(false);
  const setFocus = useApp((s) => s.setFocus);
  const toggleFilter = useApp((s) => s.toggleFilter);
  const selected = useApp((s) => (filterKey ? s.filters[filterKey] : undefined));
  const top = items.reduce((m, i) => Math.max(m, i.value), 0) || 1;
  const shown = all ? items : items.slice(0, limit);
  if (!items.length) return <p className="hint">No sales for these filters.</p>;
  return (
    <>
      <ol className="bars">
        {shown.map((item) => {
          const content = (
            <>
              <span className="bar-label">{item.label}</span>
              <span className="bar-value">{item.text}</span>
              <span className="bar-track"><span style={{ width: `${Math.max((item.value / top) * 100, 0.5)}%`, background: item.color }} /></span>
              {item.detail && <small>{item.detail}</small>}
            </>
          );
          const light = {
            onPointerEnter: () => item.group !== undefined && setFocus(item.group),
            onPointerLeave: () => setFocus(null),
          };
          return (
            <li key={item.id} {...light}>
              {filterKey
                ? <button type="button" aria-pressed={selected === item.id} onClick={() => toggleFilter(filterKey, item.id)}>{content}</button>
                : <div>{content}</div>}
            </li>
          );
        })}
      </ol>
      {items.length > limit && (
        <button type="button" className="more" onClick={() => setAll(!all)}>{all ? "Show fewer" : `Show all ${items.length}`}</button>
      )}
    </>
  );
}

const MARKS: Record<Insight["severity"], string> = { positive: "●", neutral: "○", warning: "▲", critical: "■" };

/** ``lights``: hovering a row lights the matching star (only in the constellation). */
export function InsightList({ items, lights = false }: { items: Insight[]; lights?: boolean }) {
  const setFocus = useApp((s) => s.setFocus);
  return (
    <ul className="insights">
      {items.map((insight, i) => (
        <li key={insight.title} data-severity={insight.severity} onPointerEnter={() => lights && setFocus(i)} onPointerLeave={() => lights && setFocus(null)}>
          <span aria-hidden>{lights ? i + 1 : MARKS[insight.severity]}</span>
          <div>
            <strong>{insight.title}</strong>
            <p>{unbroken(insight.detail)}</p>
          </div>
        </li>
      ))}
    </ul>
  );
}

export function Table({ head, rows, caption }: { head: { label: string; number?: boolean }[]; rows: ReactNode[][]; caption: string }) {
  return (
    <div className="table" tabIndex={0} role="region" aria-label={caption}>
      <table>
        <thead><tr>{head.map((h) => <th key={h.label} scope="col" className={h.number ? "number" : undefined}>{h.label}</th>)}</tr></thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i}>{row.map((cell, j) => <td key={j} className={head[j].number ? "number" : undefined}>{cell}</td>)}</tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** Tells the reader when a world does not follow the filters. */
export function PlatformNote() {
  const filters = useApp((s) => s.filters);
  const { data: options } = usePlatform<FilterOptions>("filters");
  const active = Object.entries(filters) as [FilterKey, string][];
  if (!active.length) return null;
  const names = active.map(([k, v]) => filterLabel(k, v, options)).join(" and ");
  return <p className="hint platform">Always covers the whole platform. Your filter ({names}) does not apply here.</p>;
}

export const Swatch = ({ color, label }: { color: string; label: string }) => (
  <span className="swatch"><i style={{ background: color }} />{label}</span>
);
