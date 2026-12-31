import archive from "../../../data/historical/metadata.json";
import features from "../../../data/features/combined_metadata.json";
import missing from "../../../data/analysis/missing_data_metadata.json";
import audit from "../../../data/analysis/leakage_audit_summary.json";
import bySeason from "../../../data/analysis/missing_data_by_season.csv?raw";
import { races, gridDifferences } from "./archive";
import { calendar, completedRaces, driverStandings, constructorStandings, parseCsv, resultsByRound, updateMetadata } from "./projectData";

export { archive, features, missing, audit };

const seasonReports = parseCsv(bySeason);
export const coverage = Object.entries(archive.season_statistics).reverse().map(([year, info]) => {
  const events = races.filter(r => r.season === year);
  const entries = events.flatMap(r => r.classification.rows);
  const report = seasonReports.find(r => r.season === year);
  const cells = entries.length * features.feature_count;
  const blanks = Number(report?.missing_count);
  const matches = events.length === info.completed_races && entries.length === info.driver_results
    && new Set(entries.map(r => r.driverId)).size === info.unique_drivers
    && new Set(entries.map(r => r.teamId)).size === info.unique_constructors
    && Number(report?.records) === entries.length && Number(report?.cells) === cells
    && Number.isInteger(blanks) && blanks >= 0 && blanks <= cells;
  return { year, events, records: entries.length, calendar: info.calendar_races, blanks, cells, matches };
});

export const groups = Object.entries(features.feature_groups).map(([key, names]) => ({
  name: key.replace(/_/g, " "), names, cells: names.length * features.total_records,
  blanks: names.reduce((sum, name) => sum + features.missing_by_feature[name as keyof typeof features.missing_by_feature], 0),
}));

export const gridConflicts = races.flatMap(race => gridDifferences(race).map(entry => ({ race, entry })));

export function reportChecks(snapshot = updateMetadata, manifest = features, report = missing, replay = audit) {
  const records = coverage.reduce((sum,s) => sum + s.records, 0);
  const cells = records * manifest.feature_count;
  const validation = manifest.validation;
  const standings = [...driverStandings, ...constructorStandings];
  return [
    { name: "Standings snapshot", detail: "Roster, season, round and completed classifications",
      ok: driverStandings.length === snapshot.driver_count && constructorStandings.length === snapshot.constructor_count
        && standings.every(s => s.season === snapshot.season && s.round === snapshot.round)
        && calendar.length === snapshot.calendar_race_count && completedRaces.length === snapshot.completed_races_count
        && completedRaces.every(r => r.season === snapshot.season && resultsByRound[r.round]?.length > 0) },
    { name: "Historical archive", detail: "Season totals and race entries match the archive manifest",
      ok: coverage.every(s => s.matches) && records === archive.total_driver_results && races.length === archive.total_completed_races },
    { name: "Feature integration", detail: "Recorded one-to-one joins, chronology and input checksums",
      ok: validation.inputs_passed === groups.length && validation.one_to_one && validation.context_aligned
        && validation.chronological && validation.input_checksums_unchanged && validation.mismatches === 0
        && validation.cells_checked === cells && manifest.total_records === records && manifest.races === races.length },
    { name: "Missing values", detail: "Season and feature group totals reconcile with the missing data report",
      ok: report.combined_sha256 === manifest.csv_sha256 && report.validation.all_reports_reconcile
        && report.cells === cells && report.missing_count === manifest.missing_cells
        && report.complete_rows + report.incomplete_rows === records
        && groups.reduce((n,g) => n + g.blanks, 0) === report.missing_count
        && coverage.reduce((n,s) => n + s.blanks, 0) === report.missing_count },
    { name: "Pre-race leakage audit", detail: "Recorded replay and changes to current and future results",
      ok: replay.inputs_sha256["combined_features.csv"] === manifest.csv_sha256
        && replay.inputs_sha256["driver_race_results.csv"] === manifest.source_sha256
        && replay.executed_checks === "PASS" && replay.replay.status === "PASS"
        && replay.replay.values_checked === cells && replay.replay.mismatches === 0
        && replay.current.mismatches === 0 && replay.future_mismatches === 0 },
  ];
}
