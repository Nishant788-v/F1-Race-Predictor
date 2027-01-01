import { ArrowRight, LayoutGrid, List } from "lucide-react";
import { countries, Location, normal, Photo, Track, useFilters, VenueCredits } from "../components/VenueElements";
import { eventStatus, resultsUrl, schedule, seasons } from "../data/archive";
import { currentSeason, formatDate } from "../data/projectData";
import { venueIndex } from "../data/venues";

export function CalendarPage({ season = currentSeason }: { season?: string }) {
  const initial = { search: "", country: "", completed: false, newest: false, list: false };
  const [f, update] = useFilters("seasonFilters", initial);
  const races = schedule(season);
  const shown = races.filter((race) => {
    const v = venueIndex.get(race.circuitId)!;
    return (!f.country || f.country === v.country) && (!f.completed || race.result)
      && normal([race.name, v.name, v.location, v.country].join(" ")).includes(normal(f.search));
  });
  if (f.newest) shown.reverse();
  if (!seasons.includes(season)) return <div className="pp-wrap pf-page"><h1>Season unavailable</h1><a href="#/calendar">Return to calendar</a></div>;
  return <div className="pp-wrap pf-page vn-page">
    <div className="pf-label">{season} &nbsp; / &nbsp; {races.length} Grands Prix</div>
    <h1>Race calendar</h1>
    <div className="pf-tools">
      <select value={season} aria-label="Calendar season" onChange={(e) => { location.hash = "#/calendar/" + e.target.value; }}>
        {seasons.map((year) => <option key={year}>{year}</option>)}
      </select>
      <input type="search" aria-label="Search calendar" value={f.search} placeholder="Search race, circuit or country" onChange={(e) => update({ search: e.target.value })} />
      <select aria-label="Country" value={f.country} onChange={(e) => update({ country: e.target.value })}>
        <option value="">All countries</option>{countries
          .map((country) => <option key={country}>{country}</option>)}
      </select>
      <select aria-label="Calendar order" value={String(f.newest)} onChange={(e) => update({ newest: e.target.value === "true" })}>
        <option value="false">Earliest first</option><option value="true">Latest first</option>
      </select>
      <label><input type="checkbox" checked={f.completed} onChange={(e) => update({ completed: e.target.checked })} /> Completed only</label>
    </div>
    <div className="pf-count">
      <span role="status">{shown.length} of {races.length} races</span>
      <button onClick={() => update({ ...initial, list: f.list })}>Clear filters</button>
      <div className="pf-switch">
        <button aria-pressed={!f.list} onClick={() => update({ list: false })}><LayoutGrid size={16} /> Grid</button>
        <button aria-pressed={f.list} onClick={() => update({ list: true })}><List size={16} /> List</button>
      </div>
    </div>
    <div className={f.list ? "vn-list" : "vn-grid"}>
      {shown.map((race) => {
        const v = venueIndex.get(race.circuitId)!;
        const winner = race.result?.classification.podium.find((row) => row.position === 1);
        return <article className="vn-event" key={race.id} data-event={race.id}>
          <a href={`#/circuits/${v.id}/${season}`} className="vn-picture" aria-label={v.name + " profile"}>
            {!f.list && <Photo venue={v} small />}
            <Track venue={v} season={race.season} />
          </a>
          <div className="vn-event-text">
            <div className="vn-caption">R{String(race.round).padStart(2,"0")} &nbsp; / &nbsp; {formatDate(race.date)}</div>
            <h2>{race.name}</h2>
            <Location venue={v} />
            <a className="vn-route" href={`#/circuits/${v.id}/${season}`}>{v.name}</a>
          </div>
          <div className="vn-outcome">
            <span>{eventStatus(!!race.result, race.date)}{winner && ` · ${winner.driver_name}`}</span>
            <div>{race.result && <a href={resultsUrl(race)}>Results <ArrowRight size={15} /></a>}
              <a href={`#/circuits/${v.id}/${season}/history`}>Circuit history</a></div>
          </div>
        </article>;
      })}
    </div>
    <VenueCredits list={shown.map((r) => venueIndex.get(r.circuitId)!)} season={season} />
  </div>;
}
