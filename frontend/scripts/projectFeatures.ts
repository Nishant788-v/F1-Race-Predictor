import { parseCsv } from "../src/data/csv";

// Retain the full identity for checked joins, plus only the measurements used by the UI.
const columns = [
  "season", "round", "race_date", "race_name", "circuit_id", "driver_id", "driver_name", "constructor_id",
  "circuit_prior_races_count", "circuit_avg_finish", "circuit_avg_points", "circuit_wins",
  "circuit_podiums", "circuit_avg_positions_gained", "team_circuit_avg_points", "team_circuit_prior_races_count",
  "avg_points_last_5", "team_avg_points_last_5", "driver_dnf_rate_last_5", "avg_grid_last_5",
  "avg_positions_gained_last_5", "teammate_win_rate_last_10", "teammate_comparison_count", "finish_std_last_5",
];

function cell(value: string) {
  return /[",\r\n]/.test(value) ? '"' + value.replace(/"/g, '""') + '"' : value;
}

export function projectFeatures(raw: string) {
  const rows = parseCsv(raw);
  for (const key of columns) {
    if (!rows.length || !Object.hasOwn(rows[0], key)) throw Error("Missing feature column " + key);
  }
  return [columns.join(","), ...rows.map(row => columns.map(key => cell(row[key])).join(","))].join("\n");
}
