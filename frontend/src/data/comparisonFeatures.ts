import raw from "../../../data/features/combined_features.csv?pre-race";
import { parseCsv } from "./csv";
import { races, type Race, type Result } from "./archive";

type Fields = Record<string,string>;
function matches(row: Fields | undefined, race: Race, result: Result) {
  return row && row.constructor_id === result.teamId && row.circuit_id === race.circuitId &&
    row.race_date === race.date && row.driver_name === result.driver_name && row.race_name === race.name;
}

export function featureIndex(events: Race[], features: Fields[]) {
  const index = new Map<string, Fields>();
  for (const row of features) {
    const key = [row.season,row.round,row.driver_id].join("/");
    if (index.has(key)) throw Error("Duplicate comparison features " + key);
    index.set(key,row);
  }
  let count = 0;
  for (const race of events) for (const result of race.classification.rows) {
    const key = race.id + "/" + result.driverId;
    if (!matches(index.get(key), race, result)) throw Error("Inconsistent pre-race features " + key);
    count++;
  }
  if (count !== index.size) throw Error("Unmatched pre-race features");
  return index;
}

const index = featureIndex(races, parseCsv(raw));
const optional = (s: string) => s === "" ? null : Number(s);

export function circuitPrior(race: Race, result: Result) {
  const f = index.get(race.id + "/" + result.driverId)!;
  return {
    count: Number(f.circuit_prior_races_count), finish: optional(f.circuit_avg_finish),
    points: optional(f.circuit_avg_points), wins: optional(f.circuit_wins), podiums: optional(f.circuit_podiums),
    gain: optional(f.circuit_avg_positions_gained), teamPoints: optional(f.team_circuit_avg_points),
    teamCount: Number(f.team_circuit_prior_races_count),
  };
}

export function preview(race: Race, result: Result) {
  const row = index.get(race.id + "/" + result.driverId);
  if (!row || !matches(row, race, result)) return null;
  const value = (key: string) => row[key]?.trim() && Number.isFinite(Number(row[key])) ? Number(row[key]) : null;
  return {
    form: value("avg_points_last_5"), constructorPoints: value("team_avg_points_last_5"),
    circuit: value("circuit_avg_points"), starts: value("circuit_prior_races_count"),
    retirement: value("driver_dnf_rate_last_5"), grid: value("avg_grid_last_5"),
    places: value("avg_positions_gained_last_5"), teammate: value("teammate_win_rate_last_10"),
    pairs: value("teammate_comparison_count"), spread: value("finish_std_last_5"),
  };
}
