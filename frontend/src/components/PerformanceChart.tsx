import { useState } from "react";
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

export type ChartSeries = { label: string; lines: string[]; positions?: boolean };
export type ChartRow = { round: number; race: string; [key: string]: number | string | null };
export function PerformanceChart({ rows, series }: { rows: ChartRow[]; series: ChartSeries[] }) {
  const [view, setView] = useState(0);
  const { lines, positions } = series[view];
  return <section className="pf-section">
    <h2>Race by race</h2>
    <div className="pf-switch" role="group" aria-label="Chart view">{series.map(({ label }, i) =>
      <button key={label} aria-pressed={i === view} onClick={() => setView(i)}>{label}</button>)}</div>
    <div className="pf-legend">{lines.map((key) => <span key={key}>{key}</span>)}</div>
    <div className="pf-plot">
      <ResponsiveContainer width="100%" height="100%" minWidth={1}>
        <LineChart data={rows} margin={{ top: 12, right: 20, bottom: 6, left: 0 }}>
          <CartesianGrid vertical={false} stroke="var(--race-line)" />
          <XAxis dataKey="round" tickFormatter={(r) => "R" + r} stroke="var(--race-muted)" tickLine={false} minTickGap={10} />
          <YAxis width={38} reversed={positions} domain={positions ? [1, "dataMax"] : [0, "auto"]}
            tickFormatter={(value) => positions && value < 1 ? "" : String(value)}
            allowDecimals={false} stroke="var(--race-muted)" tickLine={false} axisLine={false} />
          <Tooltip labelFormatter={(round) => rows.find((row) => row.round === round)?.race ?? round}
            contentStyle={{ background: "var(--race-bg)", borderColor: "var(--race-line)" }} isAnimationActive={false} />
          {lines.map((key, i) => <Line key={key} dataKey={key} isAnimationActive={false} strokeWidth={2.5}
            stroke={i ? "var(--race-muted)" : "var(--race-accent)"} strokeDasharray={i ? "6 4" : undefined} dot={{ r: 3 }} />)}
        </LineChart>
      </ResponsiveContainer>
    </div>
    <p className="pf-muted">Grand Prix results only. Gaps indicate unavailable or ineligible values.</p>
    <details><summary>View chart values</summary>
      {rows.map((row) => <a className="pf-data-row" href={`#/results/${row.round}`} key={row.round}>
        <span>R{row.round} · {row.race}</span>
        {lines.map((line) => <b key={line}>{line} {row[line] ?? "—"}</b>)}
      </a>)}
    </details>
  </section>;
}
