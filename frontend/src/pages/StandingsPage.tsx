import { useState } from "react";
import { ArrowDown, ArrowUp, Search } from "lucide-react";
import { championshipGaps } from "../data/competition";
import { currentConstructors, driverStandings, currentSeason, updateMetadata } from "../data/projectData";
import { shortName } from "../data/homepage";
import {
  constructorFor, deficitLabel, DriverLink, Fact, MediaCredits, Portrait, RowDetails, teamStyle, TeamLink,
} from "../components/Competition";

const cars: Record<string, string> = { mercedes: "suzuka", ferrari: "ferrari", red_bull: "verstappen" };

// Use the standings team here. Profile reference lineups can differ after a driver change.
const drivers = championshipGaps(driverStandings).map((driver) => ({
  ...driver, name: shortName(driver.driver_name), teamId: constructorFor(driver.team)?.team_id,
  path: `#/drivers/${driver.number}`, lineup: [driver],
}));
const constructors = championshipGaps(currentConstructors).map((team) => ({
  ...team, name: team.display_name, teamId: team.team_id, path: `#/teams/${team.team_id}`,
  lineup: driverStandings.filter((driver) => driver.team === team.team),
}));
type Entry = typeof drivers[number] | typeof constructors[number];
type SortKey = "position" | "points" | "wins" | "name" | "deficit" | "previous";
const numeric: Record<Exclude<SortKey, "name">, string> = {
  position: "Position", points: "Points", wins: "Wins", deficit: "Gap to leader", previous: "Gap to previous",
};

function Lineup({ entry }: { entry: Entry }) {
  return <span className="cp-lineup">{entry.lineup.map((driver) => (
    <a key={driver.number} href={`#/drivers/${driver.number}`}>{shortName(driver.driver_name)}</a>
  ))}</span>;
}

function Leaders({ entries }: { entries: Entry[] }) {
  return <ol className="cp-leaders" aria-label="Championship leaders">
    {entries.slice(0, 3).map((entry) => {
      const driver = "number" in entry;
      const car = entry.teamId && cars[entry.teamId];
      return <li key={entry.position} style={teamStyle(entry.team)}>
        <a href={entry.path} className={driver ? "cp-leader" : "cp-leader cp-car"}>
          {driver ? <Portrait large number={entry.number} /> : car &&
            <img src={`/motorsport/${car}.webp`} alt={entry.name + " on track"} />}
          <strong className="cp-rank">{String(entry.position).padStart(2, "0")}</strong>
          <div className="cp-lead-copy">
            <span>{driver ? `#${entry.number} · ${entry.nationality}` : entry.nationality}</span>
            <h2>{entry.name}</h2>
            <p>{driver ? constructorFor(entry.team)?.display_name : entry.lineup.map((d) => d.code).join(" · ")}</p>
            <div className="cp-lead-stats">
              <b>{entry.points} <small>pts</small></b>
              <span>{entry.wins} {entry.wins === 1 ? "win" : "wins"}</span>
              <span>{entry.position === 1 ? "Leader" : deficitLabel(entry.deficit) + " pts"}</span>
            </div>
          </div>
        </a>
      </li>;
    })}
  </ol>;
}

function StandingsRow({ entry }: { entry: Entry }) {
  const driver = "number" in entry;
  const gap = entry.position === 1 ? "—" : deficitLabel(entry.deficit);
  const previous = deficitLabel(entry.previous);
  return <tr data-position={entry.position}>
    <td>{entry.position}</td>
    <th scope="row">
      {driver ? <DriverLink name={entry.name} number={entry.number} /> : <TeamLink team={entry.team} />}
      {driver && <span className="cp-mobile-team"><TeamLink team={entry.team} /></span>}
    </th>
    <td className="cp-wide">{entry.nationality}</td>
    <td className="cp-desktop">{driver ? <TeamLink team={entry.team} /> : <Lineup entry={entry} />}</td>
    <td className="cp-desktop cp-num">{entry.wins}</td>
    <td className="cp-desktop cp-num">{gap}</td>
    <td className="cp-wide cp-num">{previous}</td>
    <td className="cp-score">{entry.points}</td>
    <td className="cp-detail-cell"><RowDetails name={entry.name}>
      <Fact label="Nationality">{entry.nationality}</Fact>
      <Fact label="Wins">{entry.wins}</Fact>
      <Fact label="To leader">{gap}</Fact>
      <Fact label="To previous">{previous}</Fact>
      {!driver && <Fact label="Drivers"><Lineup entry={entry} /></Fact>}
    </RowDetails></td>
  </tr>;
}

export function StandingsPage({ kind }: { kind: "drivers" | "constructors" }) {
  const isDrivers = kind === "drivers";
  const entries: Entry[] = isDrivers ? drivers : constructors;
  const [query, setQuery] = useState("");
  const [team, setTeam] = useState("");
  const [sort, setSort] = useState<SortKey>("position");
  const [ascending, setAscending] = useState(true);
  const selectSort = (key: SortKey) => {
    setAscending(key === sort ? !ascending : key !== "points" && key !== "wins");
    setSort(key);
  };
  const visible = entries.filter((entry) => {
    const names = entry.lineup.map((d) => [d.driver_name, d.code, d.number].join(" ")).join(" ");
    const text = [entry.name, entry.team, constructorFor(entry.team)?.display_name, entry.nationality, names].join(" ");
    return (!team || entry.teamId === team) && text.toLowerCase().includes(query.trim().toLowerCase());
  }).sort((a, b) => {
    const order = sort === "name" ? a.name.localeCompare(b.name) : (a[sort] ?? -1) - (b[sort] ?? -1);
    return (ascending ? order : -order) || a.position - b.position;
  });

  const header = (key: SortKey, text: string, className = "") => (
    <th scope="col" className={className} aria-sort={key === sort ? ascending ? "ascending" : "descending" : undefined}>
      <button onClick={() => selectSort(key)}>{text}
        {key === sort && (ascending ? <ArrowUp size={14} /> : <ArrowDown size={14} />)}
      </button>
    </th>
  );
  return <div className="pp-wrap cp-page">
    <div className="cp-eyeline">{currentSeason} season &nbsp; / &nbsp; After round {updateMetadata.round}</div>
    <div className="cp-heading">
      <h1>{isDrivers ? "Drivers’" : "Constructors’"} Championship</h1>
      <nav aria-label="Championship">
        <a href="#/driver-standings" aria-current={isDrivers ? "page" : undefined}>Drivers</a>
        <a href="#/constructor-standings" aria-current={!isDrivers ? "page" : undefined}>Constructors</a>
      </nav>
    </div>
    {entries.length > 1 && <p className="cp-summary">
      {entries[0].name} {entries[1].deficit === 0 ? "is level on points with" : "leads"} {entries[1].name}
      {entries[1].deficit > 0 && ` by ${entries[1].deficit} points`}.
    </p>}
    <Leaders entries={entries} />
    <section className="cp-classification">
      <div className="cp-tools">
        <h2>Full standings</h2>
        <label className="cp-search">
          <Search size={18} aria-hidden="true" />
          <input type="search" placeholder="Search driver or team" aria-label="Search driver or team"
            value={query} onChange={(event) => setQuery(event.target.value)} />
        </label>
        <select aria-label="Filter by team" value={team} onChange={(event) => setTeam(event.target.value)}>
          <option value="">All teams</option>
          {currentConstructors.map((entry) => <option key={entry.team_id} value={entry.team_id}>{entry.display_name}</option>)}
        </select>
        <div className="cp-compact-sort">
          <select aria-label="Sort by" value={sort} onChange={(event) => selectSort(event.target.value as SortKey)}>
            {Object.entries({ ...numeric, name: "Name" }).map(([key, label]) => <option value={key} key={key}>{label}</option>)}
          </select>
          <button aria-label={ascending ? "Sort descending" : "Sort ascending"} onClick={() => setAscending(!ascending)}>
            {ascending ? <ArrowUp size={18} /> : <ArrowDown size={18} />}
          </button>
        </div>
      </div>
      <p className="cp-note" role="status">{visible.length} of {entries.length} {kind} · Gaps follow championship order.</p>
      <table className="cp-table" aria-label={kind + " championship"}>
        <thead><tr>
          {header("position", "Pos")}
          {header("name", isDrivers ? "Driver" : "Constructor")}
          <th className="cp-wide">Nationality</th><th className="cp-desktop">{isDrivers ? "Team" : "Drivers"}</th>
          {header("wins", "Wins", "cp-desktop cp-num")}
          {header("deficit", "To leader", "cp-desktop cp-num")}
          {header("previous", "To previous", "cp-wide cp-num")}
          {header("points", "Pts", "cp-num")}<th className="cp-detail-cell" aria-label="Details" />
        </tr></thead>
        <tbody>{visible.map((entry) => <StandingsRow key={entry.position} entry={entry} />)}</tbody>
      </table>
      {!visible.length && <button className="cp-clear" onClick={() => { setTeam(""); setQuery(""); }}>No matches. Clear filters</button>}
    </section>
    <MediaCredits />
  </div>;
}
