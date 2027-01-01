import assert from "node:assert/strict";
import test from "node:test";
import { readFileSync, existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { createServer } from "vite";

const root = fileURLToPath(new URL("../", import.meta.url));
const server = await createServer({
  root, server: { middlewareMode: true, hmr: false, watch: null, fs: { allow: [root + ".."] } },
  optimizeDeps: { noDiscovery: true },
});
const { readArchive, races, schedule, seasons, raceIndex, gridDifferences, raceSubjects, performanceAt, eventStatus, gapSeconds } =
  await server.ssrLoadModule("/src/data/archive.ts");
const { venues, layoutFor } = await server.ssrLoadModule("/src/data/venues.ts");
const { circuitPrior, featureIndex } = await server.ssrLoadModule("/src/data/comparisonFeatures.ts");
const { projectFeatures } = await server.ssrLoadModule("/scripts/projectFeatures.ts");
const { parseCsv } = await server.ssrLoadModule("/src/data/csv.ts");
const { pitLaneReport } = await server.ssrLoadModule("/src/data/gridReports.ts");
const { routeFromHash, hashForRoute } = await server.ssrLoadModule("/src/hooks/useAppNavigation.ts");
await server.close();

function csv(path) {
  const text = readFileSync(root + "../data/" + path, "utf8").trim();
  assert(!text.includes('"'));
  const [header, ...lines] = text.split(/\r?\n/);
  return lines.map((line) => {
    const cells = line.split(",");
    return Object.fromEntries(header.split(",").map((key, i) => [key, cells[i]]));
  });
}

const original = csv("historical/driver_race_results.csv");
test("Every season file and calendar matches the combined historical archive", () => {
  for (const year of seasons) {
    const prefix = "historical/seasons/" + year + "/";
    const rows = csv(prefix + "driver_race_results.csv");
    assert.deepEqual(rows, original.filter(r => r.season === year));
    const calendar = csv(prefix + "race_calendar.csv");
    assert.equal(calendar.length, races.filter(r => r.season === year).length);
    for (const event of calendar) {
      const race = raceIndex.get(year + "/" + event.round);
      assert.deepEqual([event.season, event.race_date, event.race_name, event.circuit_id],
        [race.season, race.date, race.name, race.circuitId]);
      assert.deepEqual(race.classification.podium.map(r => r.position), [1,2,3]);
    }
  }
});
test("CSV import distinguishes empty cells from corrupt or ambiguous rows", () => {
  assert.deepEqual(parseCsv('driver,notes,grid\r\n"Last, First","a ""quote""",\r\n'),
    [{ driver: "Last, First", notes: 'a "quote"', grid: "" }]);
  assert.throws(() => parseCsv("id,id\n1,2"), /Duplicate CSV header/);
  assert.throws(() => parseCsv('id,name\n1,"broken'), /Unclosed/);
  for (const row of ["1", "1,2,3"]) assert.throws(() => parseCsv("id,grid\n"+row), /field count/);
});
test("Unknown routes and malformed team IDs are recoverable and keep the original URL", () => {
  for (const hash of ["#/no-such-page", "#/teams/%E0%A4%A", "#/analytics/bad", "#/calendar/2025/bad", "#/drivers//44"]) {
    const route = routeFromHash(hash);
    assert.ok(route.invalidPath);
    assert.equal(hashForRoute(route),hash);
  }
  assert.deepEqual(routeFromHash(""), {page:"overview"});
  assert.deepEqual(routeFromHash("#/teams/red%5Fbull"), {page:"teams",teamId:"red_bull"});
});
const features = csv("features/circuit_features.csv");
const key = (row) => row.season + "/" + row.round;
const raceRows = new Map();
for (const row of original) {
  if (!raceRows.has(key(row))) raceRows.set(key(row), []);
  raceRows.get(key(row)).push(row);
}
const finish = (r) => /^(Finished|Lapped|\+\d+ Laps?)$/.test(r.status);
const starts = (r) => !["Withdrew", "Did not start"].includes(r.status);
const validGrid = (r) => starts(r) && +r.grid > 0 && +r.grid <= raceRows.get(key(r)).length;
const mean = (a) => a.length ? a.reduce((sum,n) => sum+n,0) / a.length : null;

test("Composite identities align every outcome, pre-race feature and constructor", () => {
  assert.equal(races.length, raceRows.size);
  const input = new Map(features.map((r) => [key(r) + "/" + r.driver_id, r]));
  for (const [id, rows] of raceRows) {
    const { classification: race, circuitId, date, name } = raceIndex.get(id);
    assert.equal(race.rows.length, rows.length);
    for (const row of rows) {
      assert.deepEqual([circuitId, date, name], [row.circuit_id, row.race_date, row.race_name]);
      const item = race.rows.find((r) => r.driverId === row.driver_id);
      assert.deepEqual([item.teamId,item.team,item.position,item.points,item.number,item.grid,item.time,item.status,item.laps],
        [row.constructor_id,row.constructor_name,+row.finish_position,+row.points,+row.car_number,+row.grid,row.finish_time,row.status,+row.laps]);
      const f = input.get(id + "/" + row.driver_id);
      const fields = ["circuit_prior_races_count","circuit_avg_finish","circuit_avg_points","circuit_wins",
        "circuit_podiums","circuit_avg_positions_gained","team_circuit_avg_points","team_circuit_prior_races_count"];
      const prior = circuitPrior(raceIndex.get(id),item);
      assert.deepEqual(Object.values(prior), fields.map((field) => f[field] === "" ? null : +f[field]));
      assert.equal(prior.count, original.filter((other) => other.driver_id === row.driver_id &&
        other.circuit_id === circuitId && other.race_date < date).length);
      input.delete(id + "/" + row.driver_id);
    }
  }
  assert.equal(input.size, 0);
});

test("Duplicate, missing, extra and cross-team pre-race records are rejected", () => {
  const r = original[0], f = features[0];
  const single = readArchive([r]);
  assert.throws(() => readArchive([r,r]), /Duplicate result/);
  assert.throws(() => featureIndex(single,[f,f]), /Duplicate/);
  assert.throws(() => featureIndex(single,[]), /Inconsistent/);
  assert.throws(() => featureIndex([], [f]), /Unmatched/);
  assert.throws(() => featureIndex(single,[{ ...f, constructor_id: "other" }]), /Inconsistent/);
  assert.deepEqual(readArchive([...original].reverse()), races);
  assert.equal(featureIndex(races, [...features].reverse()).size,original.length);
});

test("The browser projection preserves every retained feature, blank and join key", () => {
  const raw = readFileSync(root+"../data/features/combined_features.csv", "utf8");
  const records = parseCsv(raw);
  const projected = parseCsv(projectFeatures(raw));
  assert.equal(featureIndex(races, projected).size,records.length);
  assert.equal(Object.keys(projected[0]).length,24);
  projected.forEach((row,i) => {
    for (const [name,value] of Object.entries(row)) assert.equal(value,records[i][name]);
  });
  assert.throws(() => projectFeatures(raw.replace("circuit_avg_points,", "missing,")), /Missing feature/);
});

test("All calendar identities, dates and winners agree with the source races", () => {
  assert.deepEqual(seasons, ["2026","2025","2024","2023","2022"]);
  for (const source of csv("race_results/race_calendar.csv")) {
    const event = raceIndex.get(key(source));
    assert.deepEqual([event.circuitId,event.name,event.date],[source.circuit_id,source.race_name,source.date]);
  }
  for (const row of csv("race_results/completed_races.csv")) {
    const r = raceIndex.get(key(row));
    const winner = r.classification.rows[0];
    assert.deepEqual([r.name,r.date,r.laps,winner.driver_name,winner.team],
      [row.race_name,row.date,+row.laps,row.winner,row.winning_team]);
  }
  assert.equal(raceIndex.get("2026/16").circuitId,"sepang");
  assert.equal(raceIndex.get("2026/23").circuitId,"yas_marina");
  for (const year of seasons) {
    const events = schedule(year);
    assert.ok(events.every((e,i) => e.result && (!i || events[i-1].date < e.date)));
  }
});

test("Classification, insight and chart inputs reconcile with each original field", () => {
  for (const [id, rows] of raceRows) {
    const race = raceIndex.get(id).classification;
    const totals = {};
    const changes = [];
    for (const r of rows) {
      const item = race.rows.find((e) => e.driverId === r.driver_id);
      const delta = validGrid(r) && finish(r) && /^\d+$/.test(r.position_text) ? r.grid-r.finish_position : null;
      assert.equal(item.change,delta);
      if (delta !== null) changes.push(delta);
      assert.equal(item.finished, finish(r));
      totals[r.constructor_name] = (totals[r.constructor_name] || 0) + Number(r.points);
      const gap = r.status !== "Finished" ? null : r.finish_position === "1" ? 0 :
        r.finish_time.startsWith("+") ? r.finish_time.slice(1).split(":").reduce((a,s) => a*60 + +s,0) : null;
      assert.equal(gapSeconds(item), gap);
    }
    assert.equal(race.finishes, rows.filter(finish).length);
    assert.equal(race.retirements, rows.filter((r) => starts(r) && !finish(r) && r.status !== "Disqualified").length);
    assert.equal(race.podium.length, 3);
    assert.equal(race.gainers[0]?.change ?? 0, Math.max(0,...changes));
    assert.equal(race.losers[0]?.change ?? 0, Math.min(0,...changes));
    assert.deepEqual(Object.fromEntries(race.teams.map((t) => [t.team,t.points])), totals);
    assert.equal(race.leaders[0].points, Math.max(...Object.values(totals)));
    const second = rows.find((r) => +r.finish_position === 2);
    assert.equal(race.margin, second.finish_time.startsWith("+") ? second.finish_time.slice(1) + "s" : null);
  }
});

test("Every circuit comparison uses recorded appearances, race-level team means and eligible starts", () => {
  for (const v of venues) {
    const at = original.filter((r) => r.circuit_id === v.key);
    for (const field of ["driver_id","constructor_id"]) {
      for (const id of new Set(original.map((r) => r[field]))) {
        const subset = at.filter((r) => r[field] === id);
        const days = [...new Set(subset.map(key))].map((k) => subset.filter((r) => key(r) === k));
        const grids = subset.filter(validGrid), classified = subset.filter(finish);
        const net = grids.filter((r) => finish(r) && /^\d+$/.test(r.position_text));
        const started = subset.filter(starts);
        assert.deepEqual(performanceAt(v.events,id,field === "constructor_id"), {
          count: days.length, starts: started.length, gridCount: grids.length, finishCount: classified.length,
          wins: classified.filter((r) => +r.finish_position === 1).length,
          podiums: classified.filter((r) => +r.finish_position <= 3).length,
          best: classified.length ? Math.min(...classified.map((r) => +r.finish_position)) : null,
          grid: mean(grids.map((r) => +r.grid)), finish: mean(days.map((day) => mean(day.map((r) => +r.finish_position)))),
          points: mean(days.map((day) => day.reduce((a,r) => a + Number(r.points),0))),
          gain: mean(net.map((r) => r.grid - r.finish_position)), gainCount: net.length,
          retirement: started.length ? started.filter((r) => !finish(r) && r.status !== "Disqualified").length / started.length : null,
        });
      }
    }
  }
});

test("Outlines close, fit their bounds and have local photography, flags and reference diagrams", () => {
  assert.equal(venues.length,new Set(original.map((r) => r.circuit_id)).size);
  for (const venue of venues) {
    assert.ok(venue.photo.license && venue.photo.author && venue.photo.url && venue.photo.licenseUrl);
    for (const r of venue.events) {
      const { image, line, credit } = layoutFor(venue,r.season);
      assert.ok(credit?.author && credit.licenseUrl);
      for (const path of [image,"/flags/"+venue.code+".svg","/venues/"+venue.key+".webp","/venues/"+venue.key+"-small.webp"]) {
        assert.ok(existsSync(root+"public"+path), path);
      }
      const pts = line.points.split(" ");
      assert.equal(pts[0],pts.at(-1));
      assert.ok(pts.every((pair) => {
        const [x,y] = pair.split(",").map(Number);
        return x>=0 && x<=line.width && y>=0 && y<=line.height;
      }));
    }
    if (["marina_bay","catalunya"].includes(venue.key)) {
      assert.notEqual(layoutFor(venue,"2022").line.points, layoutFor(venue,"2023").line.points);
    }
  }
});

test("Historical, current and circuit season links survive a route round trip", () => {
  for (const url of ["#/results/3","#/calendar/2022","#/circuits/6/2023","#/circuits/6/2023/history",...races.map((r) => "#/results/"+r.id)]) {
    assert.equal(hashForRoute(routeFromHash(url)),url);
  }
  assert.ok(routeFromHash("#/results/2022/bad").invalidPath);
  assert.notEqual(raceIndex.get("2025/1"),raceIndex.get("2026/1"));
});

test("Missing results never turn a past race into a future event", () => {
  assert.equal(eventStatus(false,"2025-01-01","2026-01-01"),"Results unavailable");
  assert.equal(eventStatus(false,"2026-01-01","2026-01-01"),"Race day");
  assert.equal(eventStatus(false,"2027-01-01","2026-01-01"),"Scheduled");
  assert.equal(eventStatus(true,"2025-01-01","2026-01-01"),"Completed");
});

test("Cross-source grid differences remain visible and cannot affect archive gains", () => {
  const actual = [];
  for (const event of races) {
    const subjects = raceSubjects(event);
    const rows = raceRows.get(event.id);
    assert.deepEqual(subjects.driverIds, new Set(rows.map((r) => r.driver_id)));
    assert.deepEqual(subjects.constructorIds, new Set(rows.map((r) => r.constructor_id)));
    for (const conflict of gridDifferences(event)) {
      assert.ok(pitLaneReport(event.season, event.round, conflict.driverId)?.startsWith("https://www.formula1.com/"));
      assert.equal(pitLaneReport("2025", event.round, conflict.driverId), undefined);
      actual.push([event.id, conflict.driverId, conflict.archive, conflict.snapshot]);
      assert.equal(event.classification.rows.find((r) => r.driverId === conflict.driverId).change, null);
    }
  }
  assert.deepEqual(actual, [
    ["2026/6","bortoleto",23,16], ["2026/9","alonso",23,21], ["2026/21","lawson",23,7],
  ]);
});
