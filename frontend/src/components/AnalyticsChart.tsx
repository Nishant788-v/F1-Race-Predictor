import { lazy, Suspense, useState } from "react";
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { resultsUrl, type Race } from "../data/archive";
import { surname } from "../data/homepage";
import { trendData, type Group, type Participant, type Trend } from "../data/analytics";

const charts = {
  points: ["GP points", "Cumulative Grand Prix points. Sprints and championship adjustments are excluded."],
  reliability: ["Finish rate", "Cumulative share of starts finished, including lapped cars. Disqualifications count as starts. DNS entries do not."],
  grid: ["Grid vs finish", "Only valid starting slots paired with numeric finishes. Constructors use the mean of eligible cars. The archive has no qualifying classifications."],
  form: ["Pre-race form", "Actual GP points and the V0.6 average before each race. The average uses up to five earlier appearances across seasons and circuits, excluding the race shown."],
} as const;
const dashes = [undefined, "9 3", "4 3", "10 3 2 3", "2 3"];

type ChartProps = {
  events: Race[]; ranking: Participant[]; focus: Participant; group: Group; metric: Trend;
};

function Plot({ events, ranking, focus, group, metric, prior }: ChartProps & { prior?: Parameters<typeof trendData>[5] }) {
  const { names, rows } = trendData(events, ranking, focus, group, metric, prior);
  const [solo, setSolo] = useState<number | null>(null);
  const grid = metric === "grid";
  const rate = metric === "reliability";
  const format = (value: number | null) => value == null ? "—" :
    (grid ? "P" : "") + Number(value.toFixed(rate ? 1 : 2)) + (rate ? "%" : "");
  const color = (i: number) => "var(--plot-" + i + ")";
  if (!rows.some(row => row.values.some(v => v !== null))) {
    return <p className="pf-muted">No eligible values for this selection. Try another circuit or season.</p>;
  }
  return <>
    <div className="an-key" role="group" aria-label="Isolate a series">
      {names.map((name,i) => <button key={name} aria-pressed={solo === i} aria-label={"Isolate " + name} title={"Isolate " + name}
        disabled={!rows.some(row => row.values[i] !== null)} onClick={() => setSolo(solo === i ? null : i)}>
        <svg width="24" height="6" aria-hidden><path d="M0 3H24" strokeWidth={3} stroke={color(i)} strokeDasharray={dashes[i]} /></svg>
        {group === "drivers" && (rate || metric === "points") ? surname(name) : name}
      </button>)}
    </div>
    <div className="pf-plot">
      <ResponsiveContainer width="100%" height="100%" minWidth={1}>
        <LineChart data={rows} margin={{ top: 12, right: 20, left: 0, bottom: 4 }}>
          <CartesianGrid stroke="var(--race-line)" vertical={false} />
          <XAxis dataKey="label" tickLine={false} stroke="var(--race-muted)" minTickGap={20}/>
          <YAxis reversed={grid} width={46} tickCount={6} axisLine={false} tickLine={false} stroke="var(--race-muted)"
            domain={grid ? [1,"dataMax"] : [0,rate ? 100 : "auto"]} allowDecimals={false} tickFormatter={format}/>
          <Tooltip isAnimationActive={false} formatter={v => format(Number(v))}
            labelFormatter={label => label + " · " + (rows.find(r => r.label === label)?.race.name ?? "")}
            contentStyle={{background:"var(--race-bg)", borderColor:"var(--race-line)", maxWidth:"75vw", whiteSpace:"normal"}} />
          {names.map((name,i) => <Line key={name} dataKey={"values." + i} name={name} stroke={color(i)}
            strokeWidth={i ? 2 : 3} strokeDasharray={dashes[i]} hide={solo !== null && solo !== i}
            dot={{r: rows.length > 30 ? 1.5 : 3, fill:"var(--race-bg)"}} isAnimationActive={false} />)}
        </LineChart>
      </ResponsiveContainer>
    </div>
    <details><summary>Race values and results</summary>
      {rows.map(({ race, label, values }) => <a className="an-values" key={race.id} href={resultsUrl(race)}>
        <b>{label} · {race.name} ↗</b>
        {values.map((v,i) => <span key={names[i]}>{names[i]} <strong>{format(v)}</strong></span>)}
      </a>)}
    </details>
  </>;
}

// Keep the full feature CSV off the default analytics route.
const FormPlot = lazy(async () => {
  const { preview } = await import("../data/comparisonFeatures");
  return { default: (props: ChartProps) => <Plot {...props} prior={preview} /> };
});

export function AnalyticsChart(props: Omit<ChartProps,"metric">) {
  const [metric, setMetric] = useState<Trend>("points");
  const PlotComponent = metric === "form" ? FormPlot : Plot;
  return <section className="an-chart">
    <div className="pf-switch" role="group" aria-label="Chart metric">
      {(Object.keys(charts) as Trend[]).map(key =>
        <button key={key} aria-pressed={key === metric} onClick={() => setMetric(key)}>{charts[key][0]}</button>)}
    </div>
    <Suspense fallback={<p>Loading pre-race features…</p>}>
      <PlotComponent key={[metric,props.group,props.focus.id,props.events[0].id,props.events.length].join("/")} {...props} metric={metric}/>
    </Suspense>
    <p className="pf-muted">{metric === "grid" || metric === "form" ? props.focus.name + " · " :
      "Selected entry and up to four other GP points leaders. "}{charts[metric][1]} Gaps mean missing or ineligible data.</p>
  </section>;
}
