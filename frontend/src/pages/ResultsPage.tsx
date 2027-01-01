import { InsidePaddock } from "../components/Paddock";
import { useState } from "react";
import type { CSSProperties } from "react";
import { ArrowLeft, ArrowRight } from "lucide-react";
import { currentSeason, updateMetadata } from "../data/projectData";
import { pitLaneReport } from "../data/gridReports";
import { eventKey, gapSeconds, gridDifferences, races, raceSubjects, raceIndex, resultsUrl, seasons } from "../data/archive";
import type { Race, Result } from "../data/archive";
import { profileAssets, profiles } from "../data/profiles";
import { venueIndex } from "../data/venues";
import { dateLabel, shortName } from "../data/homepage";
import { Fact, metric, RowDetails, TeamLink, teamStyle } from "../components/Competition";
import { Flag, Logo, Sources } from "../components/ProfileElements";
import { Location, Photo, Track, VenueCredits } from "../components/VenueElements";

const signed = (n: number) => n > 0 ? "+" + n : String(n);
const profileById = new Map<string, typeof profiles[number]>(profiles.map((p) => [p.id, p]));
const historicalColours: Record<string, string> = { "Alfa Romeo": "#c92b4d", AlphaTauri: "#718eb4", Sauber: "#42c75b" };
const colour = (team: string) => historicalColours[team]
  ? { "--team": historicalColours[team] } as CSSProperties : teamStyle(team);

function Podium({ race }: { race: Race }) {
  return <ol className="vn-podium" aria-label="Race podium">
    {race.classification.podium.map((row) => {
      const p = profileById.get(row.driverId);
      return <li key={row.driverId} style={colour(row.team)}>
        {p && <img className="vn-driver" alt="" src={p.portrait.path} data-code={p.code} />}
        <b className="vn-place">0{row.position}</b>
        <div>
          {p && <Flag nationality={p.nationality} />}
          <h2>{p ? <a href={`#/drivers/${p.number}`}>{shortName(row.driver_name)}</a> : row.driver_name}</h2>
          <div className="vn-badge"><TeamLink team={row.team} />
            {race.season === currentSeason && <Logo team={row.teamId} />}</div>
          <p>#{row.number} &nbsp; / &nbsp; Grid {row.gridSlot ? "P" + row.gridSlot : "—"}</p>
          <div className="vn-time"><b>{row.time || "—"}</b><b>{row.points} pts</b></div>
        </div>
      </li>;
    })}
  </ol>;
}

function Movement({ rows }: { rows: Result[] }) {
  if (!rows.length) return <>—</>;
  return <>{signed(rows[0].change!)}<small>{rows.map((row) => shortName(row.driver_name)).join(", ")}</small></>;
}

function RaceInsights({ race }: { race: Race["classification"] }) {
  return <section className="cp-insights" aria-label="Race insights">
    <dl>
      <Fact label="Winning margin">{race.margin ?? "—"}</Fact>
      <Fact label="Most gained"><Movement rows={race.gainers} /></Fact>
      <Fact label="Most lost"><Movement rows={race.losers} /></Fact>
      <Fact label="Top team points">{race.leaders[0]?.points ?? "—"}
        <small>{race.leaders.map(({ team }) => team).join(", ")}</small>
      </Fact>
      <Fact label="Finishers">{race.finishes}<small>Including lapped</small></Fact>
      <Fact label="Retirements">{race.retirements}</Fact>
    </dl>
  </section>;
}

const charts = [
  ["Grid vs finish", "Starting grid (hollow) and finish (solid). P1 is on the left. Only classified finishes with a valid grid slot are included."],
  ["Places gained / lost", "Net positions gained to the right, lost to the left. This includes strategy and retirements, not just overtakes."],
  ["Team points", "Grand Prix points from all drivers who represented each constructor. Sprint points are excluded."],
  ["Gap to winner", "Seconds behind the winner for finishers on the same lap with a recorded gap."],
];

function RaceChart({ race }: { race: Race["classification"] }) {
  const [view, change] = useState(0);
  const bars = view === 2 ? race.teams.map(({team,points}) => ({
    name: team, team, value: points, label: points + " pts", grid: null as number | null,
  })) : race.rows.flatMap((r) => {
    const value = view === 3 ? gapSeconds(r) : view === 1 ? r.change : r.change === null ? null : r.position;
    if (value === null) return [];
    const label = view === 3 ? value.toFixed(3) + " s" : view === 1 ? signed(value) : `P${r.gridSlot} → P${r.position}`;
    return [{ name: r.driver_name, team: r.team, value, label, grid: view === 0 ? r.gridSlot : null }];
  });
  const max = Math.max(1, ...bars.map((b) => Math.abs(b.value)));
  const step = 100 / Math.max(1, race.rows.length-1);
  return <section className="pf-section vn-chart">
    <h2>Race performance</h2>
    <div className="pf-switch" role="group" aria-label="Chart view">
      {charts.map(([label],i) => <button key={label} aria-pressed={i === view} onClick={() => change(i)}>{label}</button>)}
    </div>
    <p className="pf-muted">{charts[view][1]}</p>
    <ol aria-label={charts[view][0]} className={view === 1 ? "vn-diverging" : ""}>
      {bars.map(({ name, team, value, label, grid }) => {
        const width = grid === null ? Math.abs(value) / max * (view === 1 ? 50 : 100) : Math.abs(grid-value)*step;
        const left = grid === null ? (view === 1 ? 50 - (value < 0 ? width : 0) : 0) : (Math.min(grid,value)-1)*step;
        return <li key={name} style={colour(team)} tabIndex={0} aria-label={`${name} · ${team} · ${label}`}>
          <span>{name}</span>
          <span className="vn-bar" aria-hidden="true">
            <i style={{ left: left+"%", width: width+"%" }} />
            {grid !== null && <><em style={{ left: (grid-1)*step+"%" }} /><em style={{ left: (value-1)*step+"%" }} /></>}
          </span>
          <b>{label}</b>
          <small role="tooltip">{team} · {label}</small>
        </li>;
      })}
    </ol>
    {!bars.length && <p>No comparable finishes in this race.</p>}
  </section>;
}
function RaceRow({ row }: { row: Result }) {
  const p = profileById.get(row.driverId);
  const grid = row.state === "DNS" ? "—" : metric(row.gridSlot);
  const change = <span className={row.change === null || row.change === 0 ? "" : row.change > 0 ? "cp-up" : "cp-down"}>
    {row.change === null ? "—" : signed(row.change)}
  </span>;
  const state = <span className="cp-state" data-state={row.state} title={row.status}>{row.state}</span>;
  const time = row.finished && row.time ? row.time : "—";
  return <tr data-position={row.position} data-driver-id={row.driverId} data-team-id={row.teamId}>
    <td>{metric(row.position)}</td>
    <th scope="row">
      {p ? <a className="cp-driver" href={`#/drivers/${p.number}`}>
        <img src={p.portrait.path} loading="lazy" alt="" data-driver={p.code} />{shortName(row.driver_name)}
      </a> : row.driver_name}
      <span className="cp-mobile-team"><TeamLink team={row.team} /></span>
    </th>
    <td className="cp-desktop"><TeamLink team={row.team} /></td>
    <td className="cp-desktop cp-num">{grid}</td>
    <td className="cp-desktop cp-num">{change}</td>
    <td className="cp-desktop cp-num">{metric(row.laps)}</td>
    <td className="cp-desktop cp-num">{time}</td>
    <td className="cp-desktop">{state}</td>
    <td className="cp-score">{metric(row.points)}</td>
    <td className="cp-detail-cell"><RowDetails name={row.driver_name}>
      <Fact label="Grid">{grid}</Fact><Fact label="Change">{change}</Fact>
      <Fact label="Laps">{metric(row.laps)}</Fact><Fact label="Time / gap">{time}</Fact>
      <Fact label="Status">{row.status}</Fact>
    </RowDetails></td>
  </tr>;
}


export function ResultsPage({ selectedRound, season = currentSeason }: { selectedRound?: number; season?: string }) {
  const options = races.filter((r) => r.season === season);
  const event = selectedRound === undefined ? options[options.length - 1] : raceIndex.get(eventKey(season, selectedRound));
  if (!event) return <div className="pp-wrap cp-page">
    <h1>Race unavailable</h1><a className="cp-clear" href="#/results">See latest results</a>
  </div>;
  const { classification } = event;
  const v = venueIndex.get(event.circuitId)!;
  const index = races.indexOf(event);
  const go = (r: Race) => { location.hash = resultsUrl(r); };
  const subjects = raceSubjects(event);
  const images = profileAssets.filter((asset) => subjects.driverIds.has(asset.entity) ||
    (season === currentSeason && subjects.constructorIds.has(asset.entity)));

  return <div className="pp-wrap cp-page pf-page vn-page vn-results" data-event={event.id}>
    <div className="cp-selector">
      <div className="cp-eyeline">Race results</div>
      <div>
        <button disabled={!index} aria-label="Previous race" onClick={() => go(races[index-1])}><ArrowLeft size={20} /></button>
        <select aria-label="Result season" value={season} onChange={(e) => {
          const year = races.filter((r) => r.season === e.target.value);
          go(year.find((r) => r.circuitId === event.circuitId) ?? year[0]);
        }}>
          {seasons.filter((y) => races.some((r) => r.season === y)).map((y) => <option key={y}>{y}</option>)}
        </select>
        <select aria-label="Choose race result" value={event.round} onChange={(e) => go(raceIndex.get(eventKey(season, +e.target.value))!)}>
          {options.map((r) => <option key={r.id} value={r.round}>R{r.round} · {r.name.replace(" Grand Prix","")}</option>)}
        </select>
        <button disabled={index === races.length-1} aria-label="Next race" onClick={() => go(races[index+1])}><ArrowRight size={20} /></button>
      </div>
    </div>
    <header className="vn-hero" aria-live="polite">
      <Photo venue={v} />
      <div>
        <Location venue={v} />
        <h1>{event.name}</h1>
        <p>Round {event.round} · {dateLabel(event.date)} · {event.laps} laps</p>
        <a className="vn-cross" href={`#/circuits/${v.id}/${season}`}>{v.name} ↗</a>
      </div>
      <Track venue={v} season={season} />
    </header>
    <p className="pf-muted">Recorded Grand Prix results · {season}. Championship standings cover {currentSeason} through round {updateMetadata.round}.</p>
    {gridDifferences(event).map((entry) => {
      const report = pitLaneReport(season, event.round, entry.driverId);
      return <p key={entry.driverId} className="vn-discrepancy">
        {entry.name} · The archive lists grid {entry.archive}, while the season profile lists {entry.snapshot}.
        {report && <> The <a href={report}>race report</a> confirms a pit-lane start.</>}
        {" "}Only valid archive slots count towards position changes.
      </p>;
    })}
    <Podium race={event} />
    <RaceInsights race={classification} />
    <RaceChart key={event.id} race={classification} />
    <section className="cp-classification">
        {classification.rows.some((r) => r.finished && !/^\d+$/.test(r.positionText)) &&
          <p className="pf-muted">A lapped entry has no numeric classification. Its recorded order is shown, but it has no position change.</p>}
        <h2>Race classification</h2>
        <p className="cp-note">Change is grid minus finishing position for finishers with a valid grid and numeric classification. A dash means unavailable or ineligible.</p>
        <table className="cp-table cp-order" aria-label={event.name + " classification"}>
          <thead><tr>
            <th>Pos</th><th>Driver</th><th className="cp-desktop">Team</th>
            {["Grid", "Change", "Laps", "Time / gap"].map((text) => <th key={text} className="cp-desktop cp-num">{text}</th>)}
            <th className="cp-desktop">Status</th><th className="cp-num">Pts</th>
            <th className="cp-detail-cell" aria-label="Details" />
          </tr></thead>
          <tbody key={event.id}>{classification.rows.map((row) => <RaceRow key={row.driverId} row={row} />)}</tbody>
        </table>
        <p className="cp-note">A zero grid does not confirm a pit-lane start. A lapped driver may still have a recorded time gap.
          Links open current profiles. Names, numbers and teams in this table follow the selected race.</p>
      </section>
    <InsidePaddock subject={{ event: event.id }} />
    <VenueCredits list={[v]} season={season} />
    <Sources links={[]} images={images} />
  </div>;
}
