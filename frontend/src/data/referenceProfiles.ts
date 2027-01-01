// Verified supplemental facts from the user-provided Phase 2 reference notes.
// Current championship positions, points, and wins deliberately do not live here.

export type TeamId =
  | "mercedes" | "ferrari" | "red_bull" | "mclaren" | "rb" | "alpine"
  | "haas" | "audi" | "williams" | "aston_martin" | "cadillac";

export type TeamReference = {
  id: TeamId;
  displayName: string;
};

export const teamReferences: Record<TeamId, TeamReference> = {
  mercedes: { id: "mercedes", displayName: "Mercedes" },
  ferrari: { id: "ferrari", displayName: "Ferrari" },
  red_bull: { id: "red_bull", displayName: "Red Bull Racing" },
  mclaren: { id: "mclaren", displayName: "McLaren" },
  rb: { id: "rb", displayName: "Racing Bulls" },
  alpine: { id: "alpine", displayName: "Alpine" },
  haas: { id: "haas", displayName: "Haas F1 Team" },
  audi: { id: "audi", displayName: "Audi" },
  williams: { id: "williams", displayName: "Williams" },
  aston_martin: { id: "aston_martin", displayName: "Aston Martin" },
  cadillac: { id: "cadillac", displayName: "Cadillac" },
};

const snapshotTeamIds: Record<string, TeamId> = {
  Mercedes: "mercedes", Ferrari: "ferrari", "Red Bull": "red_bull", McLaren: "mclaren",
  "RB F1 Team": "rb", "Alpine F1 Team": "alpine", "Haas F1 Team": "haas", Audi: "audi",
  Williams: "williams", "Aston Martin": "aston_martin", "Cadillac F1 Team": "cadillac",
};

export function teamIdFromSnapshot(team: string, constructorId?: string): TeamId | undefined {
  if (constructorId && Object.prototype.hasOwnProperty.call(teamReferences, constructorId)) return constructorId as TeamId;
  return snapshotTeamIds[team];
}
