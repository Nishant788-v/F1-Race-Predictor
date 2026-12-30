import { useState } from "react";
import { ArrowLeft, ArrowRight } from "lucide-react";
import { calendar, circuitDetails, completedRaces, currentSeason, resultsByRound, updateMetadata } from "../data/projectData";
import { classifyRace } from "../data/competition";
import type { Classification, ClassifiedDriver } from "../data/competition";
import { dateLabel, featuredRaces, shortName, surname } from "../data/homepage";
import {
  constructorFor, DriverLink, Fact, MediaCredits, metric, Portrait, RowDetails, TeamLink, teamStyle,
} from "../components/Competition";

const flags: Record<string, string> = {
  Australia: "AU", China: "CN", Japan: "JP", USA: "US", Canada: "CA", Monaco: "MC", Spain: "ES",
  Austria: "AT", UK: "GB", Belgium: "BE", Hungary: "HU", Netherlands: "NL", Italy: "IT",
  Azerbaijan: "AZ", Malaysia: "MY", Singapore: "SG", Mexico: "MX", Brazil: "BR", Qatar: "QA",
};
const races = completedRaces.filter((race) => race.season === currentSeason && race.round <= Number(updateMetadata.round));
const signed = (n: number) => n > 0 ? "+" + n : String(n);

function Podium({ podium }: { podium: ClassifiedDriver[] }) {
  return <ol className="cp-podium" aria-label="Race podium">
    {podium.map((row) => <li key={row.position} style={teamStyle(row.team)}>
      <Portrait large number={row.number} />
      <div>
        <b className="cp-podium-rank">0{row.position}</b>
        <h2><a href={`#/drivers/${row.number}`}>{shortName(row.driver_name)}</a></h2>
        <TeamLink team={row.team} />
        <p>{row.time || "—"} <strong>{metric(row.points)} pts</strong></p>
      </div>
    </li>)}
  </ol>;
}

function Movement({ rows }: { rows: ClassifiedDriver[] }) {
  if (!rows.length) return <>—</>;
  return <>{signed(rows[0].change!)}<small>{rows.map((row) => shortName(row.driver_name)).join(", ")}</small></>;
}

function RaceInsights({ race }: { race: Classification }) {
  return <section className="cp-insights" aria-label="Race insights">
    <dl>
      <Fact label="Winning margin">{race.margin ?? "—"}</Fact>
      <Fact label="Most gained"><Movement rows={race.gainers} /></Fact>
      <Fact label="Most lost"><Movement rows={race.losers} /></Fact>
      <Fact label="Top team points">{race.leaders[0]?.points ?? "—"}
        <small>{race.leaders.map(({ team }) => constructorFor(team)?.display_name).join(", ")}</small>
      </Fact>
      <Fact label="Finishers">{race.finishes}<small>Including lapped</small></Fact>
      <Fact label="Retirements">{race.retirements}</Fact>
    </dl>
  </section>;
}

function RaceChart({ race }: { race: Classification }) {
  const [changes, setChanges] = useState(false);
  const bars = changes
    ? race.rows.flatMap((row) => row.change === null ? [] : [{
        name: surname(row.driver_name), team: row.team, value: row.change,
      }])
    : race.teams.filter(({ points }) => Number.isFinite(points)).map(({ team, points }) => ({
        name: constructorFor(team)?.display_name ?? team, team, value: points,
      }));
  const scale = Math.max(1, ...bars.map((bar) => Math.abs(bar.value)));
  return <details className="cp-chart">
    <summary>Explore team points and position changes</summary>
    <div role="group" aria-label="Chart view">
      <button aria-pressed={!changes} onClick={() => setChanges(false)}>Team points</button>
      <button aria-pressed={changes} onClick={() => setChanges(true)}>Positions gained / lost</button>
    </div>
    <p className="cp-note">{changes ? "Losses extend left of zero. Gains extend right. Only comparable finishes are shown."
      : "Grand Prix points by constructor, excluding sprints."}</p>
    <ol className={changes ? "cp-diverging" : ""}>
      {bars.map(({ name, team, value }) => <li key={name} style={teamStyle(team)}>
        <span>{name}</span>
        <span aria-hidden="true"><i style={{
          width: `${Math.abs(value) / scale * (changes ? 50 : 100)}%`,
          transform: value < 0 ? "translateX(-100%)" : undefined,
        }} /></span>
        <b>{changes ? signed(value) : value}</b>
      </li>)}
    </ol>
  </details>;
}

function RaceRow({ row }: { row: ClassifiedDriver }) {
  const grid = metric(row.gridSlot);
  const change = <span className={row.change === null || row.change === 0 ? "" : row.change > 0 ? "cp-up" : "cp-down"}>
    {row.change === null ? "—" : signed(row.change)}
  </span>;
  const state = <span className="cp-state" data-state={row.state}>{row.state}</span>;
  const time = row.finished && row.time ? row.time : "—";
  return <tr data-position={row.position}>
    <td>{metric(row.position)}</td>
    <th scope="row">
      <DriverLink number={row.number} name={row.driver_name} />
      <span className="cp-mobile-team"><TeamLink team={row.team} /></span>
    </th>
    <td className="cp-desktop"><TeamLink team={row.team} /></td>
    <td className="cp-desktop cp-num">{grid}</td>
    <td className="cp-desktop cp-num">{change}</td>
    <td className="cp-desktop cp-num">{metric(row.laps)}</td>
    <td className="cp-desktop cp-num">{time}</td>
    <td className="cp-desktop">{state}</td>
    <td className="cp-score">{metric(row.points)}</td>
    <td className="cp-detail-cell"><RowDetails name={row.driver_name}>
      <Fact label="Grid">{grid}</Fact><Fact label="Change">{change}</Fact>
      <Fact label="Laps">{metric(row.laps)}</Fact><Fact label="Time / gap">{time}</Fact>
      <Fact label="Status">{state}</Fact>
    </RowDetails></td>
  </tr>;
}

export function ResultsPage({ selectedRound, onSelect }: { selectedRound?: number; onSelect: (round: number) => void }) {
  const race = selectedRound === undefined ? races[races.length - 1] : races.find((r) => r.round === selectedRound);
  if (!race) return <div className="pp-wrap cp-page">
    <h1>Race results</h1><p>Results are available through round {updateMetadata.round}.</p>
    <a className="cp-clear" href="#/results">See latest results</a>
  </div>;

  const index = races.indexOf(race);
  const event = calendar.find((entry) => entry.season === race.season && entry.round === race.round);
  const flag = event && flags[event.country];
  const circuit = circuitDetails.find((entry) => entry.grandPrixName === race.race_name);
  const photo = featuredRaces.find((entry) => entry.round === race.round);
  const classification = classifyRace(resultsByRound[race.round] ?? []);

  return <div className="pp-wrap cp-page cp-results">
    <div className="cp-selector">
      <div className="cp-eyeline">{currentSeason} &nbsp; / &nbsp; Race results</div>
      <div>
        <button disabled={!index} aria-label="Previous race" onClick={() => onSelect(races[index - 1].round)}><ArrowLeft size={20} /></button>
        <select aria-label="Choose race result" value={race.round} onChange={(e) => onSelect(Number(e.target.value))}>
          {races.map((entry) => {
            const label = entry.race_name.replace(" Grand Prix", "");
            const locality = calendar.find((item) => item.round === entry.round && item.season === entry.season)?.locality;
            return <option key={entry.round} value={entry.round}>R{entry.round} · {label.length > 14 ? locality || label : label}</option>;
          })}
        </select>
        <button disabled={index === races.length - 1} aria-label="Next race" onClick={() => onSelect(races[index + 1].round)}><ArrowRight size={20} /></button>
      </div>
    </div>
    <header aria-live="polite" className={`cp-venue ${photo ? "cp-photo" : "cp-track"}`}>
      {photo ? <picture>
        <source media="(max-width: 700px)" srcSet={`/motorsport/${photo.image}-small.webp`} />
        <img src={`/motorsport/${photo.image}.webp`} alt={photo.alt} />
      </picture> : circuit?.mapImage && <img src={circuit.mapImage} alt={race.circuit_name + " layout"} />}
      <div>
        <p>{flag && <img src={`/flags/${flag}.svg`} alt={event?.country} />}Round {race.round} · {dateLabel(race.date)}</p>
        <h1>{race.race_name}</h1>
        <p>{circuit ? <a href={`#/circuits/${circuit.circuit_id}`}>{race.circuit_name}</a> : race.circuit_name} · {race.laps} laps</p>
      </div>
    </header>
    {classification.rows.length ? <>
      <Podium podium={classification.podium} />
      <RaceInsights race={classification} />
      <RaceChart key={race.round} race={classification} />
      <section className="cp-classification">
        <h2>Race classification</h2>
        <p className="cp-note">Grid minus finish for finishers with a valid grid slot. A dash means unavailable or ineligible.</p>
        <table className="cp-table cp-order" aria-label={race.race_name + " classification"}>
          <thead><tr>
            <th>Pos</th><th>Driver</th><th className="cp-desktop">Team</th>
            {["Grid", "Change", "Laps", "Time / gap"].map((text) => <th key={text} className="cp-desktop cp-num">{text}</th>)}
            <th className="cp-desktop">Status</th><th className="cp-num">Pts</th>
            <th className="cp-detail-cell" aria-label="Details" />
          </tr></thead>
          <tbody key={race.round}>{classification.rows.map((row) => <RaceRow key={row.number} row={row} />)}</tbody>
        </table>
        <p className="cp-note">Changes include strategy and retirements. They do not count overtakes. A zero grid does not confirm a pit-lane start.
          Lapped drivers can have recorded time gaps. Only the winner and runner-up determine the winning margin.</p>
      </section>
    </> : <p>No classification is available for this Grand Prix.</p>}
    {circuit?.attribution && !photo && <p className="cp-note">
      <a href={circuit.attribution.commonsUrl}>Circuit map</a> by {circuit.attribution.author} · <a href={circuit.attribution.licenseUrl}>{circuit.attribution.license}</a>
    </p>}
    <MediaCredits />
  </div>;
}
