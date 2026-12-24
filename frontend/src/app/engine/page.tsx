"use client";

import { useMemo } from "react";
import type { Drift, Forecast, Health, Segmentation } from "@/lib/api";
import { DEMO } from "@/lib/api";
import { day, decimal, integer, percent } from "@/lib/format";
import { usePlatform, useWorld } from "@/lib/hooks";
import { engine } from "@/scene/worlds";
import { Loaded, Section, Table, World } from "@/ui/kit";

const STATUS: Record<Drift["status"], string> = { healthy: "Healthy", watch: "Watch", drifted: "Drifted", unavailable: "Not available" };

export default function Engine() {
  const health = usePlatform<Health>("health");
  const drift = usePlatform<Drift>("forecasting/drift");
  const segmentation = usePlatform<Segmentation>("segmentation");
  const forecast = usePlatform<Forecast>("forecasting");
  const settled = drift.data !== undefined || drift.isError;
  useWorld(useMemo(() => (settled ? engine(drift.data) : null), [settled, drift.data]));
  return (
    <World title="Under the hood" lead="Is everything running, and can the models still be trusted? The ring lifts where recent sales drift away from the training data.">
      <Section title="System">
        <Loaded query={health}>
          {(d) => DEMO ? <p className="hint">The demo runs on saved data, without a server.</p> : (
            <dl className="facts">
              <div><dt>Status</dt><dd>{d.status === "ok" ? "Running" : "Not ready"}</dd></div>
              <div><dt>Database</dt><dd>{d.database}</dd></div>
              <div><dt>Warehouse</dt><dd>{d.warehouse}</dd></div>
              <div><dt>Cache</dt><dd>{d.cache}</dd></div>
              <div><dt>Version</dt><dd>{d.version}</dd></div>
            </dl>
          )}
        </Loaded>
      </Section>
      <Section title="Forecast drift">
        <Loaded query={drift}>
          {(d) => (
            <>
              <p><strong>{STATUS[d.status]}.</strong> {d.message}</p>
              {d.top_features.length > 0 && (
                <Table caption="Feature drift" head={[{ label: "Feature" }, { label: "Training", number: true }, { label: `Last ${d.window_days} days`, number: true }, { label: "Shift", number: true }]}
                  rows={d.top_features.map((f) => [f.feature.replace(/_/g, " "), decimal(f.train_mean), decimal(f.recent_mean), `${f.z_score > 0 ? "+" : ""}${decimal(f.z_score)} σ`])} />
              )}
              <p className="hint">Watch from {decimal(d.watch_threshold)} σ, drifted from {decimal(d.drift_threshold)} σ.</p>
            </>
          )}
        </Loaded>
      </Section>
      <Section title="Models">
        <Loaded query={forecast}>
          {({ metadata: m }) => (
            <dl className="facts">
              <div><dt>Forecast</dt><dd>{m.algorithm}, trained {day(m.training_date)}</dd></div>
              <div><dt>Test error</dt><dd>{percent(m.test_wape)} of daily revenue</dd></div>
              <div><dt>Interval</dt><dd>Held {percent(m.interval_coverage_90 * 100, 0)} of test days (aim: 90%)</dd></div>
            </dl>
          )}
        </Loaded>
        <Loaded query={segmentation}>
          {({ metadata: m }) => (
            <dl className="facts">
              <div><dt>Personas</dt><dd>K-Means with {m.clusters} groups, trained {day(m.training_date)}</dd></div>
              <div><dt>Silhouette</dt><dd>{decimal(m.silhouette_score)} (1 is perfect separation)</dd></div>
              <div><dt>Stability</dt><dd>{decimal(m.stability_ari)} agreement when refit on half the data</dd></div>
              <div><dt>Customers</dt><dd>{integer(m.total_customers)}</dd></div>
            </dl>
          )}
        </Loaded>
      </Section>
    </World>
  );
}
