import assert from "node:assert/strict";
import test from "node:test";
import { readFile } from "node:fs/promises";
import ts from "typescript";

// Run with node --test tests/competition.test.mjs from frontend, using its installed compiler.
const source = await readFile(new URL("../src/data/competition.ts", import.meta.url), "utf8");
const { outputText } = ts.transpileModule(source, {
  compilerOptions: { target: ts.ScriptTarget.ES2020, module: ts.ModuleKind.ESNext },
});
const { classifyRace, championshipGaps } = await import("data:text/javascript," + encodeURIComponent(outputText));

const result = (position, grid, status = "Finished", points = 0, team = "A", time = "") =>
  ({ position, grid, status, points, team, time });

test("Championship gaps preserve published tie-breaks without reordering the source", () => {
  const rows = [{ position: 3, points: 8 }, { position: 1, points: 10 }, { position: 2, points: 8 }];
  const sorted = championshipGaps(rows);
  assert.deepEqual(sorted.map(({ position, deficit, previous }) => [position, deficit, previous]),
    [[1, 0, null], [2, 2, 2], [3, 2, 0]]);
  assert.equal(rows[0].position, 3);
});

test("Valid changes include lapped finishes and distinguish retention from missing", () => {
  const race = classifyRace([result(1, 3), result(2, 2, "Lapped"), result(3, 1, "+1 Lap")]);
  assert.deepEqual(race.rows.map(r => r.change), [2, 0, -2]);
  assert.equal(race.finishes, 3);
  assert.equal(race.margin, null);
});

test("A zero, out-of-field or missing grid is never guessed", () => {
  const race = classifyRace([result(1, 0), result(2, 4), result(3, NaN)]);
  assert.ok(race.rows.every(r => r.change === null && r.gridSlot === null));
  assert.deepEqual(race.gainers, []);
  assert.deepEqual(race.losers, []);
});

test("DNS, withdrawals, DSQ and retirements are separate from finishes", () => {
  const statuses = ["Retired", "Collision", "Did not start", "Withdrew", "Disqualified", "Unclassified"];
  const race = classifyRace(statuses.map((status, i) => result(i + 1, 1, status)));
  assert.deepEqual(race.rows.map(r => r.state), ["DNF", "DNF", "DNS", "DNS", "DSQ", "Unclassified"]);
  assert.equal(race.retirements, 2);
  assert.equal(race.finishes, 0);
  assert.equal(race.podium.length, 0);
  assert.ok(race.rows.every(r => r.change === null));
});

test("Tied gains and team scores include every leader", () => {
  const race = classifyRace([result(2, 4, "Finished", 18, "B", "+0.050"), result(1, 3, "Finished", 25),
    result(3, 1, "Finished", 7, "B"), result(4, 2)]);
  assert.equal(race.margin, "0.050s");
  assert.deepEqual(race.leaders.map(r => r.points), [25, 25]);
  assert.deepEqual(race.gainers.map(r => r.position), [1, 2]);
  assert.deepEqual(race.losers.map(r => r.position), [3, 4]);
});

test("Incomplete points or timing never imply a winner or margin", () => {
  const race = classifyRace([result(1, 1, "Finished", NaN), result(2, 2, "Finished", 0, "B")]);
  assert.deepEqual(race.leaders, []);
  assert.equal(race.margin, null);
  assert.deepEqual(classifyRace([]).rows, []);
});
