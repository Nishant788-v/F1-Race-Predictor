import { ArrowRight, MapPin, Search, Trophy } from "lucide-react";
import { useMemo, useState } from "react";
import { CircuitDiagram, CountryFlag, DriverPortrait, NationalityFlag, TeamMark } from "../components/MotorsportMedia";
import { PageHeader } from "../components/PageHeader";
import { circuitDetails, currentConstructors, currentDrivers, currentSeason, localDrivers } from "../data/projectData";
import type { CircuitDetail } from "../data/projectData";
import type { AppRoute } from "../types";

type DirectoryNavigationProps = {
  onNavigateRoute?: (route: AppRoute) => void;
};

export function DriversPage({ onNavigateRoute }: DirectoryNavigationProps) {
  const [query, setQuery] = useState("");
  const [team, setTeam] = useState("All teams");
  const [championsOnly, setChampionsOnly] = useState(false);
  const [sortBy, setSortBy] = useState<"position" | "points" | "wins" | "name">("position");

  const teams = useMemo(
    () => [...new Set(currentDrivers.map((driver) => driver.display_team))].sort(),
    [],
  );

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return currentDrivers
      .filter((driver) => {
        const matchesQuery =
          !q ||
          `${driver.driver_name} ${driver.display_team} ${driver.team} ${driver.nationality} #${driver.number} ${driver.code}`
            .toLowerCase()
            .includes(q);
        const matchesTeam = team === "All teams" || driver.display_team === team;
        const matchesChampion = !championsOnly || (driver.career_titles ?? 0) > 0;
        return matchesQuery && matchesTeam && matchesChampion;
      })
      .slice()
      .sort((first, second) => {
        if (sortBy === "name") return first.driver_name.localeCompare(second.driver_name);
        if (sortBy === "points") return second.points - first.points || first.position - second.position;
        if (sortBy === "wins") return second.wins - first.wins || second.points - first.points || first.position - second.position;
        return first.position - second.position;
      });
  }, [championsOnly, query, sortBy, team]);

  const leader = currentDrivers[0];
  const worldChampionCount = localDrivers.filter((driver) => driver.world_championships > 0).length;
  const openDriver = (driverNumber: number) => {
    if (onNavigateRoute) onNavigateRoute({ page: "drivers", driverNumber });
    else window.location.hash = `#/drivers/${driverNumber}`;
  };
  const openTeam = (teamId: AppRoute["teamId"]) => {
    if (!teamId) return;
    if (onNavigateRoute) onNavigateRoute({ page: "teams", teamId });
    else window.location.hash = `#/teams/${encodeURIComponent(teamId)}`;
  };

  return (
    <>
      <PageHeader
        eyebrow={`V0.4 driver directory · ${currentSeason}`}
        title="Drivers"
        description="All 25 classified drivers from the V0.4 Jolpica standings snapshot. Select any driver card to open their full profile."
      />

      <section className="summary-strip" aria-label="Driver championship summary">
        <div>
          <small>Classified drivers</small>
          <strong>{currentDrivers.length} drivers</strong>
        </div>
        <div>
          <small>Constructors</small>
          <strong>{currentConstructors.length} teams</strong>
        </div>
        <div>
          <small>Points leader</small>
          <strong>{leader ? `${leader.driver_name} (${leader.points} pts)` : "Unavailable"}</strong>
        </div>
        <div>
          <small>World Champions (local context)</small>
          <strong>{worldChampionCount} champions</strong>
        </div>
      </section>

      <section className="panel table-panel">
        <div className="toolbar">
          <label className="search-field">
            <Search size={16} />
            <input
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="Search driver, number, team or nationality"
            />
          </label>
          <select value={team} onChange={(event) => setTeam(event.target.value)} aria-label="Filter by team">
            <option>All teams</option>
            {teams.map((entry) => (
              <option key={entry}>{entry}</option>
            ))}
          </select>
          <select
            value={sortBy}
            onChange={(event) => setSortBy(event.target.value as typeof sortBy)}
            aria-label="Sort drivers"
          >
            <option value="position">Sort: Position</option>
            <option value="points">Sort: Points</option>
            <option value="wins">Sort: Wins</option>
            <option value="name">Sort: Name</option>
          </select>
          <button
            type="button"
            className={`filter-toggle ${championsOnly ? "filter-active" : ""}`}
            onClick={() => setChampionsOnly((current) => !current)}
            aria-pressed={championsOnly}
          >
            <Trophy size={13} /> World Champions
          </button>
        </div>

        {filtered.length ? (
          <div className="driver-grid">
            {filtered.map((driver) => (
              <article className="driver-card editorial-driver-card" key={`${driver.number}-${driver.driver_name}`}>
                <a
                  href={`#/drivers/${driver.number}`}
                  className="driver-card-media-link"
                  aria-label={`Open ${driver.driver_name} profile`}
                  onClick={(event) => {
                    if (onNavigateRoute) {
                      event.preventDefault();
                      openDriver(driver.number);
                    }
                  }}
                >
                  <DriverPortrait name={driver.driver_name} number={driver.number} />
                </a>
                <div className="driver-card-content">
                  <div className="driver-card-top">
                    <span>P{driver.position} · #{driver.number}</span>
                    <NationalityFlag nationality={driver.nationality} />
                  </div>
                  <h2>
                    <a
                      href={`#/drivers/${driver.number}`}
                      className="driver-card-title-link"
                      onClick={(event) => {
                        if (onNavigateRoute) {
                          event.preventDefault();
                          openDriver(driver.number);
                        }
                      }}
                    >
                      {driver.driver_name}
                    </a>
                  </h2>
                  <p>
                    <TeamMark team={driver.display_team} />
                    <button
                      type="button"
                      className="inline-entity-link"
                      onClick={() => openTeam(driver.team_id)}
                    >
                      {driver.display_team}
                    </button>
                  </p>
                  <small>{driver.nationality}{driver.career_titles ? ` · ${driver.career_titles}x WDC` : ""}</small>
                  <dl>
                    <div>
                      <dt>Points</dt>
                      <dd>{driver.points}</dd>
                    </div>
                    <div>
                      <dt>Wins</dt>
                      <dd>{driver.wins}</dd>
                    </div>
                  </dl>
                  <button
                    type="button"
                    className="text-link"
                    onClick={() => openDriver(driver.number)}
                  >
                    Driver profile <ArrowRight size={13} />
                  </button>
                </div>
              </article>
            ))}
          </div>
        ) : (
          <div className="empty-state">No drivers matched the current search or filters.</div>
        )}
      </section>
    </>
  );
}

export function CircuitsPage({ onNavigateRoute }: DirectoryNavigationProps) {
  const [query, setQuery] = useState("");
  const [country, setCountry] = useState("All countries");
  const [circuitType, setCircuitType] = useState("All types");
  const [sortBy, setSortBy] = useState<"id" | "length-desc" | "length-asc" | "turns-desc" | "name" | "first-gp">("id");

  const countries = useMemo(
    () => [...new Set(circuitDetails.map((circuit) => circuit.country))].sort(),
    [],
  );

  const types = useMemo(
    () => [...new Set(circuitDetails.map((circuit) => circuit.circuitType).filter((value): value is NonNullable<typeof value> => Boolean(value)))].sort(),
    [],
  );

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return circuitDetails
      .filter((circuit) => {
        const matchesQuery =
          !q ||
          `${circuit.circuit_name} ${circuit.grandPrixName} ${circuit.location} ${circuit.country} ${circuit.circuitTypeLabel}`
            .toLowerCase()
            .includes(q);
        const matchesCountry = country === "All countries" || circuit.country === country;
        const matchesType = circuitType === "All types" || circuit.circuitType === circuitType;
        return matchesQuery && matchesCountry && matchesType;
      })
      .slice()
      .sort((first, second) => {
        if (sortBy === "length-desc") return second.track_length_km - first.track_length_km || first.circuit_name.localeCompare(second.circuit_name);
        if (sortBy === "length-asc") return first.track_length_km - second.track_length_km || first.circuit_name.localeCompare(second.circuit_name);
        if (sortBy === "turns-desc") return (second.turns ?? -1) - (first.turns ?? -1) || first.circuit_name.localeCompare(second.circuit_name);
        if (sortBy === "name") return first.circuit_name.localeCompare(second.circuit_name);
        if (sortBy === "first-gp") return first.first_grand_prix - second.first_grand_prix || first.circuit_name.localeCompare(second.circuit_name);
        return first.circuit_id - second.circuit_id;
      });
  }, [circuitType, country, query, sortBy]);

  const longest = useMemo(
    () => circuitDetails.reduce<CircuitDetail | undefined>((best, cur) => (!best || cur.track_length_km > best.track_length_km ? cur : best), undefined),
    [],
  );
  const shortest = useMemo(
    () => circuitDetails.reduce<CircuitDetail | undefined>((best, cur) => (!best || cur.track_length_km < best.track_length_km ? cur : best), undefined),
    [],
  );
  const averageLength = useMemo(
    () => (circuitDetails.length ? circuitDetails.reduce((sum, cur) => sum + cur.track_length_km, 0) / circuitDetails.length : 0),
    [],
  );

  const openCircuit = (circuitId: number) => {
    if (onNavigateRoute) onNavigateRoute({ page: "circuits", circuitId });
    else window.location.hash = `#/circuits/${circuitId}`;
  };

  return (
    <>
      <PageHeader
        eyebrow="V0.3 circuit dataset · 2026 calendar"
        title="Circuits"
        description="All 23 circuits from the preserved circuits.csv dataset with verified track layouts, turn counts, circuit types, lap records, and calendar provenance."
      />

      <section className="summary-strip" aria-label="Circuit dataset summary">
        <div>
          <small>Total circuits</small>
          <strong>{circuitDetails.length} circuits · {countries.length} countries</strong>
        </div>
        <div>
          <small>Average track length</small>
          <strong>{averageLength.toFixed(3)} km</strong>
        </div>
        <div>
          <small>Longest circuit</small>
          <strong>{longest ? `${longest.circuit_name} (${longest.track_length_km.toFixed(3)} km)` : "Unavailable"}</strong>
        </div>
        <div>
          <small>Shortest circuit</small>
          <strong>{shortest ? `${shortest.circuit_name} (${shortest.track_length_km.toFixed(3)} km)` : "Unavailable"}</strong>
        </div>
      </section>

      <section className="panel table-panel">
        <div className="toolbar">
          <label className="search-field">
            <Search size={16} />
            <input
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="Search circuit, Grand Prix, location or country"
            />
          </label>
          <select value={country} onChange={(event) => setCountry(event.target.value)} aria-label="Filter by country">
            <option>All countries</option>
            {countries.map((entry) => (
              <option key={entry}>{entry}</option>
            ))}
          </select>
          <select value={circuitType} onChange={(event) => setCircuitType(event.target.value)} aria-label="Filter by circuit type">
            <option>All types</option>
            {types.map((entry) => (
              <option key={entry}>{entry}</option>
            ))}
          </select>
          <select
            value={sortBy}
            onChange={(event) => setSortBy(event.target.value as typeof sortBy)}
            aria-label="Sort circuits"
          >
            <option value="id">Sort: Calendar order</option>
            <option value="length-desc">Sort: Longest first</option>
            <option value="length-asc">Sort: Shortest first</option>
            <option value="turns-desc">Sort: Most turns</option>
            <option value="name">Sort: Name</option>
            <option value="first-gp">Sort: First Grand Prix</option>
          </select>
        </div>

        {filtered.length ? (
          <div className="circuit-grid">
            {filtered.map((circuit) => (
              <article className="circuit-card editorial-circuit-card" key={circuit.circuit_id}>
                <div className="circuit-card-top">
                  <span>
                    #{circuit.circuit_id.toString().padStart(2, "0")}
                    {circuit.round !== null ? ` · R${circuit.round.toString().padStart(2, "0")}` : ""}
                  </span>
                  <div className="circuit-card-badges">
                    {circuit.circuitType ? <em className="circuit-type-pill">{circuit.circuitType}</em> : null}
                    <CountryFlag country={circuit.country} />
                  </div>
                </div>

                <a
                  href={`#/circuits/${circuit.circuit_id}`}
                  className="circuit-card-media-link"
                  aria-label={`Open ${circuit.circuit_name} specification`}
                  onClick={(event) => {
                    if (onNavigateRoute) {
                      event.preventDefault();
                      openCircuit(circuit.circuit_id);
                    }
                  }}
                >
                  <CircuitDiagram
                    name={circuit.circuit_name}
                    location={circuit.location}
                    image={circuit.mapImage}
                    className="circuit-card-diagram"
                  />
                </a>

                <p className="circuit-card-gp">{circuit.grandPrixName}</p>
                <h2>
                  <a
                    href={`#/circuits/${circuit.circuit_id}`}
                    className="circuit-card-title-link"
                    onClick={(event) => {
                      if (onNavigateRoute) {
                        event.preventDefault();
                        openCircuit(circuit.circuit_id);
                      }
                    }}
                  >
                    {circuit.circuit_name}
                  </a>
                </h2>
                <p className="circuit-card-location">
                  <MapPin size={14} /> {circuit.location}, {circuit.country}
                </p>

                <dl>
                  <div>
                    <dt>Length</dt>
                    <dd>{circuit.track_length_km.toFixed(3)} km</dd>
                  </div>
                  <div>
                    <dt>Turns</dt>
                    <dd>{circuit.turns ?? "Unavailable"}</dd>
                  </div>
                  <div>
                    <dt>Laps</dt>
                    <dd>{circuit.number_of_laps}</dd>
                  </div>
                  <div>
                    <dt>Lap record</dt>
                    <dd>{circuit.lapRecord ? `${circuit.lapRecord.time} (${circuit.lapRecord.year})` : "Unavailable"}</dd>
                  </div>
                </dl>

                {circuit.circuit_id === 16 ? (
                  <small className="circuit-anomaly-hint">
                    2026 calendar anomaly: titled &ldquo;Bahrain Grand Prix in Malaysia&rdquo;, held at Sepang in Malaysia.
                  </small>
                ) : null}

                <button
                  type="button"
                  className="text-link"
                  onClick={() => openCircuit(circuit.circuit_id)}
                >
                  Circuit profile <ArrowRight size={13} />
                </button>
              </article>
            ))}
          </div>
        ) : (
          <div className="empty-state">No circuits matched the current search or filters.</div>
        )}
      </section>
    </>
  );
}
