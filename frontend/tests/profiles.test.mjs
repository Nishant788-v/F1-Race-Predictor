import assert from "node:assert/strict";
import test from "node:test";
import { readFileSync, existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { createServer } from "vite";

const root = fileURLToPath(new URL("../", import.meta.url));
const server = await createServer({
  root, configFile: false, server: { middlewareMode: true, hmr: false, watch: null, fs: { allow: [root + ".."] } },
  optimizeDeps: { noDiscovery: true },
});
const { profiles, profileAssets, ageAt, flagCodes } = await server.ssrLoadModule("/src/data/profiles.ts");
const { teams, carAssets } = await server.ssrLoadModule("/src/data/teams.ts");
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
const races = csv("race_results/completed_races.csv");
const entries = races.flatMap(({ round }) => csv("race_results/round_" + round.padStart(2, "0") + "_results.csv")
  .map((r) => ({ ...r, round: Number(round) })));
const finished = (r) => ["Finished", "Lapped"].includes(r.status);

test("Age uses the birthday, including the day itself", () => {
  assert.equal(ageAt("2000-06-15", new Date(2026, 5, 14)), 25);
  assert.equal(ageAt("2000-06-15", new Date(2026, 5, 15)), 26);
});

test("All portraits, flags and marks have local files and source credits", () => {
  for (const item of profileAssets) {
    assert.ok(existsSync(root + "public" + item.path));
    assert.ok(item.license && item.author && item.url && item.licenseUrl);
  }
  for (const p of profiles) {
    assert.equal(p.portrait.entity, p.id);
    assert.ok(profileAssets.some((a) => a.entity === flagCodes[p.nationality]));
    assert.match(p.bio.stats, /^https:\/\/www.statsf1.com/);
    assert.ok(p.bio.bio.split(" ").length >= 60);
  }
});

test("Season statistics and last team follow individual GP rows", () => {
  assert.equal(profiles.length, csv("live_driver_standings.csv").length);
  for (const p of profiles) {
    const rows = entries.filter((r) => +r.number === p.number);
    assert.equal(p.constructor.team, rows.at(-1).team);
    assert.equal(p.active, rows.at(-1).round === +races.at(-1).round);
    const positions = rows.filter(finished).map((r) => +r.position);
    const starts = rows.filter((r) => r.status !== "Did not start").length;
    const dnfs = rows.filter((r) => r.status === "Retired").length;
    assert.deepEqual(p.stats, {
      starts, dnfs, dnfRate: starts ? dnfs / starts : null,
      wins: positions.filter((pos) => pos === 1).length,
      podiums: positions.filter((pos) => pos <= 3).length,
      points: rows.reduce((sum, r) => sum + Number(r.points), 0),
      average: positions.length ? positions.reduce((a,b) => a+b, 0) / positions.length : null,
      best: positions.length ? Math.min(...positions) : null,
    });
  }
});

test("All form metrics match the corresponding pre-race row, including nulls", () => {
  const archive = csv("features/combined_features.csv");
  for (const p of profiles) {
    const last = entries.filter((r) => +r.number === p.number).at(-1);
    const row = archive.find((r) => r.driver_id === p.id && r.season === p.season && +r.round === last.round);
    const { code, number, round, ...metrics } = p.form;
    assert.equal(code, p.code);
    assert.equal(number, p.number);
    assert.equal(round, last.round);
    for (const [key, value] of Object.entries(metrics)) {
      assert.equal(value, row[key] === "" ? null : Number(row[key]));
    }
  }
});

const constructors = csv("live_constructor_standings.csv");
const total = (rows) => rows.reduce((sum, r) => sum + Number(r.points), 0);

test("Constructor profiles match the standings and car season, with credited local photography", () => {
  assert.equal(teams.length, constructors.length);
  for (const [i, team] of teams.entries()) {
    const source = constructors[i];
    assert.equal(team.team_id, source.constructor_id);
    for (const field of ["points", "wins", "position"]) assert.equal(team[field], +source[field]);
    assert.equal(team.nationality, source.nationality);
    assert.ok(flagCodes[team.nationality]);
    assert.equal(team.car.season, Number(source.season));
    assert.equal(team.car.entity, team.team_id);
    assert.ok(team.older.every((item) => item.season < team.car.season));
    assert.ok(team.bio.intro.split(" ").length >= 80);
    assert.equal(team.bio.official, team.car.reference);
    assert.ok(team.bio.timeline.every((event, j, events) => !j || event.year >= events[j-1].year));
  }
  for (const asset of carAssets) {
    assert.ok(existsSync(root + "public" + asset.path));
    assert.ok(asset.model && asset.power && asset.author && asset.license && asset.licenseUrl);
    assert.ok(asset.url.includes("File:" + asset.season + "_"));
  }
});

test("Round-specific line-ups and points reconcile across all constructors and substitutions", () => {
  let accounted = 0;
  for (const team of teams) {
    const rows = entries.filter((row) => row.team === team.team);
    const roster = new Set(rows.map((row) => +row.number));
    const members = [...team.lineup, ...team.previous];
    assert.equal(members.length, roster.size);
    for (const n of roster) {
      const subset = rows.filter((r) => +r.number === n);
      const m = members.find(({ driver }) => driver.number === n);
      assert.equal(m.active, subset.some((r) => r.round === +races.at(-1).round));
      assert.equal(m.starts, subset.filter((r) => r.status !== "Did not start").length);
      assert.equal(m.points, total(subset));
      accounted += subset.length;
    }
    const positions = rows.filter(finished).map((r) => +r.position);
    const starts = rows.filter((r) => r.status !== "Did not start").length;
    const dnfs = rows.filter((r) => r.status === "Retired").length;
    assert.equal(team.stats.dnfRate, dnfs / starts);
    assert.equal(team.stats.points, total(rows));
    assert.equal(team.stats.wins, positions.filter((n) => n === 1).length);
    assert.equal(team.stats.podiums, positions.filter((n) => n <= 3).length);
    assert.equal(team.stats.best, Math.min(...positions));
    assert.equal(team.stats.average, positions.reduce((a,b) => a+b, 0) / positions.length);
  }
  assert.equal(accounted, entries.length);
});

test("Race charts, circuit rankings and five-race totals agree with race CSVs", () => {
  for (const team of teams) {
    const rows = entries.filter((r) => r.team === team.team);
    const results = races.map(({ round }) => {
      const group = rows.filter((r) => r.round === +round);
      return { round: +round, points: total(group), best: Math.min(...group.filter(finished).map((r) => +r.position)) };
    });
    assert.equal(team.chart.length, results.length);
    for (const [i, result] of results.entries()) {
      const row = team.chart[i];
      assert.equal(row.Points, result.points);
      assert.equal(row.Retirements, rows.filter((r) => r.round === result.round && r.status === "Retired").length);
      const window = rows.filter((r) => r.round <= result.round && r.round > result.round - 5);
      assert.equal(row["Five-race average"], i < 4 ? null : total(window) / 5);
    }
    const recent = rows.filter((r) => r.round > +races.at(-1).round - 5);
    assert.equal(team.form.points, total(recent));
    assert.equal(team.form.podiums, recent.filter((r) => finished(r) && +r.position <= 3).length);
    assert.equal(team.form.dnfs, recent.filter((r) => r.status === "Retired").length);
    const ranking = total(rows) ? results.filter((r) => r.points).sort((a,b) => b.points - a.points)
      : results.filter((r) => Number.isFinite(r.best)).sort((a,b) => a.best - b.best);
    assert.deepEqual(team.best.map((r) => r.round), ranking.slice(0, 3).map((r) => r.round));
  }
});

test("Each archived car shows only its own constructor and year's Grand Prix results", () => {
  const history = csv("historical/driver_race_results.csv");
  for (const team of teams) {
    for (const car of team.older) {
      const rows = history.filter((r) => r.constructor_id === team.team_id && Number(r.season) === car.season);
      assert.ok(rows.length);
      assert.deepEqual(car.results, {
        races: new Set(rows.map((r) => r.round)).size,
        points: total(rows),
        wins: rows.filter((r) => r.finish_position === "1").length,
        podiums: rows.filter((r) => ["1", "2", "3"].includes(r.finish_position)).length,
      });
    }
  }
});
