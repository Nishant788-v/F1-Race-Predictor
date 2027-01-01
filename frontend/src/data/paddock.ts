import snapshot from "../../../data/paddock/news.json";
import metadata from "../../../data/paddock/metadata.json";
import cars from "./carAssets.json";
import portraits from "./profileAssets.json";
import venues from "./venues.json";

export interface Story {
  id: string;
  title: string;
  source: string;
  date: string;
  category: string;
  url: string;
  external?: boolean;
  featured?: boolean;
  image?: string;
  drivers: string[];
  teams: string[];
  circuit?: string;
  event?: string;
  summary?: string;
  takeaways?: string[];
}

export const stories: Story[] = snapshot;
export const refresh = metadata;
export const hrefFor = (item: Story) => item.external ? item.url : "#/paddock/" + item.id;
export const categories = ["Drivers", "Teams", "Technical", "Driver Market", "FIA and Regulations",
  "Race Weekend", "Interviews", "Rumours"];

export const defaults = { category: "", driver: "", team: "", source: "", query: "", date: "", oldest: false };
export type Filters = typeof defaults;
const fold = (s: string) => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/_/g, " ").toLowerCase();

export function filterStories(rows: Story[], f: Filters) {
  const terms = fold(f.query.trim()).split(/\s+/);
  return rows.filter((item) => {
    if (f.driver && !item.drivers.includes(f.driver)) return false;
    if (f.team && !item.teams.includes(f.team)) return false;
    if (f.category && item.category !== f.category) return false;
    if (f.source && item.source !== f.source) return false;
    if (f.date && item.date.slice(0, 10) !== f.date) return false;
    const corpus = fold([item.title, item.summary, item.category, item.source, ...item.drivers,
      ...item.teams, item.circuit, ...(item.takeaways ?? [])].join(" "));
    return terms.every((term) => corpus.includes(term));
  }).sort((a, b) => a.date.localeCompare(b.date) * (f.oldest ? 1 : -1));
}

export type Subject = { driver?: string; team?: string; circuit?: string; event?: string };
export function matches(item: Story, subject: Subject) {
  return Boolean((subject.driver && item.drivers.includes(subject.driver)) ||
    (subject.team && item.teams.includes(subject.team)) ||
    (subject.event && item.event === subject.event) ||
    (subject.circuit && item.circuit === subject.circuit));
}

export function relatedTo(story: Story, rows = stories) {
  const score = (item: Story) =>
    Number(Boolean(item.event && item.event === story.event)) * 4 +
    Number(item.drivers.some((driver) => story.drivers.includes(driver))) * 3 +
    Number(item.teams.some((team) => story.teams.includes(team))) * 2 +
    Number(item.category === story.category || Boolean(item.circuit && item.circuit === story.circuit));
  return rows.filter((item) => story.id !== item.id && score(item)).sort((a,b) => score(b) - score(a));
}

// Archive illustrations are independent of the publisher's feed.
export function illustration(item: Story) {
  return item.image ?? item.teams[0] ?? (item.drivers[0] ? "person:" + item.drivers[0] : "venue:spa");
}

export function photoFor(key?: string) {
  if (!key) return;
  if (key === "singapore") return {
    path: "/motorsport/verstappen.webp", caption: "Max Verstappen, 2026 Singapore sprint",
    url: "https://commons.wikimedia.org/wiki/File:2026_Singapore_GP_-_Red_Bull_-_Max_Verstappen_-_Sprint_Race.jpg",
    author: "Liauzh", license: "CC BY-SA 4.0", licenseUrl: "https://creativecommons.org/licenses/by-sa/4.0/",
  };
  const [kind, id] = key.split(":");
  if (kind === "person") {
    const p = portraits.find((a) => a.type === "portrait" && a.entity === id);
    if (p) return { ...p, caption: "Archive portrait" };
  }
  if (kind === "venue") {
    const v = venues[id as keyof typeof venues];
    if (v) return { ...v.photo, path: "/venues/" + id + ".webp", caption: "Circuit archive" };
  }
  const car = cars.find((a) => a.season === 2026 && a.entity === key);
  if (car) return { ...car, caption: car.model + " · " + car.season + " " + car.event };
}
