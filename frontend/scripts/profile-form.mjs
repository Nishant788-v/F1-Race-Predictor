import { readFileSync, writeFileSync } from "node:fs";
import { createHash } from "node:crypto";
import { parseArgs } from "node:util";
import assert from "node:assert/strict";

const { values } = parseArgs({ options: { check: { type: "boolean" } } });
const data = (file) => readFileSync(new URL("../../data/" + file, import.meta.url), "utf8");
const snapshot = JSON.parse(data("standings_metadata.json"));
const metadata = JSON.parse(data("features/combined_metadata.json"));
const csv = data("features/combined_features.csv");
assert.equal(createHash("sha256").update(csv).digest("hex"), metadata.csv_sha256);

// These generated sources contain unquoted fields. Fail rather than splitting a quoted name.
function rows(text) {
  assert(!text.includes('"'), "Unexpected quoted field");
  const [schema, ...lines] = text.trim().split(/\r?\n/);
  const names = schema.split(",");
  return lines.map((line) => {
    const cells = line.split(",");
    assert.equal(cells.length, names.length);
    return Object.fromEntries(names.map((name, i) => [name, cells[i]]));
  });
}

const metrics = [
  "prior_races_count", "avg_points_last_5", "avg_finish_last_5", "podiums_last_5",
  "avg_positions_gained_last_5", "driver_dnf_rate_last_5", "finish_std_last_5",
  "circuit_avg_finish", "circuit_prior_races_count", "teammate_win_rate_last_10", "teammate_comparison_count",
];
const drivers = {};
const standings = rows(data("live_driver_standings.csv"));
const races = rows(data("race_results/completed_races.csv"));
for (const row of rows(csv)) {
  if (row.season !== snapshot.season || +row.round > +snapshot.round) continue;
  const driver = standings.find((d) => d.driver_name === row.driver_name);
  assert(driver && races.some((race) => race.round === row.round && race.race_name === row.race_name));
  const previous = drivers[row.driver_id];
  if (previous) assert.equal(previous.number, +driver.number);
  if (previous && previous.round >= +row.round) continue;
  const form = {};
  for (const key of metrics) {
    form[key] = row[key] === "" ? null : Number(row[key]);
    assert(form[key] === null || Number.isFinite(form[key]));
  }
  drivers[row.driver_id] = { code: driver.code, number: +driver.number, round: +row.round, ...form };
}
assert.equal(Object.keys(drivers).length, standings.length);
const path = new URL("../src/data/profileForm.json", import.meta.url);
const output = JSON.stringify({ season: snapshot.season, cutoff: +snapshot.round, drivers }, null, 2) + "\n";
if (values.check) assert.equal(readFileSync(path, "utf8").replaceAll("\r\n", "\n"), output);
else writeFileSync(path, output);
console.log("Verified pre-race form for", standings.length, "drivers through round", snapshot.round);
