import archive from "../../../data/historical/metadata.json";
import { feature_count, total_records } from "../../../data/features/combined_metadata.json";
import {
  calendar, circuitDetails, completedRaces, currentConstructors, driverStandings,
  currentSeason, raceStart, resultsByRound, updateMetadata,
} from "./projectData";

export const dateLabel = (date: string) => new Date(date).toLocaleDateString("en-GB", {
  day: "2-digit", month: "short", year: "numeric", timeZone: "UTC",
});
export const shortName = (name: string) => name.replace(/^Andrea Kimi /, "Kimi ");
export const surname = (name: string) => name.split(" ").slice(-1)[0];

// Only metadata from the later archive crosses the snapshot boundary.
export const archiveInfo = {
  races: Object.entries(archive.season_statistics).find(([season]) => season === currentSeason)?.[1].completed_races,
  records: total_records,
  features: feature_count,
};

const photography = [
  { circuit: "marina_bay", image: "marina-bay", alt: "Marina Bay at night in 2012" },
  { circuit: "suzuka", image: "suzuka", alt: "Kimi Antonelli during Suzuka practice in 2025" },
  { circuit: "monza", image: "monza", alt: "Kimi Antonelli during Monza practice in 2025" },
];

export const featuredRaces = photography.flatMap((photo) => {
  const event = calendar.find((entry) => entry.circuit_id === photo.circuit && entry.season === currentSeason);
  if (!event || event.round > Number(updateMetadata.round)) return [];
  const race = completedRaces.find((entry) => entry.round === event.round && entry.season === event.season);
  const rows = resultsByRound[event.round] ?? [];
  if (!race || rows.length < 3) return [];

  const [winner, second] = rows;
  const name = shortName(winner.driver_name);
  const venue = photo.circuit === "marina_bay" ? "under the lights at " + event.locality : "at " + event.locality;
  const validGrid = (grid: number) => grid > 0 && grid <= rows.length;
  const start = validGrid(winner.grid) ? " from P" + winner.grid : "";
  const summary = winner.grid === 1
    ? `${name} converted pole into a win ${venue}.`
    : `${name} won${start} ${venue}, ahead of ${shortName(second.driver_name)}.`;
  const margin = /^\+\d+(\.\d+)?$/.test(second.time) ? second.time.slice(1) + "s" : second.time;
  const movers = rows.filter((row) => validGrid(row.grid) && /^(Finished|\+\d+ Laps?)$/.test(row.status))
    .map((row) => ({ ...row, gain: row.grid - row.position }))
    .sort((a, b) => b.gain - a.gain);
  const points = rows.reduce((sum, row) => sum + (row.team === winner.team ? row.points : 0), 0);

  return [{
    ...event, ...photo, laps: race.laps, summary, podium: rows.slice(0, 3),
    margin, mover: movers.find((row) => row.gain > 0), points,
  }];
});
export type FeaturedRace = (typeof featuredRaces)[number];

export const spotlightDriver = driverStandings.find((driver) => driver.code === "ANT" && driver.driver_name.includes("Antonelli"));
export const spotlightTeam = currentConstructors.find((team) => team.constructor_id === "mercedes");

const firstPending = calendar.findIndex((race) => race.round > Number(updateMetadata.round));
const firstCard = firstPending < 0 ? Math.max(0, calendar.length - 4) : Math.max(0, firstPending - 3);
export const calendarPreview = calendar.slice(firstCard, firstCard + 4).map((event) => {
  const circuit = circuitDetails.find((entry) => entry.grandPrixName === event.race_name);
  const result = completedRaces.find((race) => race.round === event.round && race.season === event.season);
  const start = event.time ? raceStart(event).getTime() : undefined;
  const upcomingStart = !result && start && start > Date.now() && event.round > (archiveInfo.races ?? 0) ? start : undefined;
  return { ...event, circuit, result, upcomingStart };
});
