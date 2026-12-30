import { useState } from "react";
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { flagCodes, profileAssets } from "../data/profiles";
import type { Profile, ProfileAsset } from "../data/profiles";
import { currentSeason } from "../data/projectData";
import { shortName } from "../data/homepage";
import "../styles/profiles.css";

export function Flag({ nationality }: { nationality: string }) {
  return <span className="pf-flag"><img alt="" src={`/flags/${flagCodes[nationality]}.svg`} />{nationality}</span>;
}

export function Logo({ team }: { team: string }) {
  const logo = profileAssets.find((asset) => asset.entity === team && asset.season === Number(currentSeason)
    && ["logo", "wordmark"].includes(asset.type));
  return logo ? <img className="pf-logo" src={logo.path} alt="" /> : null;
}

export function Portrait({ driver, large }: { driver: Profile; large?: boolean }) {
  return <img className="pf-portrait" data-code={driver.code} loading={large ? "eager" : "lazy"} src={driver.portrait.path} alt={shortName(driver.driver_name)} />;
}

export function Stats({ items }: { items: [string, string | number][] }) {
  return <dl className="pf-stats">{items.map(([label, value]) =>
    <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>;
}

export function Timeline({ items }: { items: { year: number; event: string }[] }) {
  return <ol className="pf-timeline">{items.map(({ year, event }) =>
    <li key={year + event}><b>{year}</b><span>{event}</span></li>)}</ol>;
}

export function Sources({ links, images }: { links: [string, string][]; images: ProfileAsset[] }) {
  return <details className="pf-sources"><summary>Sources &amp; image credits</summary>
    {links.map(([label, url]) => <a key={url} href={url}>{label}</a>)}
    <p>Photographs are resized and cropped for display under the licences listed below. Archive portraits can show earlier team colours.
      Team names and trademarks belong to their respective owners.</p>
    <ul>{images.map((item) => <li key={item.path}><a href={item.url}>{item.entity.replace(/_/g, " ")} {item.season} · {item.author} · {item.type}</a> · <a href={item.licenseUrl}>{item.license}</a></li>)}</ul>
    <p>Flags by Twitter and other contributors · <a href="https://github.com/twitter/twemoji/tree/v14.0.2">Twemoji</a> · <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a></p>
  </details>;
}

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
