import { CalendarCheck2, ChevronRight, Search } from "lucide-react";
import { useMemo, useState } from "react";
import { PageHeader } from "../components/PageHeader";
import { calendar, completedRaces, formatDate } from "../data/projectData";

export function CalendarPage() {
  const [query, setQuery] = useState("");
  const completed = new Set(completedRaces.map((race) => race.round));
  const races = useMemo(() => calendar.filter((race) => `${race.race_name} ${race.circuit_name} ${race.country}`.toLowerCase().includes(query.toLowerCase())), [query]);
  return <>
    <PageHeader eyebrow="V0.4 Jolpica data" title="Race calendar" description="The scheduled season calendar from the existing generated CSV snapshot." />
    <section className="panel table-panel"><div className="toolbar"><label className="search-field"><Search size={16} /><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search Grand Prix, circuit or country" /></label><span className="toolbar-status"><CalendarCheck2 size={15} /> {completed.size} completed</span></div><div className="calendar-list">{races.map((race) => <article key={race.round} className="calendar-row"><span className="round-number">{race.round.toString().padStart(2, "0")}</span><div><h2>{race.race_name}</h2><p>{race.circuit_name} · {race.locality}, {race.country}</p></div><time dateTime={race.date}>{formatDate(race.date)}</time><span className={completed.has(race.round) ? "race-status race-complete" : "race-status"}>{completed.has(race.round) ? "Completed" : "Scheduled"}</span><ChevronRight size={17} /></article>)}</div></section>
  </>;
}
