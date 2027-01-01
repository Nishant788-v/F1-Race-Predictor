import { InsidePaddock } from "../components/Paddock";
import { ArrowRight, ArrowUpRight } from "lucide-react";
import { useEffect, useState } from "react";
import { RaceHero } from "../components/RaceHero";
import { teamColour } from "../components/MotorsportMedia";
import {
  calendarPreview, dateLabel, featuredRaces, shortName, spotlightDriver, spotlightTeam,
} from "../data/homepage";
import type { FeaturedRace } from "../data/homepage";
import { currentConstructors, driverStandings, currentSeason, updateMetadata } from "../data/projectData";
import "../styles/home.css";

function Standings() {
  const [teams, setTeams] = useState(false);
  const rows = teams ? currentConstructors : driverStandings;
  return <section className="pp-standings">
    <div className="pp-kicker">{currentSeason} &nbsp; / &nbsp; After round {updateMetadata.round}</div>
    <h2>Championship</h2>
    <div className="pp-switch" role="group" aria-label="Championship table">
      <button aria-pressed={!teams} onClick={() => setTeams(false)}>Drivers</button>
      <button aria-pressed={teams} onClick={() => setTeams(true)}>Constructors</button>
    </div>
    <table aria-label={teams ? "Leading constructors" : "Leading drivers"}>
      <thead><tr><th>Pos</th><th>{teams ? "Constructor" : "Driver"}</th><th>Wins</th><th>Pts</th></tr></thead>
      <tbody>{rows.slice(0, 5).map((row) => {
        const driver = "driver_name" in row;
        return <tr key={row.position}>
          <td>{row.position}</td>
          <th scope="row">
            <a href={driver ? `#/drivers/${row.number}` : `#/teams/${row.team_id}`}>
              <i style={{ background: teamColour(row.team) }} />
              {driver ? shortName(row.driver_name) : row.display_name}
            </a>
          </th>
          <td>{row.wins}</td><td>{row.points}</td>
        </tr>;
      })}</tbody>
    </table>
    <a className="pp-link" href={teams ? "#/constructor-standings" : "#/driver-standings"}>
      Full standings <ArrowRight size={18} />
    </a>
  </section>;
}

function RaceInsights({ race }: { race: FeaturedRace }) {
  const { podium: [winner, second], margin, mover, points } = race;
  return <section className="pp-insights">
    <div className="pp-kicker">{race.race_name} &nbsp; / &nbsp; R{race.round}</div>
    <h2>Race insights</h2>
    <div className="pp-photo">
      <img loading="lazy" src={race.image === "marina-bay" ? "/motorsport/verstappen.webp" : `/motorsport/${race.image}-small.webp`}
        alt={race.image === "marina-bay" ? "Max Verstappen in the 2026 Singapore sprint" : race.alt} />
    </div>
    <dl>
      {margin && <div><dt>Winning margin</dt><dd>{margin}<small>{shortName(winner.driver_name)} over {shortName(second.driver_name)}</small></dd></div>}
      {mover && <div><dt>Positions gained</dt><dd>+{mover.gain}<small>{shortName(mover.driver_name)} · P{mover.grid} to P{mover.position}</small></dd></div>}
      <div><dt>Team points</dt><dd>{points}<small>{winner.team} · Grand Prix only</small></dd></div>
    </dl>
  </section>;
}

function Spotlight({ href, image, alt, team, name, points, wins, label }: {
  href: string; image: string; alt: string; team: string; name: string; points: number; wins: number; label: string;
}) {
  return <a className="pp-story" href={href}>
    <img src={image} loading="lazy" alt={alt} />
    <div>
      <span><i style={{ background: teamColour(team) }} />{label}</span>
      <h3>{name}</h3>
      <p>{points} points · {wins} {wins === 1 ? "win" : "wins"}</p>
    </div>
    <ArrowUpRight aria-hidden="true" />
  </a>;
}

function Profiles() {
  const driver = spotlightDriver;
  const team = spotlightTeam;
  return <section className="pp-section">
    <div className="pp-kicker">Season spotlight &nbsp; / &nbsp; R{updateMetadata.round}</div>
    <h2>Drivers &amp; teams</h2>
    <div className="pp-stories">
      {driver && <Spotlight href={`#/drivers/${driver.number}`} image="/motorsport/antonelli.webp"
        alt="Antonelli at the 2025 US Grand Prix" label={`No. ${driver.number} · ${driver.team}`}
        team={driver.team} name={shortName(driver.driver_name)} points={driver.points} wins={driver.wins} />}
      {team && <Spotlight href={`#/teams/${team.team_id}`} image="/motorsport/suzuka.webp"
        alt="Mercedes at Suzuka in practice in 2025" label="Constructor"
        team={team.team} name={team.display_name} points={team.points} wins={team.wins} />}
    </div>
  </section>;
}

function Countdown({ start }: { start: number }) {
  const [now, setNow] = useState(Date.now);
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 60_000);
    return () => window.clearInterval(timer);
  }, []);
  if (start <= now) return null;
  const minutes = Math.floor((start - now) / 60_000);
  return <p>Starts in {Math.floor(minutes / 1440)}d {Math.floor(minutes / 60) % 24}h {minutes % 60}m</p>;
}

function CalendarPreview() {
  return <section className="pp-section">
    <div className="pp-kicker">{currentSeason} season</div>
    <h2>Race calendar</h2>
    <div className="pp-events">
      {calendarPreview.map(({ round, race_name, locality, date, result, circuit, upcomingStart }) => (
        <article key={round}>
          <div className="pp-event-date"><strong>R{round}</strong>{dateLabel(date)}</div>
          {circuit && <a className="pp-map" aria-label={race_name + " circuit profile"} href={`#/circuits/${circuit.circuit_id}`}>
            <img loading="lazy" alt={circuit.grandPrixName + " circuit profile"} src={circuit.mapImage} />
          </a>}
          <h3>{race_name}</h3>
          <p>{locality}</p>
          {result ? <a className="pp-link" href={`#/results/${round}`}>Race results <ArrowRight size={16} /></a>
            : upcomingStart ? <Countdown start={upcomingStart} /> : <p>Outside R{updateMetadata.round} snapshot</p>}
        </article>
      ))}
    </div>
    <a className="pp-link" href="#/calendar">Full calendar <ArrowRight size={18} /></a>
  </section>;
}

export function DashboardPage() {
  const [index, setIndex] = useState(0);
  const race = featuredRaces[index];
  return <>
    {race ? <RaceHero index={index} onChange={setIndex} /> : <h1 className="pp-fallback">{currentSeason} season</h1>}
    <div className="pp-wrap">
      <div className="pp-section pp-split">
        <Standings />
        {race && <RaceInsights race={race} />}
      </div>
      <InsidePaddock />
      <Profiles />
      <CalendarPreview />
    </div>
  </>;
}
