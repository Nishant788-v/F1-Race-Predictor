import driversCsv from "../../../drivers.csv?raw";
import circuitsCsv from "../../../circuits.csv?raw";
import driverStandingsCsv from "../../../data/live_driver_standings.csv?raw";
import constructorStandingsCsv from "../../../data/live_constructor_standings.csv?raw";
import calendarCsv from "../../../data/race_results/race_calendar.csv?raw";
import completedRacesCsv from "../../../data/race_results/completed_races.csv?raw";
import metadata from "../../../data/standings_metadata.json";
import { circuitProfiles } from "./circuitProfiles";
import type { CircuitProfile } from "./circuitProfiles";
import { referenceTeamIdForDriver, teamIdFromSnapshot, teamReferences } from "./referenceProfiles";
import type { TeamId } from "./referenceProfiles";

export type LocalDriver = {
  number: number;
  name: string;
  team: string;
  nationality: string;
  season_points: number;
  season_wins: number;
  season_podiums: number;
  world_championships: number;
};

export type Circuit = {
  circuit_id: number;
  circuit_name: string;
  location: string;
  country: string;
  track_length_km: number;
  number_of_laps: number;
  race_distance_km: number;
  first_grand_prix: number;
};

export type DriverStanding = {
  position: number;
  number: number;
  code: string;
  driver_name: string;
  team: string;
  nationality: string;
  points: number;
  wins: number;
  season: string;
  round: string;
};

export type ConstructorStanding = {
  position: number;
  constructor_id: string;
  team: string;
  nationality: string;
  points: number;
  wins: number;
  season: string;
  round: string;
};

export type CalendarRace = {
  season: string;
  round: number;
  race_name: string;
  circuit_id: string;
  circuit_name: string;
  locality: string;
  country: string;
  date: string;
  time: string;
};

export type CompletedRace = {
  season: string;
  round: number;
  race_name: string;
  circuit_name: string;
  date: string;
  winner: string;
  winning_team: string;
  laps: number;
  total_finishers: number;
};

export type ResultRow = {
  position: number;
  number: number;
  driver_name: string;
  team: string;
  grid: number;
  laps: number;
  status: string;
  points: number;
  time: string;
};

export type CurrentDriver = DriverStanding & {
  team_id: TeamId;
  display_team: string;
  career_titles?: number;
  local_record_available: boolean;
};

export type CurrentConstructor = ConstructorStanding & {
  team_id: TeamId;
  display_name: string;
};

type CsvRecord = Record<string, string>;

export function parseCsv(raw: string): CsvRecord[] {
  const rows: string[][] = [];
  let field = "";
  let row: string[] = [];
  let quoted = false;

  for (let index = 0; index < raw.length; index += 1) {
    const character = raw[index];
    if (quoted && character === '"' && raw[index + 1] === '"') {
      field += '"';
      index += 1;
    } else if (character === '"') {
      quoted = !quoted;
    } else if (character === "," && !quoted) {
      row.push(field.trim());
      field = "";
    } else if ((character === "\n" || character === "\r") && !quoted) {
      if (character === "\r" && raw[index + 1] === "\n") index += 1;
      row.push(field.trim());
      if (row.some((value) => value.length > 0)) rows.push(row);
      row = [];
      field = "";
    } else {
      field += character;
    }
  }
  if (field.length > 0 || row.length > 0) {
    row.push(field.trim());
    rows.push(row);
  }

  const [headers = [], ...records] = rows;
  return records.map((values) =>
    Object.fromEntries(headers.map((header, index) => [header, values[index] ?? ""])),
  );
}

const number = (value: string) => Number(value || 0);

export const localDrivers: LocalDriver[] = parseCsv(driversCsv).map((row) => ({
  number: number(row.number),
  name: row.name,
  team: row.team,
  nationality: row.nationality,
  season_points: number(row.season_points),
  season_wins: number(row.season_wins),
  season_podiums: number(row.season_podiums),
  world_championships: number(row.world_championships),
}));

export type CircuitDetail = Circuit & {
  round: number | null;
  grandPrixName: string;
  circuitType: CircuitProfile["circuitType"] | null;
  circuitTypeLabel: string;
  turns: number | null;
  lapRecord: CircuitProfile["lapRecord"];
  mapImage?: string;
  attribution?: CircuitProfile["attribution"];
  note?: string;
};

export const circuits: Circuit[] = parseCsv(circuitsCsv).map((row) => ({
  circuit_id: number(row.circuit_id),
  circuit_name: row.circuit_name,
  location: row.location,
  country: row.country,
  track_length_km: number(row.track_length_km),
  number_of_laps: number(row.number_of_laps),
  race_distance_km: number(row.race_distance_km),
  first_grand_prix: number(row.first_grand_prix),
}));

export const circuitDetails: CircuitDetail[] = circuits.map((circuit) => {
  const profile = circuitProfiles[circuit.circuit_id];
  return {
    ...circuit,
    round: profile?.round ?? null,
    grandPrixName: profile?.grandPrixName ?? "Grand Prix unavailable",
    circuitType: profile?.circuitType ?? null,
    circuitTypeLabel: profile?.circuitTypeLabel ?? "Unspecified circuit type",
    turns: profile?.turns ?? null,
    lapRecord: profile?.lapRecord ?? null,
    mapImage: profile?.mapImage,
    attribution: profile?.attribution,
    note: profile?.note,
  };
});

export const driverStandings: DriverStanding[] = parseCsv(driverStandingsCsv).map((row) => ({
  position: number(row.position),
  number: number(row.number),
  code: row.code,
  driver_name: row.driver_name,
  team: row.team,
  nationality: row.nationality,
  points: number(row.points),
  wins: number(row.wins),
  season: row.season,
  round: row.round,
}));

export const constructorStandings: ConstructorStanding[] = parseCsv(constructorStandingsCsv).map((row) => ({
  position: number(row.position),
  constructor_id: row.constructor_id,
  team: row.team,
  nationality: row.nationality,
  points: number(row.points),
  wins: number(row.wins),
  season: row.season,
  round: row.round,
}));

export const calendar: CalendarRace[] = parseCsv(calendarCsv).map((row) => ({
  season: row.season,
  round: number(row.round),
  race_name: row.race_name,
  circuit_id: row.circuit_id,
  circuit_name: row.circuit_name,
  locality: row.locality,
  country: row.country,
  date: row.date,
  time: row.time,
}));

export const completedRaces: CompletedRace[] = parseCsv(completedRacesCsv).map((row) => ({
  season: row.season,
  round: number(row.round),
  race_name: row.race_name,
  circuit_name: row.circuit_name,
  date: row.date,
  winner: row.winner,
  winning_team: row.winning_team,
  laps: number(row.laps),
  total_finishers: number(row.total_finishers),
}));

const resultModules = import.meta.glob<string>(
  "../../../data/race_results/round_*_results.csv",
  { eager: true, query: "?raw", import: "default" },
);

// Zero laps or points are meaningful. Keep an absent result cell distinguishable.
const resultNumber = (value: string) => value?.trim() ? Number(value) : Number.NaN;

export const resultsByRound: Record<number, ResultRow[]> = Object.fromEntries(
  Object.entries(resultModules).map(([path, raw]) => {
    const match = path.match(/round_(\d+)_results\.csv$/);
    const rows = parseCsv(raw).map((row) => ({
      position: resultNumber(row.position),
      number: resultNumber(row.number),
      driver_name: row.driver_name,
      team: row.team,
      grid: resultNumber(row.grid),
      laps: resultNumber(row.laps),
      status: row.status,
      points: resultNumber(row.points),
      time: row.time,
    }));
    return [number(match?.[1] ?? "0"), rows];
  }),
);

export const updateMetadata = metadata;

// `drivers.csv` predates the transactional V0.4 standings snapshot and does
// not carry a season or round. It is therefore career context only. Current
// points, wins, teams and positions always come from the one V0.4 snapshot.
const localDriverByNumber = new Map(localDrivers.map((driver) => [driver.number, driver]));
const teamAliases: Record<string, string> = {
  "Red Bull Racing": "Red Bull",
  "Racing Bulls": "RB F1 Team",
};

export const canonicalTeam = (team: string) => teamAliases[team] ?? team;
export const currentDrivers: CurrentDriver[] = driverStandings.flatMap((standing) => {
  const teamId = referenceTeamIdForDriver(standing.number, standing.team);
  if (!teamId) return [];
  const local = localDriverByNumber.get(standing.number);
  return [{
    ...standing,
    team_id: teamId,
    display_team: teamReferences[teamId].displayName,
    career_titles: local?.world_championships,
    local_record_available: Boolean(local),
  }];
});
export const currentConstructors: CurrentConstructor[] = constructorStandings.flatMap((standing) => {
  const teamId = teamIdFromSnapshot(standing.team, standing.constructor_id);
  return teamId ? [{ ...standing, team_id: teamId, display_name: teamReferences[teamId].displayName }] : [];
});
export const driversForTeam = (teamId: TeamId) => currentDrivers.filter((driver) => driver.team_id === teamId);
export const primaryDriversForTeam = (teamId: TeamId) => teamReferences[teamId].primaryDriverNumbers.flatMap((number) => currentDrivers.find((driver) => driver.number === number) ?? []);
export const additionalSnapshotDriversForTeam = (teamId: TeamId) => driversForTeam(teamId).filter((driver) => !teamReferences[teamId].primaryDriverNumbers.includes(driver.number));
export const currentSeason = updateMetadata.season;
export const raceStart = (race: CalendarRace) => new Date(`${race.date}T${race.time || "12:00:00Z"}`);
export const upcomingRace = calendar.find((race) => !Number.isNaN(raceStart(race).getTime()) && raceStart(race).getTime() > Date.now());
export const latestCompletedRace = completedRaces[completedRaces.length - 1];
export const formatDate = (date: string) =>
  new Intl.DateTimeFormat("en", { day: "2-digit", month: "short", year: "numeric" }).format(
    new Date(`${date}T12:00:00Z`),
  );
