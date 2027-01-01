import { ArrowRight } from "lucide-react";
import { teamStyle } from "../components/Competition";
import { Flag, Logo, Portrait, Sources, Stats } from "../components/ProfileElements";
import { currentSeason } from "../data/projectData";
import { cutoff, profileAssets } from "../data/profiles";
import { carAssets, teams } from "../data/teams";
import type { Team } from "../data/teams";
import "../styles/teams.css";

export function Crew({ team }: { team: Team }) {
  return <div className="tm-crew">
    {team.lineup.map(({ driver, starts, points }) =>
      <a href={`#/drivers/${driver.number}`} key={driver.id}>
        <Portrait driver={driver} />
        <span><b>{driver.number}</b>{driver.driver_name}</span>
        <small>{starts} starts · {points} GP pts</small>
      </a>)}
  </div>;
}

export function TeamsPage() {
  return <div className="pp-wrap pf-page">
    <div className="pf-label">{currentSeason} season &nbsp; / &nbsp; Round {cutoff}</div>
    <h1>Teams</h1>
    <div className="tm-grid">
      {teams.map((team, index) => {
        const { car, team_id: id, display_name: name } = team;
        return <article key={id} data-id={id} style={teamStyle(team.team)}>
          <a className="tm-link" href={`#/teams/${id}`}>
            {car && <img loading={index < 2 ? "eager" : "lazy"} src={car.path} alt={`${name} ${car.model} · ${car.event}, ${car.season}`} />}
            <div className="tm-name">
              <div><Flag nationality={team.nationality} /><h2>{name}</h2></div>
              <Logo team={id} />
            </div>
            <Stats items={[["Position", "P" + team.position], ["Points", team.points], ["Wins", team.wins]]} />
            <p className="pf-muted">{team.bio.intro.split(". ")[0]}.</p>
            <strong>{car?.model} &nbsp; / &nbsp; Team profile <ArrowRight size={18} /></strong>
          </a>
          <Crew team={team} />
        </article>;
      })}
    </div>
    <Sources links={teams.map((team) => [team.display_name, team.bio.official])}
      images={[...carAssets.filter((car) => car.season === Number(currentSeason)), ...profileAssets.filter((item) => item.type !== "flag")]} />
  </div>;
}
