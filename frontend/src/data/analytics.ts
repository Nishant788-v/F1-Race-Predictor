import type { Race, Result } from "./archive";
import { archiveYears, summarize, type Entry } from "./comparison";
import { mean } from "./profiles";

export type Group = "drivers" | "constructors";
export type Trend = "points" | "reliability" | "grid" | "form";
type Prior = (race: Race, result: Result) => { form: number | null; constructorPoints: number | null } | null;

export function field(events: Race[], group: Group) {
  const drivers = group === "drivers";
  const buckets = new Map<string, Entry[]>();
  for (const race of events) {
    for (const result of race.classification.rows) {
      const id = drivers ? result.driverId : result.teamId;
      const entries = buckets.get(id) ?? [];
      entries.push({ race, result });
      buckets.set(id, entries);
    }
  }
  return Array.from(buckets, ([id, entries]) => {
    const latest = entries[entries.length - 1].result;
    const stats = summarize(entries);
    const gps = new Set(entries.map((e) => e.race.id)).size;
    return {
      id,
      name: drivers ? latest.driver_name : latest.team,
      entries,
      stats,
      gps,
      perRace: stats.points! / gps,
    };
  }).sort((a, b) => b.stats.points! - a.stats.points! || a.name.localeCompare(b.name));
}
export type Participant = ReturnType<typeof field>[number];

export function seasonsFor(events: Race[], group: Group, id: string) {
  return archiveYears.map((year) => {
    const row = field(
      events.filter((r) => r.season === year),
      group,
    ).find((r) => r.id === id);
    return { year, gps: row?.gps ?? 0, average: row?.perRace ?? null, points: row?.stats.points ?? null };
  });
}

// Team points use a race as the denominator. Reliability counts each car start.
export function progression(events: Race[], subject: Participant, group: Group, prior?: Prior) {
  const byRace = new Map<string, Result[]>();
  for (const { race, result } of subject.entries) {
    const rows = byRace.get(race.id) ?? [];
    rows.push(result);
    byRace.set(race.id, rows);
  }
  let total = 0,
    starts = 0,
    finished = 0;
  return events.map((race) => {
    const rows = byRace.get(race.id);
    if (!rows) return null;
    const points = rows.reduce((sum, row) => sum + row.points, 0);
    total += points;
    starts += rows.filter((row) => row.state !== "DNS").length;
    finished += rows.filter((row) => row.finished).length;
    const paired = rows.filter((row) => row.change !== null);
    // Each constructor feature is repeated on its drivers' rows. Read it only once.
    const before = prior?.(race, rows[0]);
    return {
      points,
      total,
      reliability: starts ? (100 * finished) / starts : null,
      grid: mean(paired.map((row) => row.gridSlot!)),
      finish: mean(paired.map((row) => row.position)),
      form: (group === "drivers" ? before?.form : before?.constructorPoints) ?? null,
    };
  });
}

function trendSeries(
  events: Race[],
  ranking: Participant[],
  focus: Participant,
  group: Group,
  metric: Trend,
  prior?: Prior,
) {
  const selected = progression(events, focus, group, metric === "form" ? prior : undefined);
  if (metric === "grid")
    return [
      { name: "Starting grid", values: selected.map((r) => r?.grid ?? null) },
      { name: "Finish", values: selected.map((r) => r?.finish ?? null) },
    ];
  if (metric === "form")
    return [
      { name: "GP points", values: selected.map((r) => r?.points ?? null) },
      { name: "Pre-race average", values: selected.map((r) => r?.form ?? null) },
    ];
  const key = metric === "points" ? "total" : "reliability";
  return [focus, ...ranking.filter((r) => r.id !== focus.id).slice(0, 4)].map((subject) => {
    const data = subject === focus ? selected : progression(events, subject, group);
    return { name: subject.name, values: data.map((r) => r?.[key] ?? null) };
  });
}

export function trendData(
  events: Race[],
  ranking: Participant[],
  focus: Participant,
  group: Group,
  metric: Trend,
  prior?: Prior,
) {
  const series = trendSeries(events, ranking, focus, group, metric, prior);
  const severalYears = new Set(events.map((r) => r.season)).size > 1;
  const rows = events.map((race, i) => ({
    race,
    label: (severalYears ? race.season + " " : "") + "R" + race.round,
    values: series.map((line) => line.values[i]),
  }));
  return { names: series.map((line) => line.name), rows };
}
