import assert from "node:assert/strict";
import test from "node:test";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { createServer } from "vite";

const root = fileURLToPath(new URL("../", import.meta.url));
const server = await createServer({
  root, server: { middlewareMode: true, hmr: false, watch: null, fs: { allow: [root+".."] } },
  optimizeDeps: { noDiscovery: true },
});
const { races } = await server.ssrLoadModule("/src/data/archive.ts");
const { field, seasonsFor, progression, trendData } = await server.ssrLoadModule("/src/data/analytics.ts");
const { reportChecks, archive, coverage, groups, features, missing, audit, gridConflicts } =
  await server.ssrLoadModule("/src/data/dataStatus.ts");
const { parseCsv, updateMetadata } = await server.ssrLoadModule("/src/data/projectData.ts");
const { preview } = await server.ssrLoadModule("/src/data/comparisonFeatures.ts");
await server.close();

const file = path => readFileSync(root+"../data/"+path);
const source = parseCsv(file("historical/driver_race_results.csv").toString());
const season = year => races.filter(r => r.season === year);
const events = season("2025");

test("Chart history matches Python pre-race form across seasons and partial fields", () => {
  // Use the recorded archive here. The ML roster has separate withdrawal rules.
  for (const group of ["drivers", "constructors"]) {
    for (const subject of field(races, group)) {
      const points = [];
      for (const row of progression(races, subject, group, preview)) {
        if (!row) continue;
        const window = points.slice(-5);
        const prior = window.length ? window.reduce((sum, value) => sum + value, 0) / window.length : null;
        assert.equal(row.form, prior, group + "/" + subject.id + " after " + points.length + " races");
        points.push(row.points);
      }
    }
  }
});

test("Every field total and race denominator agrees with the raw classifications by year and circuit", () => {
  for (const group of ["drivers","constructors"]) {
    const key = group === "drivers" ? "driver_id" : "constructor_id";
    for (const subset of [races,...coverage.map(s => s.events),
      ...Array.from(new Set(races.map(r => r.circuitId)), id => races.filter(r => r.circuitId === id))]) {
      const ids = new Set(subset.map(r => r.id));
      const rows = source.filter(r => ids.has(r.season+"/"+r.round));
      const ranking = field(subset,group);
      assert.equal(ranking.length, new Set(rows.map(r => r[key])).size);
      for (const subject of ranking) {
        const entries = rows.filter(r => r[key] === subject.id);
        const total = entries.reduce((a,r) => a + Number(r.points),0);
        const gps = new Set(entries.map(r => r.season+"/"+r.round)).size;
        assert.equal(subject.stats.points,total);
        assert.equal(subject.perRace,total/gps);
        assert.equal(progression(subset,subject,group).filter(Boolean).at(-1).total,total);
      }
    }
  }
});

test("McLaren averages both cars per GP and counts car starts for reliability", () => {
  const team = field(events,"constructors").find(r => r.id === "mclaren");
  assert.equal(team.gps,24);
  assert.equal(team.stats.starts,48);
  assert.equal(team.perRace,775/24);
  assert.equal(team.stats.dnfRate,2/48);
  assert.equal(team.stats.finishRate,44/48);
  const series = progression(events,team,"constructors",preview);
  assert.equal(series.at(-1).reliability,100*44/48);
  assert.equal(series[5].grid,3);
  assert.equal(series[5].finish,1.5);
  assert.equal(series[5].points,43);
  assert.equal(series[5].form,36);
});

test("Monza uses eligible grid pairs, history retains empty seasons and pre-race form uses earlier circuits", () => {
  const monza = races.filter(r => r.circuitId === "monza");
  const team = field(monza,"constructors").find(r => r.id === "mclaren");
  const first = progression(monza,team,"constructors")[0];
  assert.equal(first.grid,3);
  assert.equal(first.finish,7);
  assert.deepEqual(seasonsFor(monza,"constructors","mclaren").map(s => s.points),[22,33,34,4,6]);
  assert.equal(seasonsFor(monza,"drivers","piastri").at(-1).average,null);
  const miami = events.filter(r => r.circuitId === "miami");
  const drivers = field(miami,"drivers");
  const norris = drivers.find(r => r.id === "norris");
  assert.deepEqual(trendData(miami,drivers,norris,"drivers","form",preview).rows[0].values,[18,17.6]);
});

test("Limited history stays distinct from zero and isolated drivers can be outside the top five", () => {
  const year = season("2026");
  const drivers = field(year,"drivers");
  const limited = drivers.find(d => d.id === "ryo_hirakawa");
  assert.equal(limited.stats.spread,null);
  const chart = trendData(year,drivers,limited,"drivers","points");
  assert.equal(new Set(chart.names).size,5);
  assert.equal(chart.names[0],limited.name);
  assert.equal(chart.rows.filter(r => r.values[0] === null).length,22);
  assert.equal(progression(year,limited,"drivers",preview).filter(Boolean)[0].form,null);
  assert.deepEqual(field([],"drivers"),[]);
});

test("Availability and missing cells match the combined CSV and published checksums", () => {
  assert.ok(reportChecks().every(check => check.ok));
  assert.equal(coverage.length,5);
  assert.equal(races.length,archive.total_completed_races);
  assert.equal(gridConflicts.length,3);
  const combined = file("features/combined_features.csv");
  const hash = bytes => createHash("sha256").update(bytes).digest("hex");
  assert.equal(hash(combined),features.csv_sha256);
  assert.equal(hash(file("historical/driver_race_results.csv")),features.source_sha256);
  const rows = parseCsv(combined.toString());
  const names = groups.flatMap(g => g.names);
  assert.deepEqual(names.slice().sort(),features.feature_names.slice().sort());
  const blanks = (entries,columns) => entries.reduce((n,r) => n + columns.filter(c => r[c] === "").length,0);
  assert.equal(rows.filter(r => names.every(c => r[c] !== "")).length,missing.complete_rows);
  for (const g of groups) assert.equal(blanks(rows,g.names),g.blanks);
  for (const s of coverage) assert.equal(blanks(rows.filter(r => r.season === s.year),names),s.blanks);
});

test("Inconsistent snapshots and stale or failing validation reports require review", () => {
  const failures = reportChecks({...updateMetadata,round:"0"},features,
    {...missing,combined_sha256:"unmatched"},{...audit,future_mismatches:1});
  assert.deepEqual(failures.map(r => r.ok),[false,true,true,false,false]);
});
