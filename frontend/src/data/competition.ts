import type { ResultRow } from "./projectData";

// The published positions already include tie-breaks. Compute distances before filtering or sorting.
export function championshipGaps<T extends { position: number; points: number }>(standings: readonly T[]) {
  const ordered = [...standings].sort((a, b) => a.position - b.position);
  return ordered.map((entry, index) => ({
    ...entry,
    deficit: ordered[0].points - entry.points,
    previous: index ? ordered[index - 1].points - entry.points : null,
  }));
}

// Mirror feature_common.py. An unfamiliar status must not silently become a retirement.
const retirements = new Set([
  "Accident", "Collision", "Collision damage", "Cooling system", "Differential",
  "Engine", "Front wing", "Fuel leak", "Fuel pressure", "Fuel pump", "Gearbox",
  "Hydraulics", "Mechanical", "Oil leak", "Power Unit", "Power loss", "Retired",
  "Spun off", "Suspension", "Turbo", "Undertray", "Vibrations", "Water leak",
  "Water pressure", "Water pump",
]);

function resultStatus(status: string) {
  if (status === "Finished") return "Finished";
  if (status === "Lapped" || /^\+[1-9]\d* Laps?$/.test(status)) return "Lapped";
  if (["Did not start", "Withdrew", "DNS"].includes(status)) return "DNS";
  if (["Disqualified", "DSQ"].includes(status)) return "DSQ";
  if (retirements.has(status) || status === "DNF") return "DNF";
  return status || "Unknown";
}

export function classifyRace<T extends ResultRow>(entries: readonly T[]) {
  const rows = [...entries].sort((a, b) => a.position - b.position).map((entry) => {
    const state = resultStatus(entry.status);
    const finished = (state === "Finished" || state === "Lapped") &&
      Number.isInteger(entry.position) && entry.position > 0;
    const gridSlot = Number.isInteger(entry.grid) && entry.grid >= 1 && entry.grid <= entries.length
      ? entry.grid : null;
    // Historical classifications can mark a lapped car with a non-numeric result.
    const classified = !("positionText" in entry) || /^\d+$/.test(String(entry.positionText));
    const change = finished && classified && gridSlot !== null ? gridSlot - entry.position : null;
    return { ...entry, state, finished, gridSlot, change };
  });
  const scores = new Map<string, number>();
  for (const row of rows) {
    scores.set(row.team, (scores.get(row.team) ?? 0) + row.points);
  }
  const teams = Array.from(scores, ([team, points]) => ({ team, points }))
    .sort((a, b) => b.points - a.points);
  const comparable = rows.flatMap(({ change }) => change === null ? [] : [change]);
  const gain = Math.max(0, ...comparable);
  const loss = Math.min(0, ...comparable);
  const podium = rows.filter((row) => row.finished && row.position <= 3);
  const runnerUp = podium.find((row) => row.position === 2);
  const margin = runnerUp?.state === "Finished" && /^\+\d+(\.\d+)?$/.test(runnerUp.time)
    ? runnerUp.time.slice(1) + "s" : null;

  return {
    rows, teams, podium, margin,
    gainers: gain ? rows.filter((row) => row.change === gain) : [],
    losers: loss ? rows.filter((row) => row.change === loss) : [],
    leaders: teams.every((team) => Number.isFinite(team.points))
      ? teams.filter((team) => team.points === teams[0].points) : [],
    finishes: rows.filter((row) => row.finished).length,
    retirements: rows.filter((row) => row.state === "DNF").length,
  };
}

export type Classification = ReturnType<typeof classifyRace>;
export type ClassifiedDriver = Classification["rows"][number];
