import { useState } from "react";
import { ArrowRight } from "lucide-react";
import { teamStyle } from "../components/Competition";
import { Flag, Logo, Portrait, Sources, Stats } from "../components/ProfileElements";
import { currentSeason, currentConstructors } from "../data/projectData";
import { cutoff, profiles, profileAssets } from "../data/profiles";
import { shortName } from "../data/homepage";

const initial = { query: "", team: "", nationality: "", sort: "position", champions: false };
const nations = [...new Set(profiles.map((driver) => driver.nationality))].sort();

export function DriversPage() {
  const [filters, setFilters] = useState<typeof initial>(() => history.state?.driverFilters ?? initial);
  const update = (change: Partial<typeof initial>) => {
    const next = { ...filters, ...change };
    history.replaceState({ ...history.state, driverFilters: next }, "");
    setFilters(next);
  };
  const normal = (s: string) => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim();
  const shown = profiles.filter((driver) => {
    const { constructor: team, nationality, driver_name, code, number } = driver;
    return (!filters.champions || driver.bio.titles > 0)
      && (!filters.team || team.team_id === filters.team)
      && (!filters.nationality || nationality === filters.nationality)
      && normal([driver_name, code, driver.bio.fullName, nationality, team.display_name, "#" + number].join(" ")).includes(normal(filters.query));
  }).sort((a, b) => (filters.sort === "wins" ? b.wins - a.wins : filters.sort === "points" ? b.points - a.points :
    filters.sort === "name" ? a.driver_name.localeCompare(b.driver_name) : 0) || a.position - b.position);

  return <div className="pf-page pp-wrap">
    <div className="pf-label">{currentSeason} season &nbsp; / &nbsp; Round {cutoff}</div>
    <h1>Drivers</h1>
    <div className="pf-tools">
      <input type="search" aria-label="Search drivers" placeholder="Search driver, team or number" value={filters.query}
        onChange={(e) => update({ query: e.target.value })} />
      <select aria-label="Team" value={filters.team} onChange={(e) => update({ team: e.target.value })}>
        <option value="">All teams</option>{currentConstructors.map((team) =>
          <option key={team.team_id} value={team.team_id}>{team.display_name}</option>)}
      </select>
      <select aria-label="Nationality" value={filters.nationality} onChange={(e) => update({ nationality: e.target.value })}>
        <option value="">All nationalities</option>{nations.map((n) => <option key={n}>{n}</option>)}
      </select>
      <select aria-label="Sort drivers" value={filters.sort} onChange={(e) => update({ sort: e.target.value })}>
        <option value="position">Championship order</option><option value="points">Most points</option>
        <option value="wins">Most wins</option><option value="name">Name A–Z</option>
      </select>
      <label><input type="checkbox" checked={filters.champions} onChange={(e) => update({ champions: e.target.checked })} /> World champions</label>
    </div>
    <div className="pf-count"><span role="status">{shown.length} of {profiles.length} drivers</span>
      <span>{filters.champions ? "Titles through the 2026 finale" : "Team at last appearance"}</span>
      {Object.keys(initial).some((key) => filters[key as keyof typeof initial] !== initial[key as keyof typeof initial]) &&
        <button onClick={() => update(initial)}>Clear filters</button>}
    </div>
    <div className="pf-grid">
      {shown.map((driver) => {
        const team = driver.constructor;
        const names = shortName(driver.driver_name).split(" ");
        return <article key={driver.id} data-id={driver.id} style={teamStyle(team.team)}>
          <a className="pf-card" href={`#/drivers/${driver.number}`}>
            <Portrait driver={driver} />
            <b className="pf-number">{driver.number}</b>
            <div><Flag nationality={driver.nationality} />
              <h2><span>{names.slice(0,-1).join(" ")}</span> {names.slice(-1)}</h2>
            </div><ArrowRight aria-hidden="true" />
          </a>
          <a className="pf-affiliation" href={`#/teams/${team.team_id}`}>
            {team.display_name}<Logo team={team.team_id} />
          </a>
          <Stats items={[["Position", "P" + driver.position], ["Points", driver.points], ["Wins", driver.wins]]} />
        </article>;
      })}
    </div>
    <Sources links={[]} images={profileAssets.filter((item) => item.type !== "flag")} />
  </div>;
}
