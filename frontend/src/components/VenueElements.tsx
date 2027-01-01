import { useRef, useState } from "react";
import { layoutFor, venues } from "../data/venues";
import type { Venue } from "../data/venues";
import { currentSeason } from "../data/projectData";
import "../styles/profiles.css";
import "../styles/venues.css";

export const countries = [...new Set(venues.map((v) => v.country))].sort();
export const normal = (s: string) => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").trim().toLowerCase();
export function useFilters<T extends object>(key: string, initial: T) {
  const [filters, setFilters] = useState<T>(() => history.state?.[key] ?? initial);
  return [filters, (change: Partial<T>) => {
    const next = { ...filters, ...change };
    history.replaceState({ ...history.state, [key]: next }, "");
    setFilters(next);
  }] as const;
}

export function Location({ venue }: { venue: Venue }) {
  return <span className="pf-flag"><img alt="" src={`/flags/${venue.code}.svg`} />{venue.location} · {venue.country}</span>;
}

export function Photo({ venue, small }: { venue: Venue; small?: boolean }) {
  const file = "/venues/" + venue.key;
  return <picture className="vn-photo">
    {!small && <source media="(max-width: 600px)" srcSet={file + "-small.webp"} />}
    <img alt="" src={file + (small ? "-small.webp" : ".webp")} loading={small ? "lazy" : "eager"} />
  </picture>;
}

export function Track({ venue, season }: { venue: Venue; season?: string }) {
  const { line, layout } = layoutFor(venue, season);
  return <svg role="img" data-layout={layout} className="vn-track" preserveAspectRatio="xMidYMid meet"
    viewBox={`-56 -56 ${line.width + 112} ${line.height + 112}`}>
    <title>{venue.name} · {season ?? venue.latest.season} circuit outline</title>
    <polyline points={line.points} fill="none" stroke="currentColor" strokeWidth="19" strokeLinejoin="round" />
  </svg>;
}

export function TrackViewer({ venue, season }: { venue: Venue; season: string }) {
  const { image, credit } = layoutFor(venue, season);
  const [detail, setDetail] = useState(false);
  const [zoom, setZoom] = useState(1);
  const frame = useRef<HTMLDivElement>(null);
  function scale(next: number, x = 0.5, y = 0.5) {
    const box = frame.current!;
    const left = (box.scrollLeft + box.clientWidth * x) / zoom;
    const top = (box.scrollTop + box.clientHeight * y) / zoom;
    setZoom(next);
    requestAnimationFrame(() => box.scrollTo(left * next - box.clientWidth * x, top * next - box.clientHeight * y));
  }
  return <div className="vn-view">
    <div className="pf-switch">
      <button aria-pressed={!detail} onClick={() => { setDetail(false); setZoom(1); }}>Outline</button>
      <button aria-pressed={detail} onClick={() => { setDetail(true); setZoom(1); }}>Corner guide</button>
    </div>
    <div className={`vn-pan ${detail ? "vn-detail" : ""}`} ref={frame} tabIndex={0} role="region" aria-label="Track map. Scroll to pan when zoomed.">
      <button className="vn-zoom" aria-label={zoom < 3 ? "Enlarge circuit map" : "Reset circuit map"}
        style={{ width: zoom * 100 + "%", height: zoom * 100 + "%" }}
        onClick={(e) => {
          const rect = frame.current!.getBoundingClientRect();
          scale(zoom < 3 ? zoom + 1 : 1, e.detail ? (e.clientX-rect.left)/rect.width : .5, e.detail ? (e.clientY-rect.top)/rect.height : .5);
        }}>
        {detail ? <img alt={venue.name + " reference map"} src={image} /> : <Track venue={venue} season={season} />}
      </button>
    </div>
    <div className="vn-zoom-tools">
      <button disabled={zoom === 1} onClick={() => scale(zoom-1)} aria-label="Zoom out">−</button>
      <span aria-live="polite">{zoom}×</span>
      <button disabled={zoom === 3} onClick={() => scale(zoom+1)} aria-label="Zoom in">+</button>
      <button onClick={() => scale(1)}>Reset</button>
      {detail && credit && <a href={credit.commonsUrl}>Map source</a>}
    </div>
  </div>;
}

export function VenueCredits({ list, season = currentSeason }: { list: Venue[]; season?: string }) {
  return <details className="pf-sources"><summary>Track guides, photography &amp; race data</summary>
    <p>Results from <a href="https://github.com/jolpica/jolpica-f1">Jolpica F1</a>. Track outlines adapted from
      <a href="https://github.com/bacinger/f1-circuits">Tomislav Bacinger’s geographic data</a>
      (<a href="/licenses/circuit-geometry.txt">MIT licence</a>). Outlines are simplified. Use the corner guide for marked turns and timing lines where shown.</p>
    <p>Race names and dates follow the archive in UTC. The
      <a href="https://www.formula1.com/en/latest/article/formula-1-and-fia-confirm-malaysia-will-join-2026-calendar-as-host-venue-for-bahrain-grand-prix.6lL7vjFEM2VVynRHvg1TCf">2026 Bahrain Grand Prix in Malaysia</a>
      took place at Sepang. Earlier Bahrain races here were held at Sakhir. Spain’s 2026 rounds at Barcelona and Madrid are separate events.</p>
    <p>Track specifications follow the most recent linked race guide. Earlier layouts can differ. Results include the 2026 Abu Dhabi finale, while the standings stop after Qatar.</p>
    <p>Photos show the circuit or its surroundings across different years. Resized and cropped for display under the licences below.
      Flags by <a href="https://github.com/twitter/twemoji">Twemoji contributors</a> · <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a></p>
    {list.map((v) => {
      const { credit } = layoutFor(v, season);
      return <div key={v.key}><h3>{v.name}</h3>
        <a href={v.official}>Formula 1 · Race guide</a><a href={v.history}>Circuit history</a>
        <p><a href={v.photo.url}>{v.photo.type === "city" ? "Location" : "Circuit"} photo · {v.photo.author}</a>
          <a href={v.photo.licenseUrl}>{v.photo.license}</a></p>
        {credit && <p><a href={credit.commonsUrl}>Map · {credit.author}</a><a href={credit.licenseUrl}>{credit.license}</a></p>}
      </div>;
    })}
  </details>;
}
