import { ArrowUpRight } from "lucide-react";
import { currentSeason } from "../data/projectData";
import { venues } from "../data/venues";
import { countries, Location, normal, Track, useFilters, VenueCredits } from "../components/VenueElements";

const all = { search: "", country: "", type: "", order: "calendar" };
export function CircuitsPage() {
  const [f, update] = useFilters("circuitFilters", all);
  const items = venues.filter((v) => (!f.country || v.country === f.country)
    && (!f.type || f.type === v.circuitType)
    && normal([v.name, v.location, v.country, v.key, v.grandPrix, ...v.events.map((r) => r.name)].join(" ")).includes(normal(f.search)))
    .sort((a,b) => {
      switch (f.order) {
        case "name": return a.name.localeCompare(b.name);
        case "long": return b.length - a.length;
        case "short": return a.length - b.length;
        case "turns": return (b.turns ?? 0) - (a.turns ?? 0);
        case "first": return a.first_grand_prix - b.first_grand_prix;
        default: return (a.round ?? Infinity) - (b.round ?? Infinity) || a.id - b.id;
      }
    });
  return <div className="pp-wrap pf-page vn-page">
    <div className="pf-label">Grand Prix venues &nbsp; / &nbsp; 2022–{currentSeason}</div>
    <h1>Circuits</h1>
    <div className="pf-tools">
      <input aria-label="Search circuits" type="search" placeholder="Search circuit, race or location" value={f.search} onChange={(e) => update({ search: e.target.value })} />
      <select aria-label="Country" value={f.country} onChange={(e) => update({ country: e.target.value })}>
        <option value="">All countries</option>{countries.map((c) => <option key={c}>{c}</option>)}
      </select>
      <select aria-label="Circuit type" value={f.type} onChange={(e) => update({ type: e.target.value })}>
        <option value="">All types</option>{["Permanent","Street","Hybrid"].map((type) => <option key={type}>{type}</option>)}
      </select>
      <select aria-label="Sort circuits" value={f.order} onChange={(e) => update({ order: e.target.value })}>
        <option value="calendar">Calendar order</option><option value="name">Name A–Z</option>
        <option value="long">Longest first</option><option value="short">Shortest first</option>
        <option value="turns">Most turns</option><option value="first">First Grand Prix</option>
      </select>
    </div>
    <div className="pf-count"><span role="status">{items.length} of {venues.length} circuits</span>
      <button onClick={() => update(all)}>Clear filters</button></div>
    <div className="vn-grid">
      {items.map((v) => <a className="vn-card" key={v.key} href={`#/circuits/${v.id}`}>
        <div className="vn-board">
          <div><span>{v.round ? `R${String(v.round).padStart(2,"0")} · ${currentSeason}` : "Archive"}</span>{v.circuitType}</div>
          <Track venue={v} />
          <Location venue={v} />
        </div>
        <div className="vn-caption">{v.grandPrix}<ArrowUpRight size={20} aria-hidden="true" /></div>
        <h2>{v.name}</h2>
        <div className="vn-spec">{v.length.toFixed(3)} km <span>{v.turns} turns</span> {v.number_of_laps} laps</div>
        {v.lapRecord && <div className="vn-record">Lap record <b>{v.lapRecord.time}</b></div>}
      </a>)}
    </div>
    <VenueCredits list={items} />
  </div>;
}
