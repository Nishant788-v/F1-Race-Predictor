import assert from "node:assert/strict";
import test from "node:test";
import { createHash } from "node:crypto";
import { existsSync, readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { createServer } from "vite";

const root = fileURLToPath(new URL("../", import.meta.url));
const server = await createServer({
  root, configFile: false, server: { middlewareMode: true, hmr: false, watch: null, fs: { allow: [root + ".."] } },
  optimizeDeps: { noDiscovery: true },
});
const { stories, filterStories, defaults, hrefFor, matches, refresh, illustration, photoFor, relatedTo } =
  await server.ssrLoadModule("/src/data/paddock.ts");
const { routeFromHash, hashForRoute } = await server.ssrLoadModule("/src/hooks/useAppNavigation.ts");
const { profiles } = await server.ssrLoadModule("/src/data/profiles.ts");
const { teams } = await server.ssrLoadModule("/src/data/teams.ts");
const { raceIndex } = await server.ssrLoadModule("/src/data/archive.ts");
const { readFeed, stale } = await server.ssrLoadModule("/src/hooks/usePaddock.ts");
await server.close();

const find = (filters) => filterStories(stories, { ...defaults, ...filters });
test("Snapshot counts, hashes, unique identities and dates", () => {
  const data = readFileSync(root + "../data/paddock/news.json");
  assert.equal(createHash("sha256").update(data).digest("hex"), refresh.sha256);
  assert.equal(stories.length, refresh.count);
  for (const field of ["id","url"]) assert.equal(new Set(stories.map((s) => s[field])).size, stories.length);
  for (const item of stories) {
    assert.ok(Number.isFinite(Date.parse(item.date)));
    assert.ok(item.title && item.source);
    assert.equal(new URL(item.url).protocol, "https:");
  }
});

test("External titles always go straight to their publisher, briefs have reversible URLs", () => {
  for (const item of stories) {
    if (item.external) {
      assert.equal(hrefFor(item), item.url);
      assert.equal(item.summary, undefined);
      continue;
    }
    assert.ok(item.summary && item.takeaways.length);
    const route = routeFromHash(hrefFor(item));
    assert.deepEqual(route, { page: "paddock", story: item.id });
    assert.equal(hashForRoute(route), hrefFor(item));
    assert.ok(!relatedTo(item).includes(item));
  }
  assert.equal(hashForRoute(routeFromHash("#/paddock")), "#/paddock");
});

test("Every illustration is local and credited", () => {
  for (const item of stories) {
    const photo = photoFor(illustration(item));
    assert.ok(photo?.author && photo.license && photo.licenseUrl && photo.url);
    assert.ok(existsSync(root + "public" + photo.path));
  }
});

test("Each entity resolves, events match circuits and rounds remain season specific", () => {
  for (const item of stories) {
    assert.ok(item.teams.every((team) => teams.some((t) => t.team_id === team)));
    assert.ok(item.drivers.every((driver) => profiles.some((p) => p.id === driver)));
    if (item.event) {
      assert.equal(raceIndex.get(item.event).circuitId, item.circuit);
      assert.equal(matches(item, { event: item.event.replace("2026", "2025") }), false);
      assert.equal(matches(item, { circuit: item.circuit }), true);
    }
  }
});

test("Team matches never conflate Racing Bulls with Red Bull Racing", () => {
  const item = { teams: ["rb"], drivers: ["lawson"] };
  assert.equal(matches(item, { team: "red_bull" }), false);
  assert.equal(matches(item, { team: "rb" }), true);
  assert.equal(matches(item, { driver: "lawson" }), true);
});

test("Search supports accents and intersects dates, sources and entities", () => {
  const item = { title: "Pérez stays", teams: ["cadillac"], drivers: ["perez"],
    date: "2026-11-18T21:25:06Z", category: "Driver Market", source: "Formula 1" };
  const criteria = { ...defaults, query: " STAYS perez ", team: "cadillac", driver: "perez",
    source: "Formula 1", date: "2026-11-18", category: "Driver Market" };
  assert.deepEqual(filterStories([item], criteria), [item]);
  for (const key of ["query","team","driver","date","category","source"]) {
    assert.deepEqual(filterStories([item], {...criteria, [key]:"unmatched"}), []);
  }
});

test("Empty selections, sorting and immutability", () => {
  const original = JSON.stringify(stories);
  assert.deepEqual(filterStories([], defaults), []);
  assert.deepEqual(find({ query: "not-a-story-id-ever" }), []);
  const asc = find({ oldest: true }).map((r) => r.date);
  assert.deepEqual(asc, find({}).map((r) => r.date).reverse());
  assert.equal(JSON.stringify(stories), original);
});

const wire = { source: "Formula 1", category: "News", external: true, drivers: [], teams: [],
  title: "Test", id: "f1-1234567890abcdef", date: "2026-01-01T01:00:00Z",
  url: "https://www.formula1.com/en/latest/article/story.ABc00000000" };
const payload = { schema: 1, updated: "2026-01-01T02:00:00Z", headlines: [wire] };
const now = Date.parse(payload.updated);

test("Delivery keeps curated stories, deduplicates headlines, and orders both by publication", () => {
  const newer = { ...wire, date: payload.updated, url: wire.url + "2", id: "f1-1234567890abcdee" };
  const rows = readFeed({ ...payload, headlines: [wire, newer, wire] }, now);
  assert.deepEqual(rows.filter((r) => r.external).map((r) => r.id), [newer.id, wire.id]);
  assert.deepEqual(rows.filter((r) => !r.external), stories.filter((r) => !r.external));
  assert.equal(hrefFor(rows.find((r) => r.external)), newer.url);
});

test("Delivery rejects unsafe links, empty feeds, invalid IDs and future publication", () => {
  for (const change of [{ url: "javascript:alert(1)" }, { url: wire.url + "?next=x" }, { date: "unknown" },
    { date: "2026-01-02T00:00:00Z" }, { title: "<b>Unsafe</b>" }, { id: "test" }, { source: "Unknown" },
    { external: false }, { drivers: ["../x"] }]) {
    assert.throws(() => readFeed({ ...payload, headlines: [{ ...wire, ...change }] }, now));
  }
  assert.throws(() => readFeed({ ...payload, headlines: [] }, now));
  assert.throws(() => readFeed(payload, now-1));
  const rows = readFeed({ ...payload, headlines: [{ ...wire, summary: "untrusted", image: "unknown" }] }, now);
  assert.equal(rows.find((r) => r.external).summary, undefined);
});

test("A news lull does not imply a failed check, older or invalid checks show a warning", () => {
  assert.equal(stale(payload.updated, now+3600000), false);
  assert.equal(stale(payload.updated, now+10800001), true);
  assert.equal(stale("invalid", now), true);
});
