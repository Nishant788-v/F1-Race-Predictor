import { classifyRace } from "./competition";
import { currentSeason, completedRaces, updateMetadata, resultsByRound, currentConstructors, driverStandings } from "./projectData";
import form from "./profileForm.json";
import bios from "./driverProfiles.json";
import assets from "./profileAssets.json";

export type DriverId = keyof typeof bios;
export type ProfileAsset = typeof assets[number];
export const profileAssets: ProfileAsset[] = assets;
export const flagCodes: Record<string, string> = {
  Argentine: "AR", Australian: "AU", Austrian: "AT", Belgian: "BE", Brazilian: "BR", British: "GB",
  Canadian: "CA", Dutch: "NL", Finnish: "FI", French: "FR", German: "DE", Italian: "IT", Japanese: "JP",
  Mexican: "MX", Monegasque: "MC", "New Zealander": "NZ", Spanish: "ES", Thai: "TH", American: "US",
};

export const cutoff = Number(updateMetadata.round);
const teams = new Map(currentConstructors.map((team) => [team.team, team]));
export const seasonRaces = completedRaces.filter((race) => race.season === currentSeason && race.round <= cutoff)
  .map((race) => ({ ...race, entries: classifyRace(resultsByRound[race.round] ?? []).rows.map((row) => ({
    ...row, teamId: teams.get(row.team)?.team_id, round: race.round, race: race.race_name, venue: race.circuit_name,
  })) }));
export type Entry = typeof seasonRaces[number]["entries"][number];

export const mean = (values: number[]) => values.length ? values.reduce((a, b) => a + b, 0) / values.length : null;
export function performance(rows: Entry[]) {
  const finishes = rows.filter((row) => row.finished).map((row) => row.position);
  const starts = rows.filter((row) => row.state !== "DNS").length;
  const dnfs = rows.filter((row) => row.state === "DNF").length;
  return {
    starts, dnfs, dnfRate: starts ? dnfs / starts : null,
    points: rows.reduce((sum, row) => sum + row.points, 0),
    wins: finishes.filter((n) => n === 1).length,
    podiums: finishes.filter((n) => n <= 3).length,
    average: mean(finishes), best: finishes.length ? Math.min(...finishes) : null,
  };
}

export function ageAt(birth: string, date = new Date()) {
  const [year, month, day] = birth.split("-").map(Number);
  const pending = date.getMonth() + 1 < month || (date.getMonth() + 1 === month && date.getDate() < day);
  return date.getFullYear() - year - Number(pending);
}

if (form.season !== currentSeason || form.cutoff !== cutoff) throw Error("Rebuild the driver form extract for this round");
export const profiles = driverStandings.map((driver) => {
  const id = (Object.keys(form.drivers) as DriverId[]).find((key) => form.drivers[key].code === driver.code);
  if (!id || form.drivers[id].number !== driver.number) throw Error("Unknown driver identity: " + driver.code);
  const entries = seasonRaces.flatMap((race) => race.entries.filter((row) => row.number === driver.number));
  const latest = entries[entries.length - 1];
  const team = teams.get(latest?.team ?? driver.team);
  if (!team) throw Error("Missing constructor for " + id);
  return {
    ...driver, id, bio: bios[id], form: form.drivers[id], entries, constructor: team,
    active: latest?.round === cutoff, stats: performance(entries),
    portrait: assets.find((asset) => asset.type === "portrait" && asset.entity === id)!,
  };
});
export type Profile = typeof profiles[number];
