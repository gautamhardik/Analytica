"use client";

import { useQuery } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { DEMO, exportUrl, getReportPage, type ReportColumn, type Reports } from "@/lib/api";
import { day, integer, money, month, title } from "@/lib/format";
import { usePlatform, useWorld } from "@/lib/hooks";
import { vault } from "@/scene/worlds";
import { Glyph } from "@/ui/glyph";
import { Loaded, PlatformNote, Table } from "@/ui/kit";

const PAGE_SIZE = 10;
type Cell = string | number | boolean | null;

export function cell(column: ReportColumn, value: Cell): string {
  if (value === null) return "–";
  if (column.type === "money") return money(Number(value));
  if (column.type === "integer") return integer(Number(value));
  if (column.type === "boolean") return value ? "Yes" : "No";
  if (column.type === "date") return day(String(value));
  if (column.name === "order_month") return month(String(value));
  if (column.name.endsWith("_id")) return String(value);
  if (column.name === "state_code" || column.name === "seller_state") return String(value);
  return title(String(value));
}

export default function ReportsPage() {
  const list = usePlatform<Reports>("reports");
  const [id, setId] = useState("monthly_sales");
  const [page, setPage] = useState(1);
  useWorld(useMemo(() => vault(), []));
  const query = useQuery({
    queryKey: ["report", id, page],
    queryFn: ({ signal }) => getReportPage(id, page, PAGE_SIZE, signal),
    placeholderData: (previous, last) => (last?.queryKey[1] === id ? previous : undefined),
  });
  const report = list.data?.reports.find((r) => r.id === id);
  return (
    <div className="sheet">
      <div className="sheet-head">
        <h1>Reports</h1>
        {!DEMO && <a className="primary" href={exportUrl(id)} download><Glyph name="download" /> Download all rows (CSV)</a>}
      </div>
      <Loaded query={list}>
        {(d) => (
          <div className="choices" role="group" aria-label="Report">
            {d.reports.map((r) => (
              <button key={r.id} type="button" aria-pressed={r.id === id} onClick={() => { setId(r.id); setPage(1); }}>{r.name}</button>
            ))}
          </div>
        )}
      </Loaded>
      {report && <p className="hint">{report.description}</p>}
      <PlatformNote />
      <Loaded query={query}>
        {(d) => (
          <>
            <Table caption={report?.name ?? "Report"} head={d.columns.map((c) => ({ label: c.label, number: c.type === "money" || c.type === "integer" }))}
              rows={d.rows.map((row) => d.columns.map((c) => cell(c, row[c.name])))} />
            <div className="pager">
              <button type="button" disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</button>
              <span>{integer((page - 1) * PAGE_SIZE + 1)}–{integer(Math.min(page * PAGE_SIZE, d.pagination.total_items))} of {integer(d.pagination.total_items)}</span>
              <button type="button" disabled={page >= d.pagination.total_pages} onClick={() => setPage(page + 1)}>Next</button>
            </div>
          </>
        )}
      </Loaded>
    </div>
  );
}
