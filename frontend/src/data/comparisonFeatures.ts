import raw from "../../../data/features/combined_features.csv?raw";
import { parseCsv } from "./projectData";
import type { Race, Result } from "./archive";

const index = new Map<string,Record<string,string>>();
for (const row of parseCsv(raw)) {
  const key = [row.season,row.round,row.driver_id].join("/");
  if (index.has(key)) throw Error("Duplicate comparison features " + key);
  index.set(key,row);
}

export function preview(race: Race, result: Result) {
  const row = index.get(race.id + "/" + result.driverId);
  if (!row || row.constructor_id !== result.teamId || row.circuit_id !== race.circuitId ||
      row.race_date !== race.date || row.driver_name !== result.driver_name || row.race_name !== race.name) return null;
  const value = (key: string) => row[key]?.trim() && Number.isFinite(Number(row[key])) ? Number(row[key]) : null;
  return {
    form: value("avg_points_last_5"), constructorPoints: value("team_avg_points_last_5"),
    circuit: value("circuit_avg_points"), starts: value("circuit_prior_races_count"),
    retirement: value("driver_dnf_rate_last_5"), grid: value("avg_grid_last_5"),
    places: value("avg_positions_gained_last_5"), teammate: value("teammate_win_rate_last_10"),
    pairs: value("teammate_comparison_count"), spread: value("finish_std_last_5"),
  };
}
