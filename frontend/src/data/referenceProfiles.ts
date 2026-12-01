// Verified supplemental facts from the user-provided Phase 2 reference notes.
// Current championship positions, points, and wins deliberately do not live here.

export type TeamId =
  | "mercedes" | "ferrari" | "red_bull" | "mclaren" | "rb" | "alpine"
  | "haas" | "audi" | "williams" | "aston_martin" | "cadillac";

export type TeamReference = {
  id: TeamId;
  displayName: string;
  primaryDriverNumbers: number[];
};

export const teamReferences: Record<TeamId, TeamReference> = {
  mercedes: { id: "mercedes", displayName: "Mercedes", primaryDriverNumbers: [63, 12] },
  ferrari: { id: "ferrari", displayName: "Ferrari", primaryDriverNumbers: [16, 44] },
  red_bull: { id: "red_bull", displayName: "Red Bull Racing", primaryDriverNumbers: [3, 6] },
  mclaren: { id: "mclaren", displayName: "McLaren", primaryDriverNumbers: [1, 81] },
  rb: { id: "rb", displayName: "Racing Bulls", primaryDriverNumbers: [30, 41] },
  alpine: { id: "alpine", displayName: "Alpine", primaryDriverNumbers: [10, 43] },
  haas: { id: "haas", displayName: "Haas F1 Team", primaryDriverNumbers: [87, 51] },
  audi: { id: "audi", displayName: "Audi", primaryDriverNumbers: [27, 5] },
  williams: { id: "williams", displayName: "Williams", primaryDriverNumbers: [55, 23] },
  aston_martin: { id: "aston_martin", displayName: "Aston Martin", primaryDriverNumbers: [14, 18] },
  cadillac: { id: "cadillac", displayName: "Cadillac", primaryDriverNumbers: [11, 77] },
};

const snapshotTeamIds: Record<string, TeamId> = {
  Mercedes: "mercedes", Ferrari: "ferrari", "Red Bull": "red_bull", McLaren: "mclaren",
  "RB F1 Team": "rb", "Alpine F1 Team": "alpine", "Haas F1 Team": "haas", Audi: "audi",
  Williams: "williams", "Aston Martin": "aston_martin", "Cadillac F1 Team": "cadillac",
};

const referenceDriverTeams: Record<number, TeamId> = Object.fromEntries(
  Object.values(teamReferences).flatMap((team) => team.primaryDriverNumbers.map((number) => [number, team.id])),
) as Record<number, TeamId>;

export function teamIdFromSnapshot(team: string, constructorId?: string): TeamId | undefined {
  if (constructorId && constructorId in teamReferences) return constructorId as TeamId;
  return snapshotTeamIds[team];
}

export function referenceTeamIdForDriver(number: number, snapshotTeam: string): TeamId | undefined {
  return referenceDriverTeams[number] ?? teamIdFromSnapshot(snapshotTeam);
}

export type CareerStatistic = { label: string; value: string };
export type EditorialDriverReference = {
  biography: string[];
  highlights: string[];
  careerStatistics: CareerStatistic[];
  seasonDetailStatistics?: CareerStatistic[];
};

export const driverProfileReferences: Partial<Record<number, EditorialDriverReference>> = {
  12: {
    biography: [
      "Andrea Kimi Antonelli is an Italian driver from Bologna whose rise through karting and junior single-seaters brought him to Mercedes at a notably young age.",
      "After taking Italian and ADAC F4 titles in 2022, followed by two Formula Regional championships in 2023, he moved directly into Formula 2 before Mercedes confirmed him for Formula 1.",
    ],
    highlights: [
      "Won the Italian and ADAC F4 championships in 2022.",
      "Won Formula Regional Middle East and European titles in 2023.",
      "Won Formula 2 races at Silverstone and the Hungaroring.",
      "Was announced by Mercedes as Lewis Hamilton's replacement after the 2024 Italian Grand Prix.",
    ],
    careerStatistics: [
      { label: "Grands Prix entered", value: "46" },
      { label: "Career points", value: "577" },
      { label: "Best finish", value: "1st (10 wins)" },
    ],
    seasonDetailStatistics: [
      { label: "Grand Prix races", value: "22" },
      { label: "Grand Prix points", value: "396" },
      { label: "Grand Prix podiums", value: "17" },
      { label: "Grand Prix poles", value: "7" },
      { label: "Fastest laps", value: "9" },
      { label: "DNFs", value: "1" },
      { label: "Sprint points", value: "31" },
      { label: "Sprint wins", value: "1" },
    ],
  },
  16: {
    biography: [
      "Charles Leclerc is a Monegasque driver from Monte Carlo who progressed from championship-winning junior campaigns to Formula 1 in 2018.",
      "He joined Ferrari for 2019 and secured his first Formula 1 wins that season at Spa and Monza after winning both GP3 and Formula 2 on his way to the grid.",
    ],
    highlights: [
      "Won the GP3 and Formula 2 championships before Formula 1.",
      "Made his Formula 1 debut in 2018 and joined Ferrari in 2019.",
      "Took his first Formula 1 wins at Spa and Monza in 2019.",
      "Recorded three wins, 11 podiums and nine poles in 2022.",
    ],
    careerStatistics: [
      { label: "Grands Prix entered", value: "193" },
      { label: "Career points", value: "1,928" },
      { label: "Best finish", value: "1st (9 wins)" },
      { label: "Career podiums", value: "56" },
      { label: "Pole positions", value: "27" },
      { label: "World championships", value: "0" },
      { label: "DNFs", value: "26" },
    ],
  },
};

export type EditorialTeamReference = {
  fullName: string;
  information: CareerStatistic[];
  history: string;
  seasonDetailStatistics: CareerStatistic[];
};

export const teamProfileReferences: Partial<Record<TeamId, EditorialTeamReference>> = {
  mercedes: {
    fullName: "Mercedes-AMG PETRONAS Formula One Team",
    information: [
      { label: "Base", value: "Brackley, United Kingdom" },
      { label: "Team Chief", value: "Toto Wolff" },
      { label: "Technical Chief", value: "James Allison" },
      { label: "Chassis", value: "W17" },
      { label: "Power Unit", value: "Mercedes" },
      { label: "Reserve driver", value: "Fred Vesti" },
    ],
    history: "Mercedes first entered Formula 1 in 1970. The supplied reference records 351 Grands Prix entered, 8,868.5 team points, 135 race wins, 221 podiums, 149 poles and nine world championships.",
    seasonDetailStatistics: [
      { label: "Grand Prix races", value: "22" },
      { label: "Grand Prix points", value: "644" },
      { label: "Grand Prix podiums", value: "26" },
      { label: "Grand Prix poles", value: "13" },
      { label: "Fastest laps", value: "11" },
      { label: "DNFs", value: "4" },
      { label: "Sprint points", value: "65" },
      { label: "Sprint wins", value: "4" },
    ],
  },
};
