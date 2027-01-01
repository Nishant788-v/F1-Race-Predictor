import { InsidePaddock } from "../components/Paddock";
import { ArrowLeft, ArrowRight } from "lucide-react";
import { teamStyle } from "../components/Competition";
import { Flag, Logo, Portrait, Sources, Stats, Timeline } from "../components/ProfileElements";
import { PerformanceChart } from "../components/PerformanceChart";
import { ageAt, cutoff, profileAssets, profiles, seasonRaces } from "../data/profiles";
import { currentSeason } from "../data/projectData";
import { pitLaneReport } from "../data/gridReports";
import { dateLabel } from "../data/homepage";
import { NotFoundProfile } from "./ProfilePages";
import type { AppRoute } from "../types";

const decimal = (value: number | null) => value === null ? "—" : value.toFixed(2);
const percent = (value: number | null) => value === null ? "—" : (100 * value).toFixed(1) + "%";

export function DriverProfilePage({ driverNumber, onNavigateRoute }: {
  driverNumber: number; onNavigateRoute: (route: AppRoute) => void;
}) {
  const driver = profiles.find((entry) => entry.number === driverNumber);
  if (!driver) return <NotFoundProfile label="Driver" onNavigateRoute={onNavigateRoute} />;
  const { constructor: team, bio, form, stats, entries } = driver;
  const latest = seasonRaces.find((race) => race.round === form.round);
  const recent = entries.slice(-5).reverse();
  const links: [string, string][] = [["Career results · StatsF1", bio.stats], ["Biography & timeline · Wikipedia", bio.source]];
  if (bio.official) links.unshift(["Formula 1 driver profile", bio.official]);
  const chart = entries.map((row) => ({
    race: row.race, round: row.round, Finish: row.finished ? row.position : null,
    Grid: row.state === "DNS" ? null : row.gridSlot, Points: row.points,
  }));

  return <article className="pp-wrap pf-page" data-id={driver.id} style={teamStyle(team.team)}>
    <a href="#/drivers" className="pf-back"><ArrowLeft size={18} /> All drivers</a>
    <header className="pf-hero">
      <Portrait large driver={driver} />
      <div className="pf-intro">
        <div className="pf-label">{currentSeason} &nbsp; / &nbsp; After round {cutoff}</div>
        <h1>{driver.driver_name}</h1>
        <Flag nationality={driver.nationality} />
        <a className="pf-affiliation" href={`#/teams/${team.team_id}`}>
          {team.display_name}{!driver.active && " · Last appearance"}<Logo team={team.team_id} />
        </a>
        <Stats items={[["Position", "P" + driver.position], ["Points", driver.points], ["Wins", driver.wins]]} />
        <a href={`#/comparison/${driver.number}`} className="pf-action">Compare drivers <ArrowRight size={18} /></a>
      </div>
      <strong className="pf-number">{driver.number}</strong>
    </header>
    <section className="pf-section pf-split">
      <div><h2>About the driver</h2><p>{bio.bio}</p></div>
      <Stats items={[["Full name", bio.fullName], ["Born", dateLabel(bio.born) + " · Age " + ageAt(bio.born)],
        ["Birthplace", bio.place], ["First Grand Prix entry", bio.debut]]} />
    </section>
    <section className="pf-section">
      <div className="pf-label">{currentSeason} · Through round {cutoff}</div><h2>Season performance</h2>
      <Stats items={[["Starts", stats.starts], ["Podiums", stats.podiums], ["Retirements", stats.dnfs],
        ["Average finish", decimal(stats.average)], ["Best finish", stats.best ? "P" + stats.best : "—"]]} />
      <p className="pf-muted">Finishing positions include lapped finishers. Season points above include championship adjustments and sprints.</p>
      <div className="pf-results">{recent.map((r) => <a className="pf-data-row" key={r.round} href={`#/results/${r.round}`}>
        <span>R{r.round} · {r.race}</span><b>{r.finished ? "P" + r.position : r.state}</b><span>{r.points} pts</span><ArrowRight size={16} />
      </a>)}</div>
    </section>
    <PerformanceChart key={driver.id} rows={chart} series={[
      {label: "Finishes", lines: ["Finish"], positions: true}, {label: "Grand Prix points", lines: ["Points"]},
      {label: "Grid vs finish", lines: ["Grid", "Finish"], positions: true},
    ]} />
    {entries.filter(row => pitLaneReport(currentSeason, row.round, driver.id)).map(row =>
      <p className="pf-muted" key={row.round}>
        <a href={`#/results/${currentSeason}/${row.round}`}>R{row.round} · {row.race}</a> — The chart shows
        the saved grid assignment. The driver started from the pit lane.
      </p>)}
    {latest && <section className="pf-section">
      <div className="pf-label">Pre-race form · Round {form.round}</div>
      <h2>Before the {latest.race_name}</h2>
      <p className="pf-muted">Based on {form.prior_races_count} prior appearances, excluding this race. A dash means there was too little eligible history.</p>
      <Stats items={[["Points per GP", decimal(form.avg_points_last_5)], ["Mean result", decimal(form.avg_finish_last_5)],
        ["Podiums", form.podiums_last_5 ?? "—"], ["Net places per finish", decimal(form.avg_positions_gained_last_5)],
        ["Retirements per start", percent(form.driver_dnf_rate_last_5)], ["Finish spread", decimal(form.finish_std_last_5)]]} />
      <p className="pf-muted">Mean result uses recorded positions. Net places uses valid grids and finishes. Spread is the population standard deviation of eligible finishes.</p>
      <Stats items={[
        [`Circuit mean · ${form.circuit_prior_races_count} prior entries`, decimal(form.circuit_avg_finish)],
        [`Ahead of teammate · ${form.teammate_comparison_count} comparisons`,percent(form.teammate_win_rate_last_10)],
      ]} />
      <p className="pf-muted">Circuit results start in 2022. Head-to-head form uses paired finishes in the preceding ten appearances, including previous teammates.</p>
    </section>}
    <section className="pf-section">
      <div className="pf-label">Career totals · Through the 2026 finale</div><h2>Formula 1 career</h2>
      <p className="pf-muted">These career records include the season finale, one round beyond the championship table.</p>
      <Stats items={[["Starts", bio.starts], ["Points", bio.points], ["Wins", bio.wins], ["Podiums", bio.podiums],
        ["Pole positions", bio.poles], ["Fastest laps", bio.fastest], ["Titles", bio.titles], ["Best race", "P"+bio.best],
        ["Best championship", "P"+bio.bestSeason]]} />
    </section>
    <section className="pf-section pf-split"><h2>Career timeline</h2><Timeline items={bio.timeline} /></section>
    <InsidePaddock subject={{ driver: driver.id }} />
    <Sources links={links} images={[driver.portrait, ...profileAssets.filter((item) => item.entity === team.team_id)]} />
  </article>;
}
