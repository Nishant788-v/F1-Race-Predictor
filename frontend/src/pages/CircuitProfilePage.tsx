import { InsidePaddock } from "../components/Paddock";
import { useEffect, useRef, useState } from "react";
import { ArrowLeft, ArrowRight } from "lucide-react";
import { Stats } from "../components/ProfileElements";
import { Location, Photo, Track, TrackViewer, VenueCredits } from "../components/VenueElements";
import { drivers, performanceAt, resultsUrl } from "../data/archive";
import type { Race } from "../data/archive";
import { venues } from "../data/venues";
import { formatDate } from "../data/projectData";

import { NotFoundProfile } from "./ProfilePages";
import { circuitPrior } from "../data/comparisonFeatures";
import type { AppRoute } from "../types";

const decimal = (n: number | null) => n === null ? "—" : n.toFixed(2);
const rate = (n: number | null) => n === null ? "—" : (100 * n).toFixed(1) + "%";
const signed = (n: number | null) => (n && n > 0 ? "+" : "") + decimal(n);

function DriverComparison({ events }: { events: Race[] }) {
  const latest = events[events.length - 1].classification;
  const [a, setA] = useState(latest.rows[0].driverId);
  const [b, setB] = useState(latest.rows[1].driverId);
  const options = [...drivers].sort((x,y) => x[1].localeCompare(y[1]));
  const cells = [a,b].map((key) => {
    const d = performanceAt(events, key);
    return { key, stats: [
      ["Appearances", d.count, null], ["Wins", d.count ? d.wins : "—", d.count],
      ["Podiums", d.count ? d.podiums : "—", d.count], ["Mean result", decimal(d.finish), d.count],
      ["GP points per race", decimal(d.points), d.count], ["Best finish", d.best ? "P" + d.best : "—", d.finishCount],
      ["Average grid", decimal(d.grid), d.gridCount], ["Net places", signed(d.gain), d.gainCount],
      ["Retirement rate", rate(d.retirement), d.starts],
    ] as [string, string | number, number | null][] };
  });
  return <section className="pf-section vn-compare">
    <div className="pf-label">Circuit history · {events[0].season}{events.length > 1 && "–" + events[events.length - 1].season}</div>
    <h2>Compare drivers</h2>
    <div className="pf-tools">
      {cells.map(({ key }, i) => <select key={i} aria-label={i ? "Second driver" : "First driver"} value={key}
        onChange={(e) => (i ? setB : setA)(e.target.value)}>
        {options.map(([id,name]) => <option key={id} value={id} disabled={id === (i ? a : b)}>{name}</option>)}
      </select>)}
    </div>
    <div className="vn-metrics" aria-live="polite">
      {cells[0].stats.map(([label], i) => <div key={label}>
        <span>{label}</span>
        {cells.map(({ key, stats }) => <b key={key}>{stats[i][1]}
          {stats[i][2] !== null && <small>n = {stats[i][2]}</small>}</b>)}
      </div>)}
    </div>
    <p className="pf-muted">Each n counts observations. Mean result includes every recorded position, even retirements.
      Best finish requires a finish or lapped result. Net places compares a valid grid slot with a classified finish.
      Retirement rates exclude non-starters. A dash means no eligible observations.</p>
  </section>;
}

function CircuitLeaders({ events }: { events: Race[] }) {
  const [teams, setTeams] = useState(false);
  const entries = events.flatMap((race) => race.classification.rows);
  const names = new Map(entries.map((r) => teams ? [r.teamId, r.team] as const : [r.driverId, r.driver_name] as const));
  const ranked = Array.from(names, ([id, name]) => ({ id, name, ...performanceAt(events,id,teams) }))
    .sort((a,b) => b.wins-a.wins || b.podiums-a.podiums || (b.points ?? 0)-(a.points ?? 0));
  return <section className="pf-section">
    <h2>Performance at this circuit</h2>
    <div className="pf-switch">
      <button aria-pressed={!teams} onClick={() => setTeams(false)}>Drivers</button>
      <button aria-pressed={teams} onClick={() => setTeams(true)}>Constructors</button>
    </div>
    <p className="pf-muted">{events.length} recorded {events.length === 1 ? "Grand Prix" : "Grands Prix"} · Includes all seasons shown above.
      {teams ? " Each race has equal weight. Points are team totals and podiums count both cars." : " Ordered by wins, podiums, then points per race."}</p>
    <div className="vn-rank">
      <div aria-hidden="true">{[teams ? "Team" : "Driver","GP","Wins","Podiums","Mean result","Points / GP","Net places","DNF rate"].map((label) => <b key={label}>{label}</b>)}</div>
      {ranked.map((r) => <div key={r.id}>
        <strong>{r.name}</strong>
        {[r.count,r.wins,r.podiums,decimal(r.finish),decimal(r.points),signed(r.gain),rate(r.retirement)].map((value,i) =>
          <span key={i}><small>{["GP","Wins","Podiums","Mean result","Points / GP","Net places","DNF rate"][i]}</small>{value}</span>)}
      </div>)}
    </div>
  </section>;
}

function RaceHistory({ event }: { event: Race }) {
  const [selected, change] = useState(event.classification.rows[0].driverId);
  const row = event.classification.rows.find((item) => item.driverId === selected)!;
  const p = circuitPrior(event, row);
  return <section className="pf-section">
    <div className="pf-label">Before round {event.round} · {event.season}</div><h2>Form before this race</h2>
    <div className="pf-tools"><select aria-label="Pre-race driver" value={selected} onChange={(e) => change(e.target.value)}>
      {event.classification.rows.map((entry) => <option key={entry.driverId} value={entry.driverId}>{entry.driver_name} · {entry.team}</option>)}
    </select></div>
    <p className="pf-muted">{p.count ? `${p.count} previous ${p.count === 1 ? "appearance" : "appearances"} at this circuit since 2022.` : "No previous appearance at this circuit in the archive."}
      {" "}The selected race and later results are excluded. Missing history stays blank (—).</p>
    <Stats items={[["Mean result", decimal(p.finish)], ["Points per GP", decimal(p.points)], ["Wins", p.wins ?? "—"],
      ["Podiums",p.podiums ?? "—"], ["Net places", signed(p.gain)], [`Team points / GP · n = ${p.teamCount}`, decimal(p.teamPoints)]]} />
  </section>;
}

export function CircuitProfilePage({ circuitId, season, showHistory, onNavigateRoute }: {
  circuitId: number; season?: string; showHistory?: boolean; onNavigateRoute: (route: AppRoute) => void;
}) {
  const historyHeading = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    if (showHistory) {
      historyHeading.current?.focus({ preventScroll: true });
      historyHeading.current?.scrollIntoView();
    }
  }, [showHistory, circuitId, season]);
  const v = venues.find((item) => item.id === circuitId);
  if (!v) return <NotFoundProfile label="Circuit" onNavigateRoute={onNavigateRoute} />;
  const event = season ? v.events.find((r) => r.season === season) : v.latest;
  if (!event) return <div className="pp-wrap pf-page"><h1>No recorded race</h1><a href={`#/circuits/${v.id}`}>View {v.name}</a></div>;
  const ordered = [...v.events].reverse();
  return <article className="pp-wrap pf-page vn-page" data-circuit={v.key} data-event={event.id}>
    <a className="pf-back" href="#/circuits"><ArrowLeft size={18} /> All circuits</a>
    <header className="vn-hero">
      <Photo venue={v} />
      <div>
        <Location venue={v} />
        <h1>{v.name}</h1>
        <p>{event.name} · {formatDate(event.date)}</p>
        <a className="pf-action" href={resultsUrl(event)}>{event.season} race results <ArrowRight size={18} /></a>
      </div>
      <Track venue={v} season={event.season} />
    </header>
    <section className="vn-layout pf-section">
      <div><div className="pf-label">{v.circuitType} circuit</div><h2>On the lap</h2><p>{v.about}</p>
        <div className="pf-tools">
          <label>Race year <select value={event.season} aria-label="Circuit season" onChange={(e) => { location.hash = `#/circuits/${v.id}/${e.target.value}`; }}>
            {ordered.map((r) => <option key={r.id}>{r.season}</option>)}
          </select></label>
        </div>
        <p className="pf-muted">{event.season} layout · {v.direction}. Tap to zoom, then scroll to pan. Open the corner guide for turn numbers and the start/finish line where marked. Its orientation may differ.</p>
      </div>
      <TrackViewer key={event.id} venue={v} season={event.season} />
    </section>
    <section className="pf-section">
      <div className="pf-label">{v.latest.season} configuration</div><h2>Track specifications</h2>
      <Stats items={[["Lap length", v.length.toFixed(3) + " km"], ["Turns", v.turns ?? "—"], ["Race laps", v.number_of_laps],
        ["Race distance", v.distance.toFixed(3) + " km"], ["First Grand Prix", v.first_grand_prix], ["Race lap record", v.lapRecord?.time ?? "—"]]} />
      {v.lapRecord && <p className="pf-muted">Record holder · {v.lapRecord.driver}, {v.lapRecord.year}. Figures refer to the latest listed configuration.</p>}
    </section>
    <section className="pf-section">
      <div className="pf-label">Race archive · 2022–2026</div><h2 ref={historyHeading} tabIndex={-1} style={{ scrollMarginTop: 140 }}>Grand Prix podiums</h2>
      {ordered.map((r) => <a className="vn-history" href={resultsUrl(r)} key={r.id}>
        <b>{r.season}</b>
        {r.classification.podium.map((row) => <span key={row.driverId}><strong>P{row.position}</strong> {row.driver_name}<small>{row.team}</small></span>)}
        <ArrowRight size={18} aria-label="View classification" />
      </a>)}
    </section>
    <DriverComparison events={v.events} />
    <RaceHistory key={event.id} event={event} />
    <CircuitLeaders events={v.events} />
    <InsidePaddock subject={{ circuit: v.key }} />
    <VenueCredits list={[v]} season={event.season} />
  </article>;
}
