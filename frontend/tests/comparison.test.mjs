import assert from "node:assert/strict";
import test from "node:test";
import { fileURLToPath } from "node:url";
import { existsSync, readFileSync } from "node:fs";
import { createServer } from "vite";

const root = fileURLToPath(new URL("../", import.meta.url));
const server = await createServer({
  root, configFile: false, server: { middlewareMode: true, hmr: false, watch: null, fs: { allow: [root + ".."] } },
  optimizeDeps: { noDiscovery: true },
});
const { races, resultsUrl } = await server.ssrLoadModule("/src/data/archive.ts");
const { roster, entries, compare, summarize, leader, position, byDriver, previewEvents, previewEvent } =
  await server.ssrLoadModule("/src/data/comparison.ts");
const { preview } = await server.ssrLoadModule("/src/data/comparisonFeatures.ts");
const { hashForRoute, routeFromHash } = await server.ssrLoadModule("/src/hooks/useAppNavigation.ts");
await server.close();

const year = season => races.filter(r => r.season === season);

// Independently counted from the raw classifications, including shared non-finishes.
for (const [season, a, b, shared, wins, points, podiums] of [
  ["2026","max_verstappen","hamilton",23,[14,4],[321,256],[14,7]],
  ["2025","norris","piastri",24,[12,9],[394,381],[18,16]],
  ["2026","leclerc","hamilton",23,[9,10],[228,256],[6,7]],
  ["2026","ryo_hirakawa","bearman",1,[0,0],[1,20],[0,0]],
  ["2022","vettel","latifi",20,[13,0],[37,2],[0,0]],
]) {
  test(season+" "+a+" vs "+b, () => {
    const events = year(season);
    const result = compare(events,a,b);
    assert.equal(result.shared.length, shared);
    assert.equal(result.eligible, wins[0]+wins[1]);
    assert.deepEqual(result.victories, wins);
    assert.deepEqual(result.sides.map(s => s.stats.points), points);
    assert.deepEqual(result.sides.map(s => s.stats.podiums), podiums);
    assert.deepEqual(compare(events,b,a).victories, [...wins].reverse());
    for (const {race} of result.shared) assert.equal(resultsUrl(race), "#/results/"+season+"/"+race.round);
  });
}

test("Driver IDs survive number and team changes and deep links round-trip", () => {
  assert.equal(roster.length,34);
  const ver = entries(races,"max_verstappen");
  assert.equal(ver[0].result.number,1);
  assert.equal(ver.at(-1).result.number,3);
  assert.equal(entries(year("2024"),"hamilton")[0].result.teamId,"mercedes");
  for (const hash of ["#/comparison/44","#/comparison/leclerc/hamilton/2024/monza","#/comparison/latifi/norris/all/all",
    "#/comparison/norris/piastri/2025/all/preview/2025-6", "#/comparison/norris/piastri/2025/all/trends/grid"]) {
    assert.equal(hashForRoute(routeFromHash(hash)),hash);
  }
  const assets = JSON.parse(readFileSync(root+"src/data/comparisonAssets.json","utf8"));
  for (const a of assets) assert.ok(a.url && a.license && existsSync(root+"public"+a.path));
  for (const d of roster) assert.ok(d.profile || assets.some(a => a.entity === d.id));
});

test("Finishing position and DNF rate favor lower values. Ties and missing values stay neutral", () => {
  assert.equal(leader(1,3,"lower"),0);
  assert.equal(leader(0.3,0,"lower"),1);
  assert.equal(leader(-2,1,"higher"),1);
  assert.equal(leader(4,4,"higher"),null);
  assert.equal(leader(null,0,"lower"),null);
  assert.equal(leader(1,2),null);
});

test("Unequal samples, no observations, and one classified result", () => {
  const { sides, series } = compare(year("2026"),"ryo_hirakawa","bearman");
  assert.equal(sides[0].recent.spread,null);
  assert.equal(sides[0].stats.average,10);
  assert.equal(sides[0].stats.gain,8);
  assert.equal(sides[0].stats.dnfRate,0);
  assert.equal(sides[1].stats.count,23);
  assert.equal(series[0].a,undefined);
  const missing = summarize(entries(year("2025"),"ryo_hirakawa"));
  for (const key of ["finishRate","points","dnfRate","best","average","gain","grid","streak"]) assert.equal(missing[key],null);
});

test("Reliability excludes DNS, separates DSQs, and includes unclassified lapped finishes", () => {
  const lapped = entries(year("2026"),"stroll")[0];
  assert.equal(position(lapped.result),null);
  const sample = [lapped, ...["DNF","DSQ","Finished","DNS"].map(state => ({
    result: { state, finished: state === "Finished", gridSlot: state === "DNS" ? 5 : null,
      positionText:"2", position:2, points:0, change:null },
  }))];
  const result = summarize(sample);
  assert.equal(result.starts,4);
  assert.equal(result.dnfRate,0.25);
  assert.equal(result.finishRate,0.5);
  assert.equal(result.streak,1);
  assert.equal(result.average,2);
  assert.equal(result.gain,null);
  assert.equal(result.gridCount,1);
});

test("GP progression, rolling points and consistency respect the selection and cutoff", () => {
  const { sides, series } = compare(year("2025"),"norris","piastri");
  assert.equal(series.at(-1).a.points,394);
  assert.equal(series.at(-1).a.form,15.4);
  assert.equal(sides[0].recent.average,2.25);
  assert.equal(sides[1].recent.spread,1.5);
  assert.equal(series.at(-1).a.reliability,100*22/24);
  const circuit = compare(races.filter(r => r.circuitId === "monza"),"norris","piastri");
  assert.equal(circuit.sides[0].stats.count,5);
  assert.equal(circuit.sides[1].stats.count,4);
  assert.equal(circuit.shared.length,4);
  const current = compare(year("2026"),"max_verstappen","hamilton");
  assert.equal(current.series.at(-1).race.round,23);
  assert.equal(byDriver.get("max_verstappen").round,"22");
  assert.equal(byDriver.get("max_verstappen").points,316);
});

test("Eight pre-race feature groups match the source event, excluding the target GP", () => {
  const first = entries(races,"ryo_hirakawa")[0];
  assert.equal(preview(first.race,first.result).form,null);
  assert.equal(preview(first.race,first.result).constructorPoints,1.2);
  assert.equal(preview(first.race,{ ...first.result,teamId:"ferrari" }),null);
  const miami = entries(year("2025"),"norris").find(e => e.race.circuitId === "miami");
  const row = preview(miami.race,miami.result);
  assert.equal(row.form,17.6);
  assert.equal(row.constructorPoints,36);
  assert.equal(row.teammate,0.6);
  for (const key of ["circuit","grid","places","spread","retirement"]) assert.ok(Number.isFinite(row[key]));
  for (const race of races) for (const result of race.classification.rows) assert.ok(preview(race,result),race.id+" "+result.driverId);
});

test("Pre-race links preserve the year and constructor and reject out-of-scope cutoffs", () => {
  const data = compare(races, "hamilton", "max_verstappen");
  const events = previewEvents(data);
  assert.equal(previewEvent(events).race.id, "2026/23");
  const old = previewEvent(events, "2024-6");
  assert.equal(old.a.result.teamId, "mercedes");
  assert.equal(previewEvent(events, "2025-6").a.result.teamId, "ferrari");
  assert.ok(preview(old.race, old.a.result));
  assert.equal(previewEvent(events, "2024-60"), undefined);
  const filtered = previewEvents(compare(year("2025"), "hamilton", "max_verstappen"));
  assert.equal(previewEvent(filtered, "2024-6"), undefined);
  assert.equal(data.series[0].race.id, "2022/1");
});

test("Pre-race defaults prefer a shared entry and handle one or both drivers missing", () => {
  const season = year("2026");
  const limited = compare(season, "ryo_hirakawa", "bearman");
  assert.equal(previewEvent(previewEvents(limited)).race.id, limited.shared[0].race.id);
  const one = previewEvent(previewEvents(compare(season, "vettel", "hamilton")));
  assert.equal(one.a, undefined);
  assert.equal(one.b.result.driverId, "hamilton");
  assert.equal(previewEvent(previewEvents(compare(season, "vettel", "latifi"))), undefined);
});

test("Ties award no win and missing or unclassified entries never decide a duel", () => {
  const finish = { position: 4, positionText: "4", state: "Finished", finished: true, points: 12 };
  const sample = [finish, { ...finish, positionText: "N", state: "Lapped" }, null].map((right, i) => ({
    id: "test/" + i, classification: { rows: [
      { ...finish, driverId: "left" }, ...(right ? [{ ...right, driverId: "right" }] : []),
    ] },
  }));
  const duel = compare(sample, "left", "right");
  assert.equal(duel.shared.length, 2);
  assert.equal(duel.eligible, 1);
  assert.deepEqual(duel.victories, [0,0]);
  assert.deepEqual(duel.shared.map(r => r.winner), [null,null]);
});
