import { CalendarCheck2, ChevronRight, Flag, Search } from "lucide-react";
import { useMemo, useState } from "react";
import { PageHeader } from "../components/PageHeader";
import { calendar, completedRaces, formatDate, resultsByRound } from "../data/projectData";

export function CalendarPage() {
  const [query, setQuery] = useState("");
  const completed = new Set(completedRaces.map((race) => race.round));
  const races = useMemo(() => calendar.filter((race) => `${race.race_name} ${race.circuit_name} ${race.country}`.toLowerCase().includes(query.toLowerCase())), [query]);
  return <>
    <PageHeader eyebrow="V0.4 Jolpica data" title="Race calendar" description="The scheduled season calendar from the existing generated CSV snapshot." />
    <section className="panel table-panel"><div className="toolbar"><label className="search-field"><Search size={16} /><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search Grand Prix, circuit or country" /></label><span className="toolbar-status"><CalendarCheck2 size={15} /> {completed.size} completed</span></div><div className="calendar-list">{races.map((race) => <article key={race.round} className="calendar-row"><span className="round-number">{race.round.toString().padStart(2, "0")}</span><div><h2>{race.race_name}</h2><p>{race.circuit_name} · {race.locality}, {race.country}</p></div><time dateTime={race.date}>{formatDate(race.date)}</time><span className={completed.has(race.round) ? "race-status race-complete" : "race-status"}>{completed.has(race.round) ? "Completed" : "Scheduled"}</span><ChevronRight size={17} /></article>)}</div></section>
  </>;
}

export function ResultsPage({ selectedRound, onSelect }: { selectedRound?: number; onSelect: (round: number) => void }) {
  const race = completedRaces.find((entry) => entry.round === selectedRound) ?? completedRaces[completedRaces.length - 1];
  const round = race?.round ?? 0;
  const rows = resultsByRound[round] ?? [];
  return <>
    <PageHeader eyebrow="V0.4 Jolpica data" title="Race results" description="Completed-race summaries and classifications from the existing generated result files." actions={<select value={round} onChange={(event) => onSelect(Number(event.target.value))} aria-label="Choose race result">{completedRaces.map((entry) => <option key={entry.round} value={entry.round}>R{entry.round} · {entry.race_name}</option>)}</select>} />
    {race ? <><section className="race-page-hero"><img src="/images/rb19-inspired-concept.png" alt="Illustrative Formula 1 concept visual" /><div><p className="kicker">Round {race.round} · {formatDate(race.date)}</p><h2>{race.race_name}</h2><p>{race.circuit_name}</p><small>Illustrative concept visual, not a photograph of this Grand Prix.</small></div></section><section className="results-layout"><article className="panel result-hero"><p className="eyebrow">Race result</p><h2>{race.winner}</h2><p>Winner · {race.winning_team}</p><div className="winner-block"><Flag size={18} /><div><small>Classification details</small><strong>{race.laps} laps</strong><span>{race.total_finishers} classified finishers</span></div></div></article><article className="panel table-panel"><div className="panel-heading"><div><p className="eyebrow">Classification</p><h2>Finishing order</h2></div><span className="data-chip">Actual result</span></div><div className="table-scroll"><table><thead><tr><th>Pos.</th><th>Driver</th><th>Team</th><th>Grid</th><th>Laps</th><th>Points</th><th>Status / time</th></tr></thead><tbody>{rows.map((entry) => <tr key={`${entry.position}-${entry.driver_name}`}><td><span className="position-pill">P{entry.position}</span></td><td><strong>{entry.driver_name}</strong><small>#{entry.number}</small></td><td>{entry.team}</td><td>{entry.grid}</td><td>{entry.laps}</td><td className="numeric">{entry.points}</td><td>{entry.time || entry.status}</td></tr>)}</tbody></table></div>{rows.length === 0 ? <div className="empty-state">The selected completed-race summary exists, but no classification file was found in the snapshot.</div> : null}</article></section></> : <div className="empty-state">No completed race data is available in the current snapshot.</div>}
  </>;
}
