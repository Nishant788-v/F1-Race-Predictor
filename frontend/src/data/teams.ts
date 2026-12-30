import { currentConstructors, currentSeason } from "./projectData";
import { cutoff, performance, profiles, seasonRaces } from "./profiles";
import histories from "./teamProfiles.json";
import cars from "./carAssets.json";

export const carAssets = cars;

// Driver affiliations and points follow each race entry, including substitutions.
export const teams = currentConstructors.map((team) => {
  const id = team.team_id;
  const races = seasonRaces.map((race) => {
    const rows = race.entries.filter((entry) => entry.teamId === id);
    return { ...performance(rows), round: race.round, race: race.race_name, circuit: race.circuit_name, rows };
  }).filter((race) => race.rows.length);
  const entries = races.flatMap((race) => race.rows);
  const members = profiles.flatMap((driver) => {
    const rows = entries.filter((entry) => entry.number === driver.number);
    return rows.length ? [{ driver, active: rows.some((entry) => entry.round === cutoff), ...performance(rows) }] : [];
  });
  const season = Number(currentSeason);
  const fleet = cars.filter((item) => item.entity === id);
  const car = fleet.find((item) => item.season === season);
  const recent = races.slice(-5).reverse();
  const scored = races.filter((race) => race.points > 0);
  const best = scored.length
    ? scored.sort((a,b) => b.points - a.points || a.round - b.round)
    : races.filter((race) => race.best !== null).sort((a,b) => a.best! - b.best! || a.round - b.round);
  const chart = races.map(({ race, round, points, dnfs }, i) => {
    const window = races.slice(Math.max(0, i - 4), i + 1);
    return { race, round, Points: points, Retirements: dnfs,
      "Five-race average": window.length < 5 ? null : window.reduce((n, entry) => n + entry.points, 0) / 5 };
  });
  return {
    ...team, car, bio: histories[id], older: fleet.filter((item) => item.season < season),
    stats: performance(entries), chart, recent, best: best.slice(0, 3),
    form: performance(recent.flatMap((race) => race.rows)),
    lineup: members.filter((m) => m.active), previous: members.filter((m) => !m.active),
  };
});
export type Team = typeof teams[number];
