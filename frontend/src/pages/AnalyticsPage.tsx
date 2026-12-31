import { useMemo, useRef, useState } from "react";
import { ArrowUpRight } from "lucide-react";
import { AnalyticsChart } from "../components/AnalyticsChart";
import { field, seasonsFor, type Group, type Participant } from "../data/analytics";
import { races, type Race } from "../data/archive";
import { archiveYears } from "../data/comparison";
import { currentSeason, driverStandings, updateMetadata } from "../data/projectData";
import { venues } from "../data/venues";
import "../styles/profiles.css";
import "../styles/insights.css";

const tracks = venues.filter(v => v.events.length).sort((a,b) => a.name.localeCompare(b.name));
const modes = { drivers: "Drivers", constructors: "Constructors", standings: "Standings snapshot" };
const decimal = (n: number | null) => n === null ? "—" : n.toFixed(2);
const rate = (n: number | null) => n === null ? "—" : (n * 100).toFixed(1) + "%";

function SeasonHistory({ events, group, focus, year, select }: {
  events: Race[]; group: Group; focus: Participant; year: string; select: (season: string) => void;
}) {
  const history = useMemo(() => seasonsFor(events,group,focus.id), [events,group,focus.id]);
  const max = Math.max(1,...history.map(s => s.average ?? 0));
  return <aside className="an-history">
    <div className="pf-label">Season by season</div>
    <h2>{focus.name}</h2>
    <p className="pf-muted">Points per GP · same circuit filter</p>
    {history.map(s => <button key={s.year} disabled={!s.gps} aria-pressed={year === s.year} onClick={() => select(s.year)}>
      <b>{s.year}</b><span><i style={{width:(s.average ?? 0) / max * 100 + "%"}} /></span>
      <strong>{decimal(s.average)}</strong>
      <small>{s.gps ? s.points + " pts · " + s.gps + (s.gps === 1 ? " race" : " races") : "No entries"}</small>
    </button>)}
  </aside>;
}

const columns = {
  points: "GP points", perRace: "Pts / GP", average: "Avg finish", spread: "Finish SD",
  finishRate: "Finish rate", dnfRate: "DNF rate", gain: "Avg gain",
};
type SortKey = keyof typeof columns;
function FieldTable({ ranking, focus, select, group }: {
  ranking: Participant[]; focus: Participant; select: (id: string) => void; group: Group;
}) {
  const [sort,setSort] = useState<SortKey>("points");
  const table = useRef<HTMLDivElement>(null);
  const keys = Object.keys(columns) as SortKey[];
  const orderedKeys = [sort, ...keys.filter(key => key !== sort)];
  const value = (p: Participant) => sort === "perRace" ? p.perRace : p.stats[sort];
  const direction = ["average","spread","dnfRate"].includes(sort) ? 1 : -1;
  const ordered = [...ranking].sort((a,b) => {
    const x = value(a), y = value(b);
    return x === null ? Number(y !== null) : y === null ? -1 : (x-y)*direction;
  });
  return <section className="pf-section">
    <div className="in-heading">
      <h2>Field performance</h2>
      <label>Sort by<select value={sort} onChange={e => {
        setSort(e.target.value as SortKey);
        table.current?.scrollTo(0,0);
      }}>
        {Object.entries(columns).map(([key,label]) => <option key={key} value={key}>{label}</option>)}
      </select></label>
    </div>
    <p className="pf-muted">Choose a name to focus the chart. {group === "constructors"
      ? "Points combine both cars per GP. Finish and reliability figures count each car separately."
      : "Points per GP include every entry."} Lower finish spread (SD) means more consistent results.</p>
    <div ref={table} className="in-scroll" tabIndex={0} role="region" aria-label="Field performance table">
      <table className="in-table">
        <thead><tr><th>{group === "drivers" ? "Driver" : "Constructor"}</th><th>GPs</th>
          {orderedKeys.map(key => <th key={key} aria-sort={sort === key ? direction === 1 ? "ascending" : "descending" : undefined}>{columns[key]}</th>)}
        </tr></thead>
        <tbody>{ordered.map(({ id,name,stats:s,gps,perRace }) => <tr key={id} data-selected={id === focus.id}>
          <th scope="row"><button aria-pressed={id === focus.id} onClick={() => select(id)}>{name}</button></th>
          <td>{gps}</td>
          {orderedKeys.map(key => <td key={key}>
            {key === "perRace" ? decimal(perRace) : key === "points" ? s.points :
              key === "finishRate" || key === "dnfRate" ? rate(s[key]) : decimal(s[key])}
            {(key === "average" || key === "spread") && <small>{s.classified} finishes</small>}
            {key === "finishRate" && <small>{s.starts} starts</small>}
            {key === "dnfRate" && <small>{s.dnfs} / {s.starts} starts</small>}
            {key === "gain" && <small>{s.gainCount} pairs</small>}
          </td>)}
        </tr>)}</tbody>
      </table>
    </div>
    <p className="pf-muted">Average finish and population SD use numeric finishes only. SD requires at least two.
      Average gain is grid minus finish for valid pairs. Rates exclude non-starters. Lapped cars count as finishes.
      Disqualifications count as neither finishes nor DNFs. A dash means insufficient data.</p>
  </section>;
}

function Snapshot() {
  const top = driverStandings.slice(0,10);
  const max = Math.max(1,...top.map(d => d.points));
  return <section className="an-snapshot">
    <h2>Championship points</h2>
    <p className="pf-muted">{currentSeason} · Round {updateMetadata.round} · Official top ten, including sprint points and adjustments.</p>
    {top.map(d => <a key={d.code} href={"#/drivers/"+d.number}>
      <span>{d.driver_name}</span><i style={{width:d.points/max*100+"%"}}/><b>{d.points}</b>
    </a>)}
    <a className="in-link" href="#/driver-standings">Full standings <ArrowUpRight size={17}/></a>
  </section>;
}

export default function AnalyticsPage() {
  const focusSelect = useRef<HTMLSelectElement>(null);
  const [mode,setMode] = useState<keyof typeof modes>("drivers");
  const [season,setSeason] = useState(currentSeason);
  const [circuit,setCircuit] = useState("all");
  const [chosen,setChosen] = useState({drivers:"", constructors:""});
  const group = mode === "constructors" ? mode : "drivers";
  const scope = useMemo(() => races.filter(r => circuit === "all" || r.circuitId === circuit),[circuit]);
  const events = useMemo(() => scope.filter(r => season === "all" || r.season === season),[scope,season]);
  const ranking = useMemo(() => field(events,group),[events,group]);
  const focus = ranking.find(r => r.id === chosen[group]) ?? ranking[0];
  const choose = (id: string) => setChosen({...chosen,[group]:id});
  return <article className="pp-wrap pf-page insights">
    <div className="pf-label">PodiumPredict · Performance</div>
    <header className="in-heading">
      <h1>Analytics</h1>
      <a className="in-link" href="#/data-management">Data management <ArrowUpRight size={18}/></a>
    </header>
    <div className="pf-switch in-modes" role="group" aria-label="Analytics view">
      {(Object.keys(modes) as (keyof typeof modes)[]).map(key =>
        <button key={key} aria-pressed={mode === key} onClick={() => setMode(key)}>{modes[key]}</button>)}
    </div>
    {mode === "standings" ? <Snapshot/> : <>
      <div className="an-filters">
        <label>Season<select value={season} onChange={e => setSeason(e.target.value)}>
          {archiveYears.map(y => <option key={y}>{y}</option>)}<option value="all">All seasons</option>
        </select></label>
        <label>Circuit<select value={circuit} onChange={e => setCircuit(e.target.value)}>
          <option value="all">All circuits</option>{tracks.map(v => <option key={v.key} value={v.key}>{v.name}</option>)}
        </select></label>
        {focus && <label>Focus<select ref={focusSelect} value={focus.id} onChange={e => choose(e.target.value)}>
          {[...ranking].sort((a,b) => a.name.localeCompare(b.name)).map(r => <option key={r.id} value={r.id}>{r.name}</option>)}
        </select></label>}
      </div>
      {focus && chosen[group] && chosen[group] !== focus.id && <p role="status" className="ds-note">
        The previous selection has no entries here. Showing {focus.name}, the GP points leader for these filters.
      </p>}
      {!focus ? <div role="status"><p>No archived Grand Prix at this circuit in {season}.</p>
        <button className="in-link" onClick={() => setSeason("all")}>Show all seasons</button></div> : <>
        <div className="an-split">
          <div>
            <div className="pf-label" role="status">GP archive · {events.length} {events.length === 1 ? "race" : "races"} · {ranking.length} {group}</div>
            <AnalyticsChart events={events} ranking={ranking} focus={focus} group={group}/>
          </div>
          <SeasonHistory events={scope} group={group} focus={focus} year={season} select={y => {choose(focus.id);setSeason(y);}}/>
        </div>
        <FieldTable ranking={ranking} group={group} focus={focus} select={id => {
          choose(id);
          focusSelect.current?.focus({preventScroll:true});
          focusSelect.current?.scrollIntoView();
        }}/>
      </>}
    </>}
  </article>;
}
