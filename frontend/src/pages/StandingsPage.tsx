import { ArrowRight, Search, Trophy } from "lucide-react";
import { useMemo, useState } from "react";
import { PageHeader } from "../components/PageHeader";
import { TeamMark } from "../components/MotorsportMedia";
import { currentConstructors, driverStandings } from "../data/projectData";
import { teamIdFromSnapshot } from "../data/referenceProfiles";
import type { AppRoute } from "../types";

type StandingsKind = "drivers" | "constructors";
type StandingsRow = {
  position: number;
  label: string;
  detail: string;
  team: string;
  teamId?: string;
  driverNumber?: number;
  points: number;
  wins: number;
  season: string;
  round: string;
};

export function StandingsPage({
  kind,
  onNavigateRoute,
}: {
  kind: StandingsKind;
  onNavigateRoute?: (route: AppRoute) => void;
}) {
  const [query, setQuery] = useState("");
  const [team, setTeam] = useState("All teams");
  const [sortBy, setSortBy] = useState<"position" | "points" | "wins">("position");
  const isDrivers = kind === "drivers";

  const rows: StandingsRow[] = useMemo(
    () =>
      isDrivers
        ? driverStandings.map((row) => ({
            position: row.position,
            label: row.driver_name,
            detail: `${row.nationality} · #${row.number}`,
            team: row.team,
            teamId: teamIdFromSnapshot(row.team),
            driverNumber: row.number,
            points: row.points,
            wins: row.wins,
            season: row.season,
            round: row.round,
          }))
        : currentConstructors.map((row) => ({
            position: row.position,
            label: row.display_name,
            detail: row.nationality,
            team: row.display_name,
            teamId: row.team_id,
            points: row.points,
            wins: row.wins,
            season: row.season,
            round: row.round,
          })),
    [isDrivers],
  );

  const teams = useMemo(() => [...new Set(rows.map((row) => row.team))].sort(), [rows]);

  const filtered = useMemo(
    () =>
      rows
        .filter((row) => {
          const searchable = `${row.label} ${row.team} ${row.detail}`;
          return (
            searchable.toLowerCase().includes(query.toLowerCase()) &&
            (team === "All teams" || row.team === team)
          );
        })
        .slice()
        .sort((first, second) => {
          if (sortBy === "position") return first.position - second.position;
          return second[sortBy] - first[sortBy] || first.position - second.position;
        }),
    [query, rows, sortBy, team],
  );

  const openDriver = (driverNumber?: number) => {
    if (driverNumber === undefined) return;
    if (onNavigateRoute) onNavigateRoute({ page: "drivers", driverNumber });
    else window.location.hash = `#/drivers/${driverNumber}`;
  };

  const openTeam = (teamId?: string) => {
    if (!teamId) return;
    if (onNavigateRoute) onNavigateRoute({ page: "teams", teamId });
    else window.location.hash = `#/teams/${encodeURIComponent(teamId)}`;
  };

  const title = isDrivers ? "Driver standings" : "Constructor standings";
  const description = isDrivers
    ? "Official positions, points, wins and raw team labels from the generated Jolpica snapshot."
    : "Constructor positions, points and wins from the generated Jolpica snapshot.";

  return (
    <>
      <PageHeader eyebrow="V0.4 live data" title={title} description={description} />
      <section className="panel table-panel">
        <div className="toolbar">
          <label className="search-field">
            <Search size={16} />
            <input
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder={isDrivers ? "Search driver or team" : "Search constructor"}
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
            aria-label="Sort standings"
          >
            <option value="position">Sort: Position</option>
            <option value="points">Sort: Points</option>
            <option value="wins">Sort: Wins</option>
          </select>
        </div>
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>Pos.</th>
                <th>{isDrivers ? "Driver" : "Constructor"}</th>
                {isDrivers ? <th>Team</th> : null}
                <th>Points</th>
                <th>Wins</th>
                <th>Season / round</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((row) => (
                <tr key={`${row.position}-${row.label}`} className={row.position === 1 ? "leader-row" : ""}>
                  <td>
                    <span className="position-pill">
                      {row.position === 1 ? <Trophy size={13} /> : `P${row.position}`}
                    </span>
                  </td>
                  <td>
                    {isDrivers ? (
                      <button
                        type="button"
                        className="standings-entity-link"
                        onClick={() => openDriver(row.driverNumber)}
                      >
                        <strong>{row.label}</strong>
                        <small>{row.detail}</small>
                      </button>
                    ) : (
                      <button
                        className="constructor-link"
                        type="button"
                        onClick={() => openTeam(row.teamId)}
                      >
                        <TeamMark team={row.team} />
                        <span>
                          <strong>{row.label}</strong>
                          <small>{row.detail}</small>
                        </span>
                      </button>
                    )}
                  </td>
                  {isDrivers ? (
                    <td>
                      {row.teamId ? (
                        <button
                          type="button"
                          className="inline-entity-link"
                          onClick={() => openTeam(row.teamId)}
                        >
                          {row.team} <ArrowRight size={12} />
                        </button>
                      ) : (
                        <span>{row.team}</span>
                      )}
                    </td>
                  ) : null}
                  <td className="numeric">{row.points}</td>
                  <td className="numeric">{row.wins}</td>
                  <td>{row.season} / {row.round}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="data-note">
          {filtered.length} records shown. This interface reads existing V0.4 CSV data; it does not update it.
        </p>
      </section>
    </>
  );
}
