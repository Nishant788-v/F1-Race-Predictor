import { ArrowRight, Flag, MapPin, Trophy } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import type { CSSProperties } from "react";
import { CountryFlag, DriverPortrait, NationalityFlag, TeamMark, teamColour } from "../components/MotorsportMedia";
import { calendar, circuits, completedRaces, currentConstructors, currentDrivers, currentSeason, formatDate, latestCompletedRace, upcomingRace } from "../data/projectData";

import type { AppRoute } from "../types";

function Countdown({ date, time }: { date: string; time: string }) {
  const target = useMemo(() => new Date(`${date}T${time || "12:00:00Z"}`).getTime(), [date, time]);
  const [now, setNow] = useState(Date.now());
  useEffect(() => {
    if (!Number.isFinite(target) || target <= Date.now()) return;
    const timer = window.setInterval(() => setNow(Date.now()), 60_000);
    return () => window.clearInterval(timer);
  }, [target]);
  if (!Number.isFinite(target) || target <= now) return null;
  const minutes = Math.floor((target - now) / 60_000);
  const days = Math.floor(minutes / 1_440);
  const hours = Math.floor((minutes % 1_440) / 60);
  return <div className="countdown" aria-label="Time until race start"><span><b>{days}</b>days</span><span><b>{hours.toString().padStart(2, "0")}</b>hrs</span></div>;
}

export function DashboardPage({ onNavigateRoute }: { onNavigateRoute?: (route: AppRoute) => void }) {
  const nextRace = upcomingRace;
  const nextCircuit = nextRace ? circuits.find((circuit) => circuit.circuit_name === nextRace.circuit_name) : undefined;
  const archive = completedRaces.slice(-4).reverse();
  const newest = latestCompletedRace;
  const seasonRaces = calendar.length;
  const openDriver = (driverNumber: number) => {
    if (onNavigateRoute) onNavigateRoute({ page: "drivers", driverNumber });
    else window.location.hash = `#/drivers/${driverNumber}`;
  };
  const openTeam = (teamId: string) => {
    if (onNavigateRoute) onNavigateRoute({ page: "teams", teamId });
    else window.location.hash = `#/teams/${encodeURIComponent(teamId)}`;
  };

  return <>
    <section className="race-weekend-bar" aria-label="Race weekend status">
      {upcomingRace ? <><div><span className="race-weekend-label">Next Grand Prix</span><strong>Round {upcomingRace.round} <CountryFlag country={upcomingRace.country} /> {upcomingRace.race_name}</strong></div><span>{upcomingRace.circuit_name}</span><time dateTime={`${upcomingRace.date}T${upcomingRace.time}`}>{formatDate(upcomingRace.date)} · Race start {upcomingRace.time.replace("Z", " UTC")}</time><Countdown date={upcomingRace.date} time={upcomingRace.time} /></> : <><div><span className="race-weekend-label">Season snapshot</span><strong>{currentSeason} calendar data</strong></div><span>{completedRaces.length} completed races in this local snapshot</span><a href="#/calendar">View schedule <ArrowRight size={14} /></a></>}
    </section>

    <section className="editorial-hero">
      <div className="editorial-hero-media"><img src="/images/rb19-inspired-concept.png" alt="Illustrative unbranded Formula 1 concept visual" /><small>Original illustrative concept visual — not an official team or race photograph</small></div>
      <div className="editorial-hero-copy"><p className="kicker">{currentSeason} Formula 1 season</p><h1>The season,<br /><em>in focus.</em></h1><p>PodiumPredict combines the project’s validated Jolpica snapshots with clear race context — no invented live data, predictions, or news coverage.</p><div><a href="#/results" className="button-primary">Explore latest result <ArrowRight size={16} /></a><a href="#/driver-standings" className="text-action">Championship standings</a></div></div>
    </section>

    <section className="archive-lead home-section">
      <div className="archive-feature">
        <p className="kicker">From the PodiumPredict race archive</p>
        <h2>{newest?.race_name ?? "Race archive unavailable"}</h2>
        {newest ? <><p>{formatDate(newest.date)} · Round {newest.round} · {newest.circuit_name}</p><div className="archive-winner"><Trophy size={19} /><span>Race winner</span><strong>{newest.winner}</strong><small>{newest.winning_team}</small></div></> : <p>No completed-race snapshot is available.</p>}
        <a href="#/results">Read the classification <ArrowRight size={15} /></a>
      </div>
      <div className="season-signal"><p className="kicker">Championship signal</p><h2>After round {currentDrivers[0]?.round ?? "—"}</h2><dl><div><dt>Driver leader</dt><dd>{currentDrivers[0]?.driver_name ?? "Unavailable"}</dd></div><div><dt>Constructor leader</dt><dd>{currentConstructors[0]?.team ?? "Unavailable"}</dd></div><div><dt>Calendar events</dt><dd>{seasonRaces}</dd></div><div><dt>Completed archive</dt><dd>{completedRaces.length}</dd></div></dl><a href="#/analytics">Open current analytics <ArrowRight size={15} /></a></div>
    </section>

    <section className="home-section">
      <div className="section-heading"><div><p className="kicker">Race archive</p><h2>Recent Grand Prix</h2></div><a href="#/results">All results <ArrowRight size={15} /></a></div>
      <div className="content-rail" role="list">{archive.map((race, index) => <article className={`race-story ${index === 0 ? "race-story-featured" : ""}`} key={race.round} role="listitem"><span>Round {race.round.toString().padStart(2, "0")}</span><p>{formatDate(race.date)}</p><h3>{race.race_name}</h3><small>{race.circuit_name}</small><div><b>{race.winner}</b><em>{race.winning_team}</em></div><a href="#/results">Classification <ArrowRight size={13} /></a></article>)}</div>
    </section>

    <section className="home-section championship-editorial">
      <div className="section-heading"><div><p className="kicker">Driver championship</p><h2>Leading the field</h2></div><a href="#/driver-standings">Full driver standings <ArrowRight size={15} /></a></div>
      <div className="driver-rail">{currentDrivers.slice(0, 4).map((driver) => <article className="driver-feature driver-feature-linked" key={driver.number}><a href={`#/drivers/${driver.number}`} className="driver-feature-portrait-link" aria-label={`Open ${driver.driver_name} profile`} onClick={(event) => { if (onNavigateRoute) { event.preventDefault(); openDriver(driver.number); } }}><DriverPortrait name={driver.driver_name} number={driver.number} /></a><div><span>P{driver.position} · #{driver.number}</span><h3><a href={`#/drivers/${driver.number}`} className="driver-card-title-link" onClick={(event) => { if (onNavigateRoute) { event.preventDefault(); openDriver(driver.number); } }}>{driver.driver_name}</a></h3><p><NationalityFlag nationality={driver.nationality} /> {driver.nationality}</p><small><TeamMark team={driver.display_team} /> <button type="button" className="inline-entity-link" onClick={() => openTeam(driver.team_id)}>{driver.display_team}</button></small><strong>{driver.points} <i>PTS</i></strong></div></article>)}</div>
    </section>

    <section className="team-race-band home-section">
      <div className="section-heading"><div><p className="kicker">Constructor championship</p><h2>Teams in the fight</h2></div><a href="#/teams">Meet the teams <ArrowRight size={15} /></a></div>
      <div className="team-ranking">{currentConstructors.slice(0, 5).map((team) => <article key={team.constructor_id} style={{ "--team-colour": teamColour(team.display_name) } as CSSProperties}><span>0{team.position}</span><h3><a href={`#/teams/${encodeURIComponent(team.team_id)}`} className="team-ranking-link" onClick={(event) => { if (onNavigateRoute) { event.preventDefault(); openTeam(team.team_id); } }}>{team.display_name}</a></h3><p>{team.points} points · {team.wins} wins</p><TeamMark team={team.display_name} /></article>)}</div>
    </section>

    <section className="circuit-spotlight home-section">
      <div className="circuit-index"><Flag size={22} /><span>{upcomingRace ? `R${upcomingRace.round.toString().padStart(2, "0")}` : "DATA"}</span></div>
      <div><p className="kicker">Circuit spotlight</p><h2>{nextCircuit?.circuit_name ?? newest?.circuit_name ?? "Circuit information"}</h2>{nextCircuit ? <p><MapPin size={15} /> {nextCircuit.location}, {nextCircuit.country} · {nextCircuit.track_length_km.toFixed(3)} km · {nextCircuit.number_of_laps} laps · {nextCircuit.race_distance_km.toFixed(3)} km race distance.</p> : <p>The current snapshot has no future event with matching local circuit data. Circuit details remain available from the preserved local dataset.</p>}<a href="#/circuits">Explore circuits <ArrowRight size={15} /></a></div>
    </section>
  </>;
}
