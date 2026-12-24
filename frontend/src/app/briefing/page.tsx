"use client";

import { useQuery } from "@tanstack/react-query";
import { useEffect, useMemo, useState } from "react";
import type { Briefing, FilterOptions, Forecast, Geography, Insights, Products, Sales, Segmentation } from "@/lib/api";
import { unbroken } from "@/lib/format";
import { useFiltered, usePlatform, useReducedMotion, useWorld } from "@/lib/hooks";
import { constellation, future, map, people, products, SEVERITY_COLORS, time, type BrazilMap, type Layout } from "@/scene/worlds";
import { Glyph } from "@/ui/glyph";
import { InsightList, Loaded, Section, Swatch, World } from "@/ui/kit";

/** Long enough to read the text aloud at a calm pace, plus the flight there. */
const seconds = (text: string) => 3 + text.split(/\s+/).length / 2.6;

export default function BriefingPage() {
  const report = useFiltered<Briefing>("executive-summary");
  const insights = useFiltered<Insights>("insights");
  const sales = useFiltered<Sales>("sales");
  const geography = useFiltered<Geography>("geography");
  const catalogue = useFiltered<Products>("products");
  const segmentation = usePlatform<Segmentation>("segmentation");
  const forecast = usePlatform<Forecast>("forecasting");
  const { data: options } = usePlatform<FilterOptions>("filters");
  const brazil = useQuery({
    queryKey: ["brazil"], staleTime: Infinity,
    queryFn: async (): Promise<BrazilMap> => {
      const response = await fetch("/data/brazil.json");
      if (!response.ok) throw new Error("The map coordinates could not be loaded.");
      return response.json();
    },
  });
  const [step, setStep] = useState<number | null>(null);
  const [playing, setPlaying] = useState(false);
  const reduced = useReducedMotion();
  const sections = report.data?.sections ?? [];
  const current = step === null ? undefined : sections[step];

  const home = useMemo(() => (insights.data ? constellation(insights.data) : null), [insights.data]);
  const scenes = useMemo<Record<string, () => Layout | null>>(() => {
    const customers = () => (segmentation.data ? people(segmentation.data) : null);
    return {
      "Revenue Performance": () => (sales.data ? time(sales.data) : null),
      "Customer Health": customers,
      "Product Performance": () => (catalogue.data ? products(catalogue.data) : null),
      "Geographic Distribution": () => (geography.data && brazil.data
        ? map(brazil.data, geography.data, new Map(options?.states.map((s) => [s.value, s.label]))) : null),
      "Customer Segmentation (ML)": customers,
      "Revenue Forecast": () => (forecast.data ? future(forecast.data) : null),
    };
  }, [segmentation.data, sales.data, catalogue.data, geography.data, brazil.data, options, forecast.data]);
  useWorld(useMemo(() => (current ? scenes[current.title]?.() ?? home : home), [current, scenes, home]));

  useEffect(() => {
    if (!playing || !current || step === null) return;
    const timer = setTimeout(() => {
      if (step + 1 < sections.length) setStep(step + 1);
      else { setPlaying(false); setStep(null); }
    }, seconds(current.summary) * 1000);
    return () => clearTimeout(timer);
  }, [playing, current, step, sections.length]);

  const go = (next: number) => setStep(Math.min(Math.max(next, 0), sections.length - 1));

  if (current && step !== null) {
    return (
      <div className="tour" role="region" aria-label="Guided briefing">
        <div className="tour-text" key={step} aria-live="polite">
          <h1>{current.title}</h1>
          <p>{unbroken(current.summary)}</p>
          <p className="advice">{unbroken(current.recommendation)}</p>
          {current.platform_wide && Object.keys(report.data!.scope.applied ?? {}).length > 0 && <p className="hint">Covers the whole platform.</p>}
        </div>
        <div className="tour-controls">
          <button type="button" className="tool icon" aria-label="Previous" disabled={step === 0} onClick={() => go(step - 1)}><Glyph name="back" /></button>
          <button type="button" className="tool icon" aria-label={playing ? "Pause" : "Play"} onClick={() => setPlaying(!playing)}><Glyph name={playing ? "pause" : "play"} /></button>
          <button type="button" className="tool icon" aria-label="Next" disabled={step === sections.length - 1} onClick={() => go(step + 1)}><Glyph name="next" /></button>
          <ol className="steps">
            {sections.map((s, i) => (
              <li key={s.title}><button type="button" aria-label={s.title} aria-current={i === step ? "step" : undefined} onClick={() => go(i)} /></li>
            ))}
          </ol>
          <button type="button" className="tool" onClick={() => { setPlaying(false); setStep(null); }}><Glyph name="close" /> <span>End tour</span></button>
        </div>
      </div>
    );
  }

  return (
    <World
      title="The briefing"
      lead={report.data && unbroken(report.data.executive_summary)}
      legend={<><Swatch color={SEVERITY_COLORS.positive} label="Good" /><Swatch color={SEVERITY_COLORS.neutral} label="For information" /><Swatch color={SEVERITY_COLORS.warning} label="Watch" /><Swatch color={SEVERITY_COLORS.critical} label="Act" /></>}
    >
      <Loaded query={report}>
        {(d) => (
          <>
            {d.sections.length > 0 && (
              <button type="button" className="primary" onClick={() => { setStep(0); setPlaying(!reduced); }}>
                <Glyph name="play" /> Take the guided tour
              </button>
            )}
            {d.key_risks.length > 0 && <Section title="Risks"><ul className="plain">{d.key_risks.map((r) => <li key={r}>{r}</li>)}</ul></Section>}
            {d.opportunities.length > 0 && <Section title="Opportunities"><ul className="plain">{d.opportunities.map((o) => <li key={o}>{o}</li>)}</ul></Section>}
          </>
        )}
      </Loaded>
      <Loaded query={insights}>
        {(d) => <Section title="Every insight" note="Numbered like the stars. Written by fixed rules from the data, not by a language model."><InsightList items={d.insights} lights /></Section>}
      </Loaded>
    </World>
  );
}
