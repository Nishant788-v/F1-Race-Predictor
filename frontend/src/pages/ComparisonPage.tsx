import { lazy, Suspense, useMemo, useRef, useState } from "react";
import type { CSSProperties } from "react";
import { ArrowLeftRight, Check, ChevronDown, Link2, Search, X } from "lucide-react";
import { Logo, Portrait, Sources } from "../components/ProfileElements";
import { teamColour } from "../components/MotorsportMedia";
import { Career, History, Overview, Results } from "../components/ComparisonStats";
import { archiveYears, compare, entries, last, roster } from "../data/comparison";
import { drivers, raceIndex, races } from "../data/archive";
import { currentSeason } from "../data/projectData";
import { flagCodes, profileAssets, profiles } from "../data/profiles";
import assets from "../data/comparisonAssets.json";
import { venues, venueIndex } from "../data/venues";
import { hashForRoute } from "../hooks/useAppNavigation";
import type { AppRoute } from "../types";
import "../styles/comparison.css";

const Trends = lazy(() => import("../components/ComparisonTrends"));
const PreRace = lazy(() => import("../components/ComparisonPreview"));
const tracks = venues.filter(v => v.events.length).sort((a,b) => a.name.localeCompare(b.name));
const panels = [
  ["overview","Overview"], ["trends","Trends"], ["results","Race results"],
  ["history","Circuit history"], ["preview","Pre-race form"], ["career","Career"],
];
const historic: Record<string, [string, string]> = {
  vettel: ["VET","DE"], mick_schumacher: ["MSC","DE"], kevin_magnussen: ["MAG","DK"],
  de_vries: ["DEV","NL"], zhou: ["ZHO","CN"], ricciardo: ["RIC","AU"],
  sargeant: ["SAR","US"], latifi: ["LAT","CA"], doohan: ["DOO","AU"],
};
const colors: Record<string,string> = { alfa: "#b62045", sauber: "#52e252", alphatauri: "#6587a5" };
const normalize = (s: string) => s.normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLowerCase();

function identity(driver: typeof roster[number], entry = driver.latest) {
  const { id, name, profile } = driver;
  const { team, teamId, number } = entry.result;
  const [code, flag] = profile ? [profile.code, flagCodes[profile.nationality]] : historic[id];
  const surname = id === "de_vries" ? "de Vries" : name.split(" ").pop()!;
  const first = name.slice(0,-surname.length).trim();
  const logo = assets.find(a => a.entity === teamId);
  const photo = assets.find(a => a.entity === id);
  return { id, name, profile, code, flag, first, surname, number, team, teamId, photo, logo,
    color: colors[teamId] ?? teamColour(team), year: entry.race.season };
}

function Driver({ info, side, open }: { info: ReturnType<typeof identity>; side: number; open: () => void }) {
  const { flag, name, first, surname, teamId, team, profile, logo, photo, number, color } = info;
  return <button className="duel-driver" data-driver={info.code} onClick={open} aria-haspopup="dialog"
    aria-label={`Change ${side ? "right" : "left"} driver, ${name}, #${number}, ${team}`}
    style={{ "--team": color } as CSSProperties}>
    {profile ? <Portrait large driver={profile} /> : <img className="pf-portrait" src={photo?.path} alt={name} />}
    <span className="duel-number">{number}</span>
    <span className="duel-name">
      <span><img src={flag === "DK" ? "/comparison/DK.png" : "/flags/"+flag+".svg"} alt={profile?.nationality ?? flag} />{first}</span>
      <strong>{surname}</strong>
      <span className="duel-team">{logo ? <img className="pf-logo" src={logo.path} alt="" /> : <Logo team={teamId} />}{team}</span>
    </span>
    <span className="duel-change">Change driver <ChevronDown size={16} /></span>
  </button>;
}

function Picker({ ids, available, select }: { ids: string[]; available: Map<string, ReturnType<typeof identity>>;
  select: (index: number, id: string) => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const list = useRef<HTMLDivElement>(null);
  const [side, setSide] = useState(0);
  const [query, setQuery] = useState("");
  const options = roster.map(d => available.get(d.id) ?? identity(d))
    .filter(d => d.id !== ids[1-side] && normalize([d.name,d.code,d.team,"#"+d.number].join(" ")).includes(normalize(query.trim())))
    .sort((a,b) => Number(available.has(b.id)) - Number(available.has(a.id)));
  const pick = (id: string) => { dialog.current?.close(); select(side, id); };
  return <>
    {ids.map((id,i) => <Driver key={i} info={available.get(id) ?? identity(roster.find(d => d.id === id)!)}
      side={i} open={() => {
        setSide(i); setQuery(""); dialog.current?.showModal(); dialog.current?.querySelector("input")?.focus();
        list.current?.scrollTo(0,0);
      }} />)}
    <dialog ref={dialog} className="duel-picker" aria-label="Choose driver"
      onClick={e => { if (e.target === dialog.current) dialog.current.close(); }}>
      <div>
        <header><h2>Choose {side ? "right" : "left"} driver</h2>
          <button aria-label="Close" onClick={() => dialog.current?.close()}><X /></button></header>
        <label><Search size={18} /><input type="search" aria-label="Search drivers" placeholder="Name, code, team or number"
          value={query} onChange={e => { setQuery(e.target.value); list.current?.scrollTo(0,0); }}
          onKeyDown={e => {
            if (e.key !== "Enter" || e.nativeEvent.isComposing || !options.length) return;
            // Closing the dialog returns focus to the card. Don't activate it again with the same Enter.
            e.preventDefault();
            pick(options[0].id);
          }} /></label>
        <div ref={list}>{options.map(d => <button key={d.id} onClick={() => pick(d.id)}>
          <img alt="" loading="lazy" src={d.profile?.portrait.path ?? d.photo?.path} />
          <span>{d.name}<small>{d.team} · #{d.number}{!available.has(d.id) && " · Outside selection ("+d.year+")"}</small></span>
          {ids[side] === d.id ? <Check size={18}/> : d.code}
        </button>)}{!options.length && <p>No matching drivers</p>}</div>
      </div>
    </dialog>
  </>;
}

function Share({ hash }: { hash: string }) {
  const [status, setStatus] = useState("Copy link");
  const url = new URL(hash, window.location.href).href;
  return <><button className="duel-share" onClick={async () => {
    try { await navigator.clipboard.writeText(url); setStatus("Copied"); }
    catch { setStatus("Select link"); }
  }}><Link2 size={17} /><span aria-live="polite">{status}</span></button>
    {status === "Select link" && <input aria-label="Comparison URL" readOnly autoFocus value={url} onFocus={e => e.target.select()} />}</>;
}

export default function ComparisonPage({ route, navigate }: {
  route: AppRoute; navigate: (route: AppRoute) => void;
}) {
  const view = route.comparison?.view ?? "overview";
  const detail = route.comparison?.detail;
  const initial = profiles.find(p => p.number === route.driverNumber);
  const season = route.season ?? currentSeason;
  const left = route.comparison?.left ?? initial?.id ?? "max_verstappen";
  const right = route.comparison?.right ?? (left === "hamilton" ? "max_verstappen" : "hamilton");
  const circuit = route.comparison?.circuit ?? "all";
  const venue = venueIndex.get(circuit);
  const selection = { left, right, circuit, view: route.comparison?.view, detail };
  const target: AppRoute = { page: "comparison", season, comparison: selection };
  const hash = hashForRoute(target);
  const change = (next: Partial<typeof selection>, year = season) => {
    const updated = { ...selection, ...next };
    if (view === "preview" && detail) {
      const event = raceIndex.get(detail.replace("-", "/"));
      if (!event || (year !== "all" && year !== event.season) ||
          (updated.circuit !== "all" && updated.circuit !== event.circuitId) ||
          !event.classification.rows.some(r => r.driverId === updated.left || r.driverId === updated.right)) {
        updated.detail = undefined;
      }
    }
    navigate({ ...target, season: year, comparison: updated });
  };
  // A native hash change retains the scroll position within the comparison.
  const show = (next: string, detail?: string) => {
    window.location.hash = hashForRoute({ ...target, comparison: { ...selection, view: next === "overview" ? undefined : next, detail } });
  };
  const events = useMemo(() => races.filter(r => (season === "all" || r.season === season)
    && (circuit === "all" || r.circuitId === circuit)), [season,circuit]);
  const available = useMemo(() => new Map(roster.flatMap(d => {
    const entry = last(entries(events, d.id));
    return entry ? [[d.id, identity(d,entry)] as const] : [];
  })), [events]);
  const data = useMemo(() => compare(events,left,right), [events,left,right]);
  if (route.invalidPath || !panels.some(([id]) => id === view) || (detail && view !== "preview" && view !== "trends") ||
    (route.driverNumber !== undefined && !initial) || left === right ||
    !drivers.has(left) || !drivers.has(right) || (season !== "all" && !archiveYears.includes(season)) ||
    (circuit !== "all" && !venue)) return <article className="pp-wrap pf-page">
      <h1>Comparison unavailable</h1><a className="pf-action" href="#/comparison">Reset comparison</a></article>;
  const ids = [left,right];
  const pair = ids.map(id => available.get(id) ?? identity(roster.find(d => d.id === id)!));
  const labels = pair.map(d => d.code);
  const until = season === "all" ? archiveYears[0] : season;
  const end = last(events);
  const credits = [...profileAssets,...assets].filter(a => ids.includes(a.entity) || pair.some(d => d.teamId === a.entity));
  const filter = <select aria-label="Circuit" title={venue?.name} value={circuit} onChange={e => change({circuit:e.target.value})}>
    <option value="all">All circuits</option>{tracks.map(v => <option key={v.key} value={v.key}>{v.name}</option>)}</select>;
  return <article className="pp-wrap pf-page duel">
    <header className="duel-heading">
      <div><div className="pf-label">Driver comparison</div><h1>Head to head</h1></div>
      <div className="duel-tools">
        <label>Season<select value={season} onChange={e => change({}, e.target.value)}>
          {archiveYears.map(y => <option key={y}>{y}</option>)}<option value="all">2022–26</option>
        </select></label>
        <label>Circuit{filter}</label>
        <Share key={hash} hash={hash} />
      </div>
    </header>
    <div className="duel-stage">
      <Picker ids={ids} available={available} select={(i,id) => change(i ? {right:id} : {left:id})} />
      <div className="duel-vs"><b>VS</b><button aria-label="Swap drivers" title="Swap drivers" onClick={() => change({left:right,right:left})}><ArrowLeftRight /></button></div>
    </div>
    <div className="duel-score">
      <b>{labels[0]} <strong>{data.eligible ? data.victories[0] : "—"}</strong></b>
      <span>Head-to-head wins<small>{data.eligible} eligible · {data.shared.length} shared</small></span>
      <b><strong>{data.eligible ? data.victories[1] : "—"}</strong> {labels[1]}</b>
    </div>
    {pair.filter(d => !available.has(d.id)).map(d =>
      <p className="duel-note" key={d.id}>{d.name} has no entries in this selection. Showing their last archive team and number ({d.year}).</p>)}
    <div className="pf-switch duel-panels" role="group" aria-label="Comparison view">{panels.map(([id,title]) =>
      <button key={id} aria-pressed={id === view} onClick={() => { if (id !== view) show(id); }}>{title}</button>)}</div>
    <div className="duel-body">
      {["overview","trends","results"].includes(view) && <div className="pf-label">
        GP archive · {season === "all" ? "2022–2026" : season} · {venue?.name ?? "All circuits"}{end && " · Through " + (season === "all" ? end.season + " " : "") + "R"+end.round}
      </div>}
      {view === "overview" && <Overview data={data} labels={labels} season={season} circuit={!!venue} />}
      {view === "results" && <Results data={data} labels={labels} />}
      {view === "career" && <Career data={data} labels={labels} />}
      {view === "history" && (venue ?
        <History data={compare(venue.events.filter(r => r.season <= until),left,right)} name={venue.name} labels={labels} season={until} /> :
        <section><h2>Circuit history</h2><p>Choose a circuit to compare previous appearances through {until}.</p>{filter}</section>)}
      <Suspense fallback={<p>Loading race data…</p>}>
        {view === "trends" && <Trends key={[left,right,season,circuit].join("/")} data={data} labels={labels} colors={pair.map(d => d.color)}
          metricId={detail} select={id => show(view,id)} />}
        {view === "preview" && <PreRace data={data} labels={labels} eventId={detail} select={id => show(view,id)} />}
      </Suspense>
    </div>
    <p className="duel-note">Team and number reflect the latest entry in the selection. Portraits and constructor marks can be from other seasons.</p>
    <Sources images={credits} links={[2022,2023,2025].map(y => [y+" driver identities · Formula 1","https://www.formula1.com/en/results/"+y+"/drivers"])} />
  </article>;
}
