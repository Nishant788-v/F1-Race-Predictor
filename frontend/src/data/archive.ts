import rawResults from "../../../data/historical/driver_race_results.csv?raw";
import rawFeatures from "../../../data/features/circuit_features.csv?raw";
import { calendar, currentSeason, parseCsv, resultsByRound } from "./projectData";
import { classifyRace } from "./competition";

export const eventKey = (season: string, round: number) => `${season}/${round}`;
export const resultsUrl = (event: { season: string; round: number }) => "#/results/" + eventKey(event.season, event.round);
type Fields = Record<string, string>;
const identity = (r: Fields) => eventKey(r.season, Number(r.round)) + "/" + r.driver_id;
const optional = (s: string) => s === "" ? null : Number(s);

// Use the published pre-race features only for the matching driver, event and constructor.
export function readArchive(results: Fields[], features: Fields[]) {
  const lookup = new Map(features.map((row) => [identity(row), row]));
  if (lookup.size !== features.length) throw Error("Duplicate circuit feature");
  const events = new Map<string, Fields[]>();
  const drivers = new Set<string>();
  for (const row of results) {
    const key = identity(row);
    if (drivers.has(key)) throw Error("Duplicate result " + key);
    drivers.add(key);
    const feature = lookup.get(key);
    if (!feature || ["race_date", "race_name", "circuit_id", "constructor_id", "driver_name"].some((k) => row[k] !== feature[k])) {
      throw Error("Inconsistent circuit history " + key);
    }
    const id = eventKey(row.season, Number(row.round));
    const rows = events.get(id) ?? [];
    if (rows.length && ["race_date", "race_name", "circuit_id"].some((k) => rows[0][k] !== row[k])) {
      throw Error("Inconsistent race identity " + id);
    }
    rows.push(row);
    events.set(id, rows);
  }
  if (drivers.size !== features.length) throw Error("Unmatched circuit features");
  return Array.from(events, ([id, rows]) => {
    const first = rows[0];
    const classification = classifyRace(rows.map((r) => {
      const f = lookup.get(identity(r))!;
      return {
        driverId: r.driver_id, teamId: r.constructor_id, number: Number(r.car_number), team: r.constructor_name,
        driver_name: r.driver_name, position: Number(r.finish_position), positionText: r.position_text,
        laps: Number(r.laps), points: Number(r.points), time: r.finish_time, status: r.status, grid: Number(r.grid),
        prior: {
          count: Number(f.circuit_prior_races_count), finish: optional(f.circuit_avg_finish),
          points: optional(f.circuit_avg_points), wins: optional(f.circuit_wins), podiums: optional(f.circuit_podiums),
          gain: optional(f.circuit_avg_positions_gained), teamPoints: optional(f.team_circuit_avg_points),
          teamCount: Number(f.team_circuit_prior_races_count),
        },
      };
    }));
    return {
      id, season: first.season, round: Number(first.round), date: first.race_date,
      circuitId: first.circuit_id, name: first.race_name, classification,
      laps: classification.rows.find((entry) => entry.position === 1)?.laps,
    };
  }).sort((a,b) => a.season.localeCompare(b.season) || a.round - b.round);
}

export const races = readArchive(parseCsv(rawResults), parseCsv(rawFeatures));
export type Race = typeof races[number];
export type Result = Race["classification"]["rows"][number];
// Shared references for linking race coverage without relying on names, car numbers or a current roster.
export function raceSubjects(race: Race) {
  return {
    season: race.season, eventId: race.id, circuitId: race.circuitId,
    driverIds: new Set(race.classification.rows.map((r) => r.driverId)),
    constructorIds: new Set(race.classification.rows.map((r) => r.teamId)),
  };
}

// Use the snapshot only to report conflicts. Its grid never replaces an archive value.
export function gridDifferences(event: Race) {
  if (event.season !== currentSeason) return [];
  const saved = resultsByRound[event.round] ?? [];
  return event.classification.rows.flatMap((row) => {
    const other = saved.find((r) => r.number === row.number && r.driver_name === row.driver_name);
    return other && row.grid !== other.grid
      ? [{ driverId: row.driverId, name: row.driver_name, archive: row.grid, snapshot: other.grid }]
      : [];
  });
}

export const raceIndex = new Map(races.map((r) => [r.id, r]));
export const seasons = [...new Set([...races, ...calendar].map((r) => r.season))].sort().reverse();
export const drivers = new Map(races.flatMap((r) => r.classification.rows.map((row) => [row.driverId, row.driver_name] as const)));

// A calendar entry can exist without a classification. Do not infer a future race from missing results.
export function schedule(season = currentSeason) {
  const entries = new Map(races.filter((r) => r.season === season).map((r) =>
    [r.id, { id: r.id, season, round: r.round, name: r.name, date: r.date, circuitId: r.circuitId, result: r as Race | undefined }]));
  for (const item of calendar.filter((r) => r.season === season)) {
    const id = eventKey(season, item.round);
    if (!entries.has(id)) entries.set(id, { id, season, round: item.round, name: item.race_name,
      date: item.date, circuitId: item.circuit_id, result: undefined });
  }
  return [...entries.values()].sort((a,b) => a.date.localeCompare(b.date) || a.round - b.round);
}

export function eventStatus(hasResults: boolean, date: string, today = new Date().toISOString().slice(0,10)) {
  if (hasResults) return "Completed";
  return date > today ? "Scheduled" : date === today ? "Race day" : "Results unavailable";
}

function mean(values: number[]) {
  return values.length ? values.reduce((sum, n) => sum + n, 0) / values.length : null;
}

// Descriptive totals include the selected race. Keep missing grids and retirements out of net gains.
export function performanceAt(events: Race[], id: string, byTeam = false) {
  const appearances = events.map((r) => r.classification.rows.filter((entry) =>
    (byTeam ? entry.teamId : entry.driverId) === id)).filter((group) => group.length);
  const rows = appearances.flat();
  const starts = rows.filter((row) => row.state !== "DNS");
  const grids = starts.flatMap((row) => row.gridSlot ?? []);
  const finishes = rows.filter((row) => row.finished).map((row) => row.position);
  const gains = rows.flatMap((row) => row.change ?? []);
  const dnfs = rows.filter((row) => row.state === "DNF").length;
  return {
    count: appearances.length, starts: starts.length, gridCount: grids.length, finishCount: finishes.length,
    wins: finishes.filter((n) => n === 1).length, podiums: finishes.filter((n) => n <= 3).length,
    best: finishes.length ? Math.min(...finishes) : null, grid: mean(grids),
    finish: mean(appearances.map((group) => mean(group.map((r) => r.position))!)),
    points: mean(appearances.map((group) => group.reduce((sum,r) => sum + r.points, 0))),
    gain: mean(gains), gainCount: gains.length, retirement: starts.length ? dnfs / starts.length : null,
  };
}

export function gapSeconds(row: Result) {
  if (row.state !== "Finished") return null;
  if (row.position === 1) return 0;
  const gap = /^\+(?:(\d+):)?(\d+(?:\.\d+)?)$/.exec(row.time);
  return gap ? Number(gap[1] ?? 0) * 60 + Number(gap[2]) : null;
}
