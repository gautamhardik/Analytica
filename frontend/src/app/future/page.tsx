"use client";

import { useMemo, useState } from "react";
import type { Forecast } from "@/lib/api";
import { day, integer, money, month, moneyShort, percent } from "@/lib/format";
import { usePlatform, useWorld } from "@/lib/hooks";
import { COLORS, future } from "@/scene/worlds";
import { Bars, Loaded, PlatformNote, Section, Swatch, Table, World } from "@/ui/kit";

export default function Future() {
  const query = usePlatform<Forecast>("forecasting");
  const { data } = query;
  useWorld(useMemo(() => (data ? future(data) : null), [data]));
  const [change, setChange] = useState(0);
  return (
    <World
      title="The next 40 days"
      lead={data && `From ${day(data.metadata.forecast_start)} to ${day(data.metadata.forecast_end)}. The mist around the line is the range that held ${percent(data.metadata.interval_coverage_90 * 100, 0)} of days when we tested it.`}
      legend={<><Swatch color={COLORS.lagoon} label="Actual" /><Swatch color={COLORS.light} label="Predicted in the backtest" /><Swatch color={COLORS.papaya} label="Forecast" /></>}
    >
      <PlatformNote />
      <Loaded query={query}>
        {(d) => {
          const m = d.metadata;
          const total = d.daily_forecast.reduce((sum, x) => sum + x.forecast, 0);
          const ahead = d.monthly.filter((x) => x.days_forecast > 0);
          return (
            <>
              <dl className="stats">
                <div><dt>Forecast total</dt><dd>{moneyShort(total * (1 + change / 100))}</dd></div>
                <div><dt>Typical daily error</dt><dd>{percent(m.test_wape)}</dd></div>
              </dl>
              <Section title="What if" note="Scales the forecast by your own assumption. It is not a prediction.">
                <label className="slider">
                  <input type="range" min={-30} max={30} step={5} value={change} onChange={(e) => setChange(Number(e.target.value))} aria-label="Assumed change in percent" />
                  <output>{change > 0 ? "+" : ""}{change}%</output>
                </label>
              </Section>
              <Section title="By month">
                <Table caption="Observed and forecast revenue by month" head={[{ label: "Month" }, { label: "Observed", number: true }, { label: "Forecast", number: true }, { label: "Total", number: true }]}
                  rows={ahead.map((x) => [
                    month(x.month), `${moneyShort(x.observed_revenue)} (${x.days_observed} d)`, `${moneyShort(x.forecast_revenue * (1 + change / 100))} (${x.days_forecast} d)`,
                    moneyShort(x.observed_revenue + x.forecast_revenue * (1 + change / 100)),
                  ])} />
              </Section>
              <Section title="Four methods raced" note={`${m.algorithm} won on the validation windows, so it makes this forecast. The bars show its rivals' error on ${m.folds.length} later windows; shorter is better.`}>
                <Bars items={m.candidates.map((c) => ({
                  id: c.model, label: c.model, value: c.test_wape, text: percent(c.test_wape), detail: `Validation ${percent(c.validation_wape)}, ${money(c.test_mae)} a day`,
                  color: c.model === m.algorithm ? COLORS.papaya : undefined,
                }))} />
              </Section>
              <Section title="How the tests went" note={`Each window was predicted ${m.horizon_days} days ahead using only earlier data.`}>
                <Table caption="Backtest windows" head={[{ label: "Window" }, { label: "Actual", number: true }, { label: "Predicted", number: true }, { label: "Daily error", number: true }]}
                  rows={m.folds.map((f) => [`${day(f.start)} to ${day(f.end)}`, moneyShort(f.actual_total), moneyShort(f.predicted_total), percent(f.wape)])} />
              </Section>
              {d.top_features.length > 0 && (
                <Section title="What the model looks at">
                  <Bars items={d.top_features.map((f) => ({ id: f.feature, label: f.feature.replace(/_/g, " "), value: f.importance_pct, text: percent(f.importance_pct) }))} />
                </Section>
              )}
              <p className="hint">Trained on {day(m.history_start)} to {day(m.data_cutoff)}, {integer(d.daily_test.length)} days held out for testing.</p>
            </>
          );
        }}
      </Loaded>
    </World>
  );
}
