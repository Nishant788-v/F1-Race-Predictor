import { InsidePaddock } from "../components/Paddock";
import { ArrowLeft } from "lucide-react";
import { teamStyle } from "../components/Competition";
import { Flag, Logo, Sources, Stats, Timeline } from "../components/ProfileElements";
import { PerformanceChart } from "../components/PerformanceChart";
import { currentSeason } from "../data/projectData";
import { cutoff, profileAssets } from "../data/profiles";
import { carAssets, teams } from "../data/teams";
import type { AppRoute } from "../types";
import { NotFoundProfile } from "./ProfilePages";
import { Crew } from "./TeamsPage";

export function TeamProfilePage({ teamId, onNavigateRoute }: {
  teamId: string; onNavigateRoute: (route: AppRoute) => void;
}) {
  const team = teams.find((item) => item.team_id === teamId);
  if (!team) return <NotFoundProfile label="Team" onNavigateRoute={onNavigateRoute} />;
  const { bio, car, older, stats, display_name: name, form } = team;
  const links: [string, string][] = [
    ["Formula 1 · Team & technical leadership", bio.official],
    ["StatsF1 · Constructor record", bio.stats], ["Team history · Wikipedia", bio.source],
  ];
  older.forEach((item) => links.push([item.model + " specifications", item.reference]));
  const members = [...team.lineup, ...team.previous];
  const credits = [...carAssets.filter((item) => item.entity === teamId),
    ...profileAssets.filter((item) => item.entity === teamId || team.lineup.some(({ driver }) => driver.id === item.entity))];
  const rank = (pos: number | null) => pos === null ? "—" : "P" + pos;
  return <article className="pp-wrap pf-page tm-profile" data-id={teamId} style={teamStyle(team.team)}>
    <a href="#/teams" className="pf-back"><ArrowLeft size={18} /> All teams</a>
    <header className="tm-hero">
      <div>
        <div className="pf-label">{currentSeason} &nbsp; / &nbsp; After round {cutoff}</div>
        <h1>{name}</h1>
        <div className="tm-identity"><Flag nationality={team.nationality} /><Logo team={teamId} /></div>
        <Stats items={[["Position", rank(team.position)], ["Points", team.points], ["Wins", team.wins]]} />
      </div>
      {car && <figure><img src={car.path} alt={name + " " + car.model} />
        <figcaption>{car.model} &nbsp; / &nbsp; {car.event} {car.season}</figcaption>
      </figure>}
    </header>
    <section className="pf-section pf-split">
      <div><h2>About the team</h2><p>{bio.intro}</p>
        <div className="pf-muted">Leadership and specifications follow Formula 1’s end-of-2026 team profile.</div>
      </div>
      <Stats items={[["Official name", bio.name], ["Base", bio.base], ["Origins", bio.origin],
        ["First Grand Prix", bio.debut], ["Team leadership", bio.lead], ["Technical leadership", bio.technical],
        ["Chassis", car?.model ?? "—"], ["Power unit", car?.power ?? "—"]]} />
    </section>
    <section className="pf-section">
      <div className="pf-label">Round {cutoff}</div><h2>Driver line-up</h2>
      <Crew team={team} />
      <p className="pf-muted">Driver totals count only Grands Prix with {name} this season. Championship points can also include sprints and adjustments.</p>
      {team.previous.length > 0 && <>
        <h3>Also raced this season</h3>
        {team.previous.map(({ driver, starts, points }) =>
          <a key={driver.id} href={`#/drivers/${driver.number}`} className="pf-data-row">
            <span>#{driver.number} &nbsp; {driver.driver_name}</span><b>{starts} starts</b><b>{points} GP pts</b>
          </a>)}
      </>}
    </section>
    <section className="pf-section">
      <div className="pf-label">{currentSeason} &nbsp; / &nbsp; Through round {cutoff}</div>
      <h2>Grand Prix performance</h2>
      <Stats items={[["GP points", stats.points], ["Wins", stats.wins], ["Podiums", stats.podiums],
        ["Best finish", rank(stats.best)], ["Average finish", stats.average?.toFixed(2) ?? "—"],
        ["Retirement rate", stats.dnfRate === null ? "—" : (stats.dnfRate * 100).toFixed(1) + "%"]]} />
      <p className="pf-muted">Finishing positions include lapped cars. The retirement rate counts retirements across {stats.starts} starts, excluding non-starters.</p>
      <h3>Points by driver</h3>
      {members.map(({ driver, points }) => <a className="tm-share" key={driver.id} href={`#/drivers/${driver.number}`}>
        <span>{driver.driver_name}</span><span aria-hidden="true"><i style={{ width: (stats.points ? points / stats.points * 100 : 0) + "%" }} /></span>
        <b>{points} pts</b>
      </a>)}
    </section>
    <PerformanceChart key={teamId} rows={team.chart} series={[
      { label: "Grand Prix points", lines: ["Points", "Five-race average"] },
      { label: "Reliability", lines: ["Retirements"] },
    ]} />
    <section className="pf-section pf-split">
      <div><h2>Last five races</h2>
        <div className="pf-muted">Best finish per race · {form.points} GP points · {form.podiums} podiums · {form.dnfs} retirements</div>
        {team.recent.map((r) => <a key={r.round} className="pf-data-row" href={`#/results/${r.round}`}>
          <span>R{r.round} · {r.race}</span><b>{rank(r.best)}</b><b>{r.points} pts</b>
        </a>)}
      </div>
      <div><h2>Best circuits</h2>
        <div className="pf-muted">{stats.points ? "Highest team scores this season" : "Best finishes this season"} · Earliest race first on ties</div>
        {team.best.map((r) => <a key={r.round} className="pf-data-row" href={`#/results/${r.round}`}>
          <span>{r.circuit}</span><b>{rank(r.best)}</b><b>{r.points} pts</b>
        </a>)}
      </div>
    </section>
    {older.map((item) => <section className="pf-section pf-split tm-archive" key={item.season}>
      <img loading="lazy" src={item.path} alt={name + " " + item.model + " at the " + item.event} />
      <div><div className="pf-label">Car archive &nbsp; / &nbsp; {item.season}</div>
        <h2>{item.model}</h2>
        <p>{item.event} · {item.power} power</p>
        {item.results && <div className="pf-muted">
          Season across {item.results.races} Grands Prix · {item.results.points} GP points · {item.results.wins} wins · {item.results.podiums} podiums
        </div>}
        <div className="pf-muted">{teamId === "red_bull" && "Special white Honda tribute livery. "}
          {car && `For ${car.season}, ${name} raced the ${car.model} with ${car.power} power.`}</div>
      </div>
    </section>)}
    <section className="pf-section">
      <div className="pf-label">Through the 2026 finale</div>
      <h2>Championship history</h2>
      <Stats items={[["Constructors’ titles", bio.titles], ["Drivers’ titles", bio.driverTitles],
        ["GP victories", bio.wins], ["Podiums", bio.podiums], ["Poles", bio.poles], ["Best season", rank(bio.best)]]} />
      <p className="pf-muted">{bio.firstWin && `First victory · ${bio.firstWin}. `}
        StatsF1 counts results by constructor name, including private entries. Podiums count individual drivers.
        {teamId === "rb" && " Racing Bulls totals start in 2025. The 2024 RB entry is separate."}
        {teamId === "haas" && " The 2022 São Paulo qualifying result counts as a pole in this record."}</p>
      <Timeline items={bio.timeline} />
    </section>
    <InsidePaddock subject={{ team: teamId }} />
    <Sources images={credits} links={links} />
  </article>;
}
