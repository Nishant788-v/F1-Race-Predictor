import { ArrowRight } from "lucide-react";
import type { CSSProperties } from "react";
import { DriverPortrait, TeamMark, teamColour } from "../components/MotorsportMedia";
import { PageHeader } from "../components/PageHeader";
import {
  additionalSnapshotDriversForTeam,
  currentConstructors,
  currentSeason,
  primaryDriversForTeam,
} from "../data/projectData";
import { teamProfileReferences } from "../data/referenceProfiles";
import type { AppRoute } from "../types";

type TeamsPageProps = {
  onNavigateRoute?: (route: AppRoute) => void;
};

export function TeamsPage({ onNavigateRoute }: TeamsPageProps) {
  const openTeam = (teamId: string) => {
    if (onNavigateRoute) onNavigateRoute({ page: "teams", teamId });
    else window.location.hash = `#/teams/${encodeURIComponent(teamId)}`;
  };

  const openDriver = (driverNumber: number) => {
    if (onNavigateRoute) onNavigateRoute({ page: "drivers", driverNumber });
    else window.location.hash = `#/drivers/${driverNumber}`;
  };

  return (
    <>
      <PageHeader
        eyebrow={`V0.4 constructor directory · ${currentSeason}`}
        title="Teams"
        description="All 11 Formula 1 constructors from the current championship snapshot. Select any team card for its dedicated constructor profile and 2026 driver lineup."
      />

      <section className="summary-strip" aria-label="Constructor championship summary">
        <div>
          <small>Constructors</small>
          <strong>{currentConstructors.length} teams</strong>
        </div>
        <div>
          <small>Leader</small>
          <strong>{currentConstructors[0] ? `${currentConstructors[0].display_name} (${currentConstructors[0].points} pts)` : "Unavailable"}</strong>
        </div>
        <div>
          <small>Season round</small>
          <strong>Round {currentConstructors[0]?.round ?? "—"}</strong>
        </div>
        <div>
          <small>Total team wins</small>
          <strong>{currentConstructors.reduce((sum, team) => sum + team.wins, 0)} wins</strong>
        </div>
      </section>

      <section className="team-directory" aria-label="Constructor directory">
        {currentConstructors.map((team) => {
          const primaryDrivers = primaryDriversForTeam(team.team_id);
          const additionalDrivers = additionalSnapshotDriversForTeam(team.team_id);
          const reference = teamProfileReferences[team.team_id];

          return (
            <article
              className="team-directory-card"
              style={{ "--team-colour": teamColour(team.display_name) } as CSSProperties}
              key={team.team_id}
            >
              <div className="team-directory-top">
                <div className="team-wordmark">
                  <span>{team.nationality} constructor</span>
                  <h2>
                    <a
                      href={`#/teams/${encodeURIComponent(team.team_id)}`}
                      className="team-card-title-link"
                      onClick={(event) => {
                        if (onNavigateRoute) {
                          event.preventDefault();
                          openTeam(team.team_id);
                        }
                      }}
                    >
                      {team.display_name}
                    </a>
                  </h2>
                  <small>{reference?.fullName ?? "Text brand treatment · verified logo not bundled"}</small>
                </div>
                <TeamMark team={team.display_name} />
              </div>

              <div className="team-directory-stats">
                <span>P{team.position}</span>
                <strong>
                  {team.points}
                  <i>PTS</i>
                </strong>
                <b>{team.wins} wins</b>
              </div>

              <div className="team-driver-list">
                {primaryDrivers.map((driver) => (
                  <button
                    type="button"
                    key={driver.number}
                    className="team-driver-chip"
                    onClick={() => openDriver(driver.number)}
                  >
                    <DriverPortrait name={driver.driver_name} number={driver.number} className="mini-portrait" />
                    <span>
                      <b>#{driver.number}</b> {driver.driver_name}
                    </span>
                    <small>P{driver.position} · {driver.points} pts</small>
                  </button>
                ))}
                {additionalDrivers.length ? (
                  <div className="team-additional-drivers">
                    <small className="team-extra-label">Additional in V0.4 snapshot</small>
                    <div className="team-additional-links">
                      {additionalDrivers.map((driver) => (
                        <button
                          type="button"
                          key={driver.number}
                          className="team-additional-chip"
                          onClick={() => openDriver(driver.number)}
                        >
                          <b>#{driver.number}</b> {driver.driver_name} <ArrowRight size={11} />
                        </button>
                      ))}
                    </div>
                  </div>
                ) : null}
              </div>

              <button
                type="button"
                className="text-link"
                onClick={() => openTeam(team.team_id)}
              >
                Team profile <ArrowRight size={13} />
              </button>
            </article>
          );
        })}
      </section>
    </>
  );
}
