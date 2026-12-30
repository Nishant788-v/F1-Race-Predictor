import { circuitDetails, currentSeason } from "./projectData";
import type { CircuitDetail } from "./projectData";
import { races } from "./archive";
import details from "./venues.json";
import geometry from "./trackGeometry.json";

function archived(id: number, name: string, location: string, country: string, trackLength: number,
  laps: number, first: number, turns: number, driver: string, year: number, time: string): CircuitDetail {
  const type = id === 25 ? "Street" : "Permanent";
  return {
    circuit_id: id, circuit_name: name, country, location, track_length_km: trackLength,
    number_of_laps: laps, first_grand_prix: first, lapRecord: { time, driver, year }, turns,
    circuitType: type, circuitTypeLabel: type, round: null, grandPrixName: "", race_distance_km: 0,
  };
}
const circuits = [...circuitDetails,
  archived(24, "Bahrain International Circuit", "Sakhir", "Bahrain", 5.412, 57, 2004, 15, "Pedro de la Rosa", 2005, "1:31.447"),
  archived(25, "Jeddah Corniche Circuit", "Jeddah", "Saudi Arabia", 6.174, 50, 2021, 27, "Lewis Hamilton", 2021, "1:30.734"),
  archived(26, "Autodromo Enzo e Dino Ferrari", "Imola", "Italy", 4.909, 63, 1980, 19, "Lewis Hamilton", 2020, "1:15.484"),
  archived(27, "Circuit Paul Ricard", "Le Castellet", "France", 5.842, 53, 1971, 15, "Sebastian Vettel", 2019, "1:32.740"),
];

export const venues = Object.entries(details).map(([key, meta]) => {
  const info = circuits.find((c) => c.circuit_id === meta.id)!;
  const events = races.filter((r) => r.circuitId === key);
  const latest = events[events.length - 1];
  return { ...info, ...meta, key, events, latest, name: info.circuit_name,
    length: key === "red_bull_ring" ? 4.326 : info.track_length_km,
    grandPrix: latest?.name ?? info.grandPrixName };
});
export type Venue = typeof venues[number];
export const venueIndex = new Map(venues.map((v) => [v.key, v]));
export function layoutFor(venue: Venue, season = currentSeason) {
  const early = season === "2022" && ["marina_bay", "catalunya"].includes(venue.key);
  const layout = venue.key + (early ? "_2022" : "");
  const external = early || !venue.mapImage;
  return {
    layout, line: geometry[layout as keyof typeof geometry],
    image: external ? `/venues/references/${venue.key}.png` : venue.mapImage,
    credit: external ? venue.reference : venue.attribution,
  };
}
