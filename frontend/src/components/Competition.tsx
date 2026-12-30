import { useId, useState } from "react";
import type { CSSProperties, ReactNode } from "react";
import { ChevronDown } from "lucide-react";
import { teamColour } from "./MotorsportMedia";
import { currentConstructors, driverStandings } from "../data/projectData";
import { shortName } from "../data/homepage";
import credits from "../data/competitionCredits.json";
import "../styles/competition.css";

export function constructorFor(team: string) {
  return currentConstructors.find((entry) => entry.team === team);
}

export const teamStyle = (team: string) => ({ "--team": teamColour(team) } as CSSProperties);
export const metric = (value: number | null) => value !== null && Number.isFinite(value) ? value : "—";
export const deficitLabel = (gap: number | null) => gap === null ? "—" : gap === 0 ? "Level" : "−" + gap;

export function TeamLink({ team }: { team: string }) {
  const entry = constructorFor(team);
  if (!entry) return <span>{team}</span>;
  return <a href={`#/teams/${entry.team_id}`} className="cp-team" style={teamStyle(team)}>{entry.display_name}</a>;
}

export function Portrait({ number, large }: { number: number; large?: boolean }) {
  const code = driverStandings.find((entry) => entry.number === number)?.code;
  const src = code === "ANT" ? "/motorsport/antonelli.webp"
    : credits.some((photo) => photo.code === code) ? `/portraits/${code}.webp` : null;
  return src ? <img src={src} data-driver={code} alt="" loading={large ? "eager" : "lazy"} />
    : <span className="cp-initials">{code}</span>;
}

export function DriverLink({ number, name }: { number: number; name: string }) {
  return <a className="cp-driver" href={`#/drivers/${number}`}>
    <Portrait number={number} />
    <span>{shortName(name)}</span>
  </a>;
}

export function RowDetails({ name, children }: { name: string; children: ReactNode }) {
  const id = useId();
  const [open, setOpen] = useState(false);
  return <>
    <button className="cp-expand" aria-label={`Details for ${name}`} aria-expanded={open}
      aria-controls={id} onClick={() => setOpen(!open)}><ChevronDown size={18} /></button>
    <dl className="cp-extra" hidden={!open} id={id}>{children}</dl>
  </>;
}

export function Fact({ label, children }: { label: string; children: ReactNode }) {
  return <div><dt>{label}</dt><dd>{children}</dd></div>;
}

export function MediaCredits() {
  return <details className="cp-credits">
    <summary>Photography &amp; flag credits</summary>
    <p>Archive portraits and car photographs span several seasons. Each WebP conversion and crop retains its
      original licence. See the footer for Antonelli, Mercedes and Red Bull photography.</p>
    <ul>{credits.map((item) => <li key={item.code}>
      <a href={item.url}>{item.title}</a> · {item.author} · <a href={item.licenseUrl}>{item.license}</a>
    </li>)}</ul>
    <p>Flags by Twitter and other contributors, <a href="https://github.com/twitter/twemoji/tree/v14.0.2">Twemoji</a>
      {" "}under <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>.</p>
  </details>;
}
