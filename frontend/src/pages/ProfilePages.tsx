import { AlertTriangle, ArrowLeft, ExternalLink, MapPin } from "lucide-react";
import type { AppRoute } from "../types";
import { CircuitDiagram, CountryFlag } from "../components/MotorsportMedia";
import { calendar, circuitDetails, completedRaces, currentSeason, formatDate } from "../data/projectData";

type ProfileNavigation = { onNavigateRoute: (route: AppRoute) => void };

export function NotFoundProfile({ label, onNavigateRoute }: { label: string } & ProfileNavigation) {
  return <section className="profile-not-found"><p className="kicker">Profile unavailable</p><h1>{label} not found</h1><p>The requested profile does not exist in the current 2026 snapshot.</p><button type="button" className="text-link" onClick={() => onNavigateRoute({ page: "overview" })}>Return home</button></section>;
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
