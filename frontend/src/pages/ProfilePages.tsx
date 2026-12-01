import { AlertTriangle, ArrowLeft, ArrowRight, ExternalLink, Flag, MapPin, Trophy } from "lucide-react";
import type { CSSProperties } from "react";
import type { AppRoute } from "../types";
import { CircuitDiagram, CountryFlag, DriverPortrait, NationalityFlag, TeamMark, teamColour } from "../components/MotorsportMedia";
import { additionalSnapshotDriversForTeam, calendar, circuitDetails, completedRaces, currentConstructors, currentDrivers, currentSeason, formatDate, primaryDriversForTeam } from "../data/projectData";
import { driverProfileReferences, teamProfileReferences } from "../data/referenceProfiles";

type ProfileNavigation = { onNavigateRoute: (route: AppRoute) => void };

export function NotFoundProfile({ label, onNavigateRoute }: { label: string } & ProfileNavigation) {
  return <section className="profile-not-found"><p className="kicker">Profile unavailable</p><h1>{label} not found</h1><p>The requested profile does not exist in the current 2026 snapshot.</p><button type="button" className="text-link" onClick={() => onNavigateRoute({ page: "overview" })}>Return home</button></section>;
}

export function DriverProfilePage({ driverNumber, onNavigateRoute }: { driverNumber: number } & ProfileNavigation) {
  const driver = currentDrivers.find((entry) => entry.number === driverNumber);
  if (!driver) return <NotFoundProfile label="Driver" onNavigateRoute={onNavigateRoute} />;
  const reference = driverProfileReferences[driver.number];
  const currentStats = [
    { label: "Position", value: `P${driver.position}` },
    { label: "Points", value: String(driver.points) },
    { label: "Wins", value: String(driver.wins) },
    { label: "Round", value: driver.round },
  ];

  return <>
    <div className="profile-return"><button type="button" onClick={() => onNavigateRoute({ page: "drivers" })}><ArrowLeft size={15} /> All drivers</button><span>2026 driver profile</span></div>
    <section className="driver-profile-page">
      <div className="driver-profile-image"><DriverPortrait name={driver.driver_name} number={driver.number} /></div>
      <div className="driver-profile-intro"><p className="kicker">{driver.nationality} <NationalityFlag nationality={driver.nationality} /></p><h1>{driver.driver_name}</h1><p className="driver-profile-number">#{driver.number}</p><button type="button" className="profile-team-link" onClick={() => onNavigateRoute({ page: "teams", teamId: driver.team_id })}><TeamMark team={driver.display_team} /> {driver.display_team} <ArrowRight size={15} /></button><p>Current championship position, points and wins are read from the V0.4 Jolpica standings snapshot.</p></div>
    </section>
    <section className="profile-stat-row" aria-label={`${driver.driver_name} current season statistics`}>{currentStats.map((stat) => <div key={stat.label}><small>{stat.label}</small><strong>{stat.value}</strong></div>)}</section>
    <section className="profile-content-grid">
      <article className="profile-editorial-copy"><p className="kicker">Profile</p><h2>{reference ? "Career story" : "Verified profile information"}</h2>{reference ? reference.biography.map((paragraph) => <p key={paragraph}>{paragraph}</p>) : <p>Current-season standings are available for this driver. Biography and career facts have not been added because a verified reference profile is not available in the supplied notes.</p>}{reference ? <><h3>Career highlights</h3><ul>{reference.highlights.map((highlight) => <li key={highlight}>{highlight}</li>)}</ul></> : null}</article>
      <aside className="profile-fact-panel"><p className="kicker">{reference ? "Career statistics" : "Current source"}</p>{reference ? <dl>{reference.careerStatistics.map((stat) => <div key={stat.label}><dt>{stat.label}</dt><dd>{stat.value}</dd></div>)}</dl> : <p>No verified career statistics are available in the reference notes for this profile.</p>}</aside>
    </section>
    {reference?.seasonDetailStatistics ? <section className="profile-detail-section"><div><p className="kicker">{currentSeason} season detail</p><h2>Validated supporting statistics</h2><p>These values are supplemental reference statistics. Championship position, points and wins above remain tied to the live V0.4 snapshot.</p></div><dl>{reference.seasonDetailStatistics.map((stat) => <div key={stat.label}><dt>{stat.label}</dt><dd>{stat.value}</dd></div>)}</dl></section> : null}
  </>;
}

export function TeamProfilePage({ teamId, onNavigateRoute }: { teamId: string } & ProfileNavigation) {
  const team = currentConstructors.find((entry) => entry.team_id === teamId);
  if (!team) return <NotFoundProfile label="Team" onNavigateRoute={onNavigateRoute} />;
  const reference = teamProfileReferences[team.team_id];
  const primaryDrivers = primaryDriversForTeam(team.team_id);
  const additionalDrivers = additionalSnapshotDriversForTeam(team.team_id);
  const seasonStats = [
    { label: "Position", value: `P${team.position}` },
    { label: "Points", value: String(team.points) },
    { label: "Wins", value: String(team.wins) },
    { label: "Round", value: team.round },
  ];

  return <>
    <div className="profile-return"><button type="button" onClick={() => onNavigateRoute({ page: "teams" })}><ArrowLeft size={15} /> All teams</button><span>2026 constructor profile</span></div>
    <section className="team-profile-page" style={{ "--team-colour": teamColour(team.display_name) } as CSSProperties}>
      <div className="team-profile-visual"><Flag size={29} /><small>Team visual fallback</small><strong>{team.display_name}</strong><span>No verified team car or hero image is bundled with this project.</span></div>
      <div className="team-profile-intro"><p className="kicker">{team.nationality} constructor</p><h1>{reference?.fullName ?? team.display_name}</h1><p>{team.display_name} is currently ranked P{team.position} in the {currentSeason} constructor championship.</p><div className="team-current-summary"><Trophy size={17} /><span>{team.points} points · {team.wins} wins</span></div></div>
    </section>
    <section className="profile-stat-row" aria-label={`${team.display_name} season statistics`}>{seasonStats.map((stat) => <div key={stat.label}><small>{stat.label}</small><strong>{stat.value}</strong></div>)}</section>
    <section className="team-lineup-section">
      <div className="section-heading"><div><p className="kicker">2026 reference lineup</p><h2>Drivers</h2></div><span>{primaryDrivers.length} primary drivers</span></div>
      <div className="team-lineup-grid">
        {primaryDrivers.map((driver) => (
          <button type="button" key={driver.number} onClick={() => onNavigateRoute({ page: "drivers", driverNumber: driver.number })}>
            <DriverPortrait name={driver.driver_name} number={driver.number} />
            <span>
              <b>#{driver.number}</b>
              <strong>{driver.driver_name}</strong>
              <small><NationalityFlag nationality={driver.nationality} /> {driver.nationality} · P{driver.position} · {driver.points} pts</small>
              <em>Driver profile <ArrowRight size={13} /></em>
            </span>
          </button>
        ))}
      </div>
      {additionalDrivers.length ? (
        <div className="team-additional-block">
          <div className="team-additional-head">
            <p className="kicker">Additional V0.4 snapshot entries</p>
            <span>{additionalDrivers.length} additional classified {additionalDrivers.length === 1 ? "driver" : "drivers"}</span>
          </div>
          <div className="team-lineup-grid team-lineup-additional">
            {additionalDrivers.map((driver) => (
              <button type="button" key={driver.number} onClick={() => onNavigateRoute({ page: "drivers", driverNumber: driver.number })}>
                <DriverPortrait name={driver.driver_name} number={driver.number} />
                <span>
                  <b>#{driver.number} · Snapshot reserve / round entry</b>
                  <strong>{driver.driver_name}</strong>
                  <small><NationalityFlag nationality={driver.nationality} /> {driver.nationality} · P{driver.position} · {driver.points} pts</small>
                  <em>Driver profile <ArrowRight size={13} /></em>
                </span>
              </button>
            ))}
          </div>
        </div>
      ) : null}
    </section>
    <section className="profile-content-grid team-information-grid"><article className="profile-editorial-copy"><p className="kicker">Team information</p><h2>{reference ? "Verified team record" : "Reference availability"}</h2>{reference ? <p>{reference.history}</p> : <p>Current championship data and the supplied 2026 lineup are available. Additional team history and technical facts have not been added without a verified reference source.</p>}</article><aside className="profile-fact-panel"><p className="kicker">{reference ? "Team details" : "Current source"}</p>{reference ? <dl>{reference.information.map((fact) => <div key={fact.label}><dt>{fact.label}</dt><dd>{fact.value}</dd></div>)}</dl> : <p>Position, points and wins above are from the V0.4 Jolpica snapshot.</p>}</aside></section>
    {reference ? <section className="profile-detail-section"><div><p className="kicker">{currentSeason} season detail</p><h2>Validated supporting statistics</h2><p>Championship position, total points and wins remain tied to the V0.4 constructor snapshot.</p></div><dl>{reference.seasonDetailStatistics.map((stat) => <div key={stat.label}><dt>{stat.label}</dt><dd>{stat.value}</dd></div>)}</dl></section> : null}
  </>;
}

export function CircuitProfilePage({ circuitId, onNavigateRoute }: { circuitId: number } & ProfileNavigation) {
  const circuit = circuitDetails.find((entry) => entry.circuit_id === circuitId);
  if (!circuit) return <NotFoundProfile label="Circuit" onNavigateRoute={onNavigateRoute} />;

  const calendarRace = circuit.round !== null
    ? calendar.find((entry) => entry.round === circuit.round)
    : undefined;
  const completedRace = circuit.round !== null
    ? completedRaces.find((entry) => entry.round === circuit.round)
    : undefined;

  const summaryMetrics = [
    { label: "Track length", value: `${circuit.track_length_km.toFixed(3)} km` },
    { label: "Turns", value: circuit.turns !== null ? String(circuit.turns) : "Unavailable" },
    { label: "Race laps", value: String(circuit.number_of_laps) },
    { label: "Race distance", value: `${circuit.race_distance_km.toFixed(3)} km` },
  ];

  const specificationFacts = [
    { label: "Official circuit name", value: circuit.circuit_name },
    { label: "Grand Prix / event", value: circuit.grandPrixName },
    { label: "Location", value: `${circuit.location}, ${circuit.country}` },
    { label: "Circuit type", value: circuit.circuitTypeLabel },
    { label: "First Grand Prix", value: circuit.first_grand_prix ? String(circuit.first_grand_prix) : "Unavailable" },
    {
      label: "Fastest race lap record",
      value: circuit.lapRecord
        ? `${circuit.lapRecord.time} — ${circuit.lapRecord.driver} (${circuit.lapRecord.year})`
        : "Unavailable",
    },
    ...(calendarRace
      ? [{ label: `${currentSeason} calendar date`, value: `Round ${calendarRace.round} · ${formatDate(calendarRace.date)}` }]
      : []),
    ...(completedRace
      ? [{ label: `${currentSeason} snapshot winner`, value: `${completedRace.winner} (${completedRace.winning_team})` }]
      : []),
  ];

  return (
    <>
      <div className="profile-return">
        <button type="button" onClick={() => onNavigateRoute({ page: "circuits" })}>
          <ArrowLeft size={15} /> All circuits
        </button>
        <span>2026 circuit specification</span>
      </div>

      <section className="circuit-profile-hero">
        <div className="circuit-profile-media">
          <CircuitDiagram
            name={circuit.circuit_name}
            location={circuit.location}
            image={circuit.mapImage}
            className="circuit-detail-diagram"
          />
        </div>
        <div className="circuit-profile-intro">
          <p className="kicker">
            Circuit #{circuit.circuit_id.toString().padStart(2, "0")}
            {circuit.round !== null ? ` · Round ${circuit.round}` : ""}
            {circuit.circuitType ? ` · ${circuit.circuitType}` : ""}
          </p>
          <h1>{circuit.circuit_name}</h1>
          <p className="circuit-profile-gp">{circuit.grandPrixName}</p>
          <p className="circuit-profile-location">
            <MapPin size={15} /> {circuit.location}, {circuit.country} <CountryFlag country={circuit.country} />
          </p>
          {circuit.note ? (
            <div className="circuit-note-banner">
              <AlertTriangle size={16} />
              <span>{circuit.note}</span>
            </div>
          ) : (
            <p className="circuit-profile-summary">
              Core distance, lap count, and debut year are read from the preserved V0.3 circuits.csv file, paired with verified circuit configuration and fastest-lap record metadata.
            </p>
          )}
        </div>
      </section>

      <section className="profile-stat-row" aria-label={`${circuit.circuit_name} key measurements`}>
        {summaryMetrics.map((metric) => (
          <div key={metric.label}>
            <small>{metric.label}</small>
            <strong>{metric.value}</strong>
          </div>
        ))}
      </section>

      <section className="profile-content-grid">
        <article className="profile-editorial-copy">
          <p className="kicker">Technical &amp; event data</p>
          <h2>Circuit specifications</h2>
          <dl className="circuit-spec-list">
            {specificationFacts.map((fact) => (
              <div key={fact.label}>
                <dt>{fact.label}</dt>
                <dd>{fact.value}</dd>
              </div>
            ))}
          </dl>
        </article>

        <aside className="profile-fact-panel">
          <p className="kicker">Provenance &amp; attribution</p>
          <dl>
            <div>
              <dt>Circuit metrics</dt>
              <dd>Preserved V0.3 circuits.csv</dd>
            </div>
            <div>
              <dt>Event calendar</dt>
              <dd>V0.4 race_calendar.csv &amp; 2026 schedule PDF</dd>
            </div>
            {circuit.attribution ? (
              <>
                <div>
                  <dt>Diagram file</dt>
                  <dd>{circuit.attribution.fileName}</dd>
                </div>
                <div>
                  <dt>Author</dt>
                  <dd>{circuit.attribution.author}</dd>
                </div>
                <div>
                  <dt>License</dt>
                  <dd>
                    <a
                      href={circuit.attribution.licenseUrl}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-entity-link"
                    >
                      {circuit.attribution.license} <ExternalLink size={12} />
                    </a>
                  </dd>
                </div>
              </>
            ) : (
              <div>
                <dt>Diagram asset</dt>
                <dd>Unavailable</dd>
              </div>
            )}
          </dl>
          {circuit.attribution ? (
            <a
              href={circuit.attribution.commonsUrl}
              target="_blank"
              rel="noreferrer"
              className="text-link circuit-source-link"
            >
              View Wikimedia Commons source <ExternalLink size={13} />
            </a>
          ) : null}
        </aside>
      </section>
    </>
  );
}
