import { drivers, races } from "./archive";
import type { Race, Result } from "./archive";
import { mean, profiles } from "./profiles";

export const byDriver = new Map(profiles.map(p => [String(p.id), p]));
export const archiveYears = [...new Set(races.map(r => r.season))].reverse();
export const last = <T,>(rows: T[]): T | undefined => rows[rows.length - 1];

export function entries(events: Race[], id: string) {
  return events.flatMap(race => {
    const result = race.classification.rows.find(row => row.driverId === id);
    return result ? [{ race, result }] : [];
  });
}
export type Entry = ReturnType<typeof entries>[number];
export const roster = [...drivers].map(([id, name]) => ({
  id, name, profile: byDriver.get(id), latest: last(entries(races, id))!,
})).sort((a,b) => a.name.localeCompare(b.name));

export const position = (r: Result) => r.finished && /^\d+$/.test(r.positionText) ? r.position : null;
export const resultText = (r: Result) => position(r) === null ? r.state : "P" + r.position;
const grid = (r: Result) => r.state === "DNS" ? null : r.gridSlot;
const fraction = (count: number, n: number) => n ? count / n : null;

export function summarize(rows: Entry[]) {
  const results = rows.map(row => row.result);
  const starts = results.filter(r => r.state !== "DNS");
  const slots = starts.flatMap(r => grid(r) ?? []);
  const gains = starts.flatMap(r => r.change ?? []);
  const places = results.flatMap(r => position(r) ?? []);
  const average = mean(places);
  const dnfs = starts.filter(r => r.state === "DNF").length;
  const finished = starts.filter(r => r.finished).length;
  const points = results.map(r => r.points);
  return {
    rows, count: results.length, starts: starts.length, classified: places.length,
    wins: places.filter(p => p === 1).length, podiums: places.filter(p => p <= 3).length,
    topTen: places.filter(p => p <= 10).length, best: places.length ? Math.min(...places) : null,
    average, spread: places.length < 2 ? null :
      Math.sqrt(mean(places.map(p => (p - average!) ** 2))!),
    points: points.length ? points.reduce((a,b) => a+b, 0) : null, averagePoints: mean(points),
    grid: mean(slots), gridCount: slots.length, gain: mean(gains), gainCount: gains.length,
    dnfs, dnfRate: fraction(dnfs, starts.length), finishRate: fraction(finished, starts.length),
    streak: starts.length ? starts.reduce((n,r) => r.finished ? n + 1 : 0, 0) : null,
  };
}

export type Direction = "higher" | "lower";
export function leader(a: number | null, b: number | null, direction?: Direction) {
  if (!direction || a === null || b === null || a === b || !Number.isFinite(a) || !Number.isFinite(b)) return null;
  return (direction === "lower" ? a < b : a > b) ? 0 : 1;
}

export function compare(events: Race[], left: string, right: string) {
  const sides = [left, right].map(id => {
    const rows = entries(events, id);
    let points = 0, starts = 0, finishes = 0;
    const timeline = new Map(rows.map((row, i) => {
      points += row.result.points;
      if (row.result.state !== "DNS") starts++;
      if (row.result.finished) finishes++;
      return [row.race.id, {
        result: row.result, finish: position(row.result), grid: grid(row.result), points,
        form: mean(rows.slice(Math.max(0,i-4),i+1).map(e => e.result.points)),
        reliability: starts ? 100 * finishes / starts : null,
      }];
    }));
    return { id, stats: summarize(rows), recent: summarize(rows.slice(-5)), timeline };
  });
  const series = events.map(race => ({
    race, a: sides[0].timeline.get(race.id), b: sides[1].timeline.get(race.id),
  }));
  const shared = series.flatMap(({ race, a, b }) => !a || !b ? [] : [{
    race, left: a.result, right: b.result, winner: leader(a.finish, b.finish, "lower"),
    eligible: a.finish !== null && b.finish !== null,
  }]);
  const victories = sides.map((_,i) => shared.filter(r => r.winner === i).length);
  return { sides, series, shared, victories, eligible: shared.filter(r => r.eligible).length };
}
export type Comparison = ReturnType<typeof compare>;

// A cutoff belongs to a specific event, even when the selection spans several seasons.
export function previewEvents(data: Comparison) {
  return data.series.filter(e => e.a || e.b).reverse();
}

export function previewEvent(events: Comparison["series"], detail?: string) {
  return detail === undefined
    ? events.find(e => e.a && e.b) ?? events[0]
    : events.find(e => e.race.id.replace("/", "-") === detail);
}
