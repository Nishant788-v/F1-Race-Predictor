import { ArrowRight, MapPin, Search } from "lucide-react";
import { useMemo, useState } from "react";
import { CircuitDiagram, CountryFlag } from "../components/MotorsportMedia";
import { PageHeader } from "../components/PageHeader";
import { circuitDetails, currentSeason } from "../data/projectData";
import type { CircuitDetail } from "../data/projectData";
import type { AppRoute } from "../types";

type DirectoryNavigationProps = {
  onNavigateRoute?: (route: AppRoute) => void;
};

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
