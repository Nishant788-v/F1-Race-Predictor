import { Fragment } from "react";
import { resultsUrl } from "../data/archive";
import { byDriver, leader, resultText } from "../data/comparison";
import type { Comparison, Direction } from "../data/comparison";
import { currentSeason } from "../data/projectData";
import { cutoff } from "../data/profiles";

export type Labels = string[];
type Value = number | null | undefined;
export type Metric = [string, Value[], Direction?, ("place" | "decimal" | "rate" | "signed")?, number[]?];

export function display(n: Value, format?: Metric[3]) {
  if (n == null || !Number.isFinite(n)) return "—";
  if (format === "rate") return (100*n).toFixed(1) + "%";
  if (format === "place") return "P" + n;
  if (format === "signed") return (n > 0 ? "+" : "") + n.toFixed(2);
  return format === "decimal" ? n.toFixed(2) : String(n);
}

export function Metrics({ labels, rows }: { labels: Labels; rows: Metric[] }) {
  return <div className="duel-metrics">
    <div className="duel-labels"><b>{labels[0]}</b><b>{labels[1]}</b></div>
    <dl>{rows.map(([name, values, direction, format, sizes]) => {
      const texts = values.map((v,i) => display(sizes && !sizes[i] ? null : v, format));
      const uneven = sizes && sizes[0] !== sizes[1];
      const win = uneven || texts[0] === texts[1] ? null : leader(values[0] ?? null, values[1] ?? null, direction);
      return <div className="duel-row" key={name}>
        <dt>{name}</dt>
        {texts.map((text,i) => <dd key={i} className={win === i ? "duel-better" : ""}>
          <span className="sr-only">{labels[i]} {win === i && "leads"}</span>{text}
          {uneven && <small>n={sizes[i]}</small>}
        </dd>)}
      </div>;
    })}</dl>
  </div>;
}

type Stats = Comparison["sides"][number]["stats"];
function performance(stats: Stats[]): Metric[] {
  const size = stats.map(s => s.count);
  const finishes = stats.map(s => s.classified);
  return [
    ["Races entered", size],
    ["Grand Prix points", stats.map(s => s.points), "higher", undefined, size],
    ["Wins", stats.map(s => s.wins), "higher", undefined, size],
    ["Podiums", stats.map(s => s.podiums), "higher", undefined, size],
    ["Average finish", stats.map(s => s.average), "lower", "decimal", finishes],
    ["Best finish", stats.map(s => s.best), "lower", "place", finishes],
  ];
}

export function Overview({ data, labels, season, circuit }: {
  data: Comparison; labels: Labels; season: string; circuit: boolean;
}) {
  const { sides, victories, eligible } = data;
  const stats = sides.map(s => s.stats);
  const recent = sides.map(s => s.recent);
  const starts = stats.map(s => s.starts);
  const standings = sides.map(s => byDriver.get(s.id)).map(p => p?.season === season && +p.round === cutoff ? p : undefined);
  return <>
    <p className="duel-note">A green tick marks the better value for equal samples. Different sample sizes (n) are shown. A dash means no eligible result.</p>
    <div className="duel-grid">
      <section><h2>{circuit ? "Circuit performance" : season === "all" ? "Archive performance" : "Season performance"}</h2>
        <Metrics labels={labels} rows={performance(stats)} />
        <p>Grand Prix classifications only. Finish metrics require a numeric result and a finished or lapped status.</p>
      </section>
      <section><h2>Recent form</h2>
        <Metrics labels={labels} rows={[
          ["Entries", recent.map(s => s.count)],
          ["Points per GP", recent.map(s => s.averagePoints), "higher", "decimal", recent.map(s => s.count)],
          ["Average finish", recent.map(s => s.average), "lower", "decimal", recent.map(s => s.classified)],
          ["Finish spread", recent.map(s => s.spread), "lower", "decimal", recent.map(s => s.classified)],
          ["Podiums", recent.map(s => s.podiums), "higher", undefined, recent.map(s => s.count)],
        ]} />
        <div className="duel-form">{recent.map((s,i) => <div key={i}><b>{labels[i]}</b>{s.rows.map(({ race, result }) =>
          <a key={race.id} href={resultsUrl(race)} title={race.season + " " + race.name}>{resultText(result)}</a>)}</div>)}</div>
        <p>Last five entries, oldest first. Lower spread means more consistent finishes (population SD, minimum two).</p>
      </section>
      <section><h2>Racecraft</h2>
        <Metrics labels={labels} rows={[
          ["Average grid", stats.map(s => s.grid), "lower", "decimal", stats.map(s => s.gridCount)],
          ["Places gained / race", stats.map(s => s.gain), "higher", "signed", stats.map(s => s.gainCount)],
          ["Top 10 finishes", stats.map(s => s.topTen), "higher", undefined, stats.map(s => s.count)],
          ["Head-to-head wins", victories.map(n => eligible ? n : null), "higher"],
        ]} />
        <p>Places gained equals grid minus finish for valid pairs. Head-to-head wins require both drivers to record a numeric finish.</p>
      </section>
      <section><h2>Reliability</h2>
        <Metrics labels={labels} rows={[
          ["Starts", starts], ["DNFs", stats.map(s => s.dnfs), "lower", undefined, starts],
          ["DNF rate", stats.map(s => s.dnfRate), "lower", "rate", starts],
          ["Finish rate", stats.map(s => s.finishRate), "higher", "rate", starts],
          ["Consecutive finishes", stats.map(s => s.streak), "higher", undefined, starts],
        ]} />
        <p>Rates and the current streak use starts in this selection. Lapped cars count as finishes. Disqualifications count as neither finishes nor DNFs.</p>
      </section>
      {!circuit && season === currentSeason && <section><h2>Official standings</h2>
        <Metrics labels={labels} rows={[
          ["Championship position", standings.map(s => s?.position), "lower", "place"],
          ["Championship points", standings.map(s => s?.points), "higher"],
          ["Grand Prix wins", standings.map(s => s?.wins), "higher"],
        ]} />
        <p>{season} after round {cutoff} · Includes sprints and championship adjustments. The Grand Prix archive has its own cutoff.</p>
      </section>}
    </div>
    {(circuit || season !== currentSeason) && <p className="duel-note">Official standings are available only for {currentSeason} after round {cutoff}, across all circuits.</p>}
  </>;
}

export function Career({ data, labels }: { data: Comparison; labels: Labels }) {
  const profiles = data.sides.map(s => byDriver.get(s.id));
  return <section><h2>Career records</h2>
    <p>Driver profiles through the 2026 finale. These lifetime totals are independent of the filters. A dash means no profile record.</p>
    <Metrics labels={labels} rows={[
      ["World titles", profiles.map(p => p?.bio.titles), "higher"], ["Starts", profiles.map(p => p?.bio.starts)],
      ["Grand Prix wins", profiles.map(p => p?.bio.wins)], ["Podiums", profiles.map(p => p?.bio.podiums)],
      ["Pole positions", profiles.map(p => p?.bio.poles)],
    ]} />
  </section>;
}

export function Results({ data, labels }: { data: Comparison; labels: Labels }) {
  return <section><h2>Shared races</h2>
    <p>Both drivers must appear in the classification. Only two numeric finishes (including lapped cars) qualify for a duel. Lower position wins. Ties award neither driver a win.</p>
    {!data.shared.length ? <p>No shared races in this selection.</p> :
      <table className="duel-results"><thead><tr><th>Grand Prix</th><th>{labels[0]}</th><th>{labels[1]}</th><th>Ahead</th></tr></thead>
        <tbody>{data.shared.slice().reverse().map(({race,left,right,eligible,winner}) => <tr key={race.id}>
          <th scope="row"><a href={resultsUrl(race)}><small>{race.season} · R{race.round}</small>{race.name.replace(" Grand Prix","")} ↗</a></th>
          {[left,right].map((r,i) => <td key={i} title={r.status}>{resultText(r)}</td>)}
          <td>{winner === null ? eligible ? "Tie" : "Excluded" : labels[winner]}</td>
        </tr>)}</tbody>
      </table>}
  </section>;
}

export function History({ data, labels, name, season }: { data: Comparison; labels: Labels; name: string; season: string }) {
  return <section><h2>{name}</h2>
    <p>All appearances from 2022 through {season}, including the selected season.</p>
    <Metrics labels={labels} rows={performance(data.sides.map(s => s.stats))} />
    <div className="duel-history">{data.series.map(({race,a,b}) => <Fragment key={race.id}>
      <span>{a ? resultText(a.result) : "—"}</span><a href={resultsUrl(race)}>{race.season} · R{race.round} ↗</a>
      <span>{b ? resultText(b.result) : "—"}</span>
    </Fragment>)}</div>
  </section>;
}
