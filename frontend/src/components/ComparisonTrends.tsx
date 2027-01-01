import { useState } from "react";
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { resultsUrl } from "../data/archive";
import type { Comparison } from "../data/comparison";
import { display } from "./ComparisonStats";

const charts = [
  ["Finishes","finish","Finishing position by race. P1 is at the top."],
  ["GP points","points","Cumulative Grand Prix points in the selection. Sprints and championship adjustments are excluded."],
  ["Grid vs finish","grid","Starting slot and classified finish. P1 is at the top."],
  ["Recent form","form","Rolling average GP points over up to five selected entries, including each plotted race."],
  ["Reliability","reliability","Cumulative finish rate as a percentage of starts in the selection."],
] as const;

export default function ComparisonTrends({ data, labels, colors, metricId, select }: {
  data: Comparison; labels: string[]; colors: string[]; metricId?: string; select: (id: string) => void;
}) {
  const chart = metricId === undefined ? charts[0] : charts.find(([,id]) => id === metricId);
  const [solo, setSolo] = useState<number | null>(null);
  if (!chart) return <section><h2>Chart unavailable</h2>
    <button className="pf-action" onClick={() => select("finish")}>Show finishing positions</button>
  </section>;
  const [,metric,note] = chart;
  const positions = metric === "finish" || metric === "grid";
  const multiYear = new Set(data.series.map(r => r.race.season)).size > 1;
  const rows = data.series.map(({race,a,b}) => ({
    race, round: (multiYear ? race.season+" " : "")+"R"+race.round,
    left: a?.[metric] ?? null, right: b?.[metric] ?? null,
    leftFinish: a?.finish ?? null, rightFinish: b?.finish ?? null,
  }));
  const palette = colors.map((c,i) => i && c === colors[0] ? "var(--race-text)" :
    "color-mix(in srgb,"+c+" var(--duel-chart-color, 76%),var(--race-text))");
  const lines = [
    {key:"left", label:labels[0], side:0, dash:undefined},
    {key:"right", label:labels[1], side:1, dash:"7 4"},
  ] as const;
  const series = metric !== "grid" ? lines : [
    ...lines.map(l => ({...l,label:l.label+" grid",dash:l.side ? "6 3 1 3" : "2 4"})),
    ...lines.map(l => ({...l,label:l.label+" finish",key:l.side ? "rightFinish" as const : "leftFinish" as const})),
  ];
  const format = (value: number | null) => metric === "reliability" && value !== null ?
    value.toFixed(1)+"%" : display(value, positions ? "place" : metric === "form" ? "decimal" : undefined);
  const hasData = labels.map((_,i) => rows.some(r => series.some(l => l.side === i && r[l.key] !== null)));
  const isolated = solo !== null && hasData[solo] ? solo : null;
  return <section>
    <h2>Race trends</h2>
    <div className="pf-switch" role="group" aria-label="Chart view">{charts.map(([title,id]) =>
      <button key={title} aria-pressed={metric===id} onClick={() => select(id)}>{title}</button>)}</div>
    <p>{note} Gaps show missing or ineligible results.</p>
    {!hasData.some(Boolean) ? <p>No eligible values.</p> : <>
      <div className="duel-key" role="group" aria-label="Select a driver to isolate their data">
        {labels.map((label,i) => <button key={i} aria-pressed={isolated === i} disabled={!hasData[i]}
          onClick={() => setSolo(isolated === i ? null : i)} title={"Isolate " + label}>
          <b>{label}</b>{series.filter(l => l.side === i).map(l => <span key={l.key}>
            <svg width="32" height="6" aria-hidden><path d="M0 3H32" strokeWidth="3" stroke={palette[i]} strokeDasharray={l.dash}/></svg>
            {metric === "grid" && l.label.slice(label.length+1)}
          </span>)}
        </button>)}
      </div>
      <div className="pf-plot">
        <ResponsiveContainer width="100%" height="100%" minWidth={1}>
          <LineChart data={rows} margin={{top:12,right:25,left:0,bottom:6}}>
            <CartesianGrid vertical={false} stroke="var(--race-line)"/>
            <XAxis dataKey="round" minTickGap={22} stroke="var(--race-muted)" tickLine={false} />
            <YAxis width={46} reversed={positions} domain={positions ? [1,"dataMax"] : [0,metric === "reliability" ? 100 : "auto"]}
              tickFormatter={v => positions ? "P"+v : metric === "reliability" ? v+"%" : v}
              stroke="var(--race-muted)" allowDecimals={false} tickLine={false} axisLine={false}/>
            <Tooltip labelFormatter={label => label+" · "+rows.find(r => r.round === label)?.race.name}
              formatter={v => format(Number(v))} isAnimationActive={false}
              contentStyle={{background:"var(--race-bg)",borderColor:"var(--race-line)",maxWidth:"78vw",whiteSpace:"normal"}}/>
            {series.map(l => <Line key={l.key} dataKey={l.key} name={l.label} isAnimationActive={false}
              hide={isolated !== null && l.side !== isolated} stroke={palette[l.side]} strokeWidth={2.5}
              strokeDasharray={l.dash} dot={{r: rows.length > 35 || metric === "grid" ? 1.5 : 3}} />)}
          </LineChart>
        </ResponsiveContainer>
      </div>
      <details><summary>View chart values</summary>{rows.map(r => <a key={r.race.id} className="pf-data-row" href={resultsUrl(r.race)}>
        <span>{r.round} · {r.race.name}</span>{series.map(l => <b key={l.key}>{l.label} {format(r[l.key])}</b>)}
      </a>)}</details>
    </>}
  </section>;
}
