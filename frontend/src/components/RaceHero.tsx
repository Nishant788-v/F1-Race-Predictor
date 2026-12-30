import { ArrowRight } from "lucide-react";
import { useRef, useState } from "react";
import { dateLabel, featuredRaces, surname } from "../data/homepage";
import { teamColour } from "./MotorsportMedia";

const twoDigits = (value: number) => String(value).padStart(2, "0");

function Backdrop({ index }: { index: number }) {
  // Hold the last decoded frame until the next local photo can fade in.
  const [loaded, setLoaded] = useState(index);
  const layers = loaded === index ? [index] : [loaded, index];
  return <div className="pp-backdrop">
    {layers.map((id) => {
      const { image, alt } = featuredRaces[id];
      return <picture key={image} className={id === loaded ? "pp-ready" : ""}
        onTransitionEnd={() => { if (id === index) setLoaded(id); }}>
        <source media="(max-width: 700px)" srcSet={`/motorsport/${image}-small.webp 1x, /motorsport/${image}.webp 2x`} />
        <img src={`/motorsport/${image}.webp`} alt={alt} onLoad={({ currentTarget }) => {
          currentTarget.dataset.loaded = "true";
          if (id === index && window.matchMedia("(prefers-reduced-motion: reduce)").matches) setLoaded(id);
        }} />
      </picture>;
    })}
  </div>;
}

export function RaceHero({ index, onChange }: { index: number; onChange: (next: number) => void }) {
  const touch = useRef<{ x: number; y: number }>();
  const race = featuredRaces[index];
  const total = featuredRaces.length;
  const step = (delta: number) => onChange((index + delta + total) % total);

  return <section aria-label="Race archive" aria-roledescription="carousel" className="pp-cinema"
    onKeyDown={(event) => {
      if (event.altKey || event.ctrlKey || event.metaKey) return;
      if (event.key === "ArrowLeft") step(-1);
      if (event.key === "ArrowRight") step(1);
    }}
    onTouchStart={({ touches }) => {
      touch.current = touches.length === 1 ? { x: touches[0].clientX, y: touches[0].clientY } : undefined;
    }}
    onTouchEnd={({ changedTouches }) => {
      if (!touch.current) return;
      const dx = changedTouches[0].clientX - touch.current.x;
      const dy = changedTouches[0].clientY - touch.current.y;
      if (Math.abs(dx) > Math.max(50, Math.abs(dy) * 1.5)) step(dx < 0 ? 1 : -1);
      touch.current = undefined;
    }}>
    <Backdrop index={index} />
    <div className="pp-wrap pp-movie">
      <div className="pp-title">
        <div aria-live="polite" aria-atomic="true">
          <div className="pp-copy" key={race.round}>
            <div className="pp-kicker">Race archive &nbsp; / &nbsp; Round {twoDigits(race.round)}</div>
            <h1>{race.country}</h1>
            <div className="pp-details">{dateLabel(race.date)} <span>/</span> {race.laps} laps</div>
            <p>{race.summary}</p>
          </div>
        </div>
        <a className="pp-action" href={`#/results/${race.round}`}>Race results <ArrowRight size={20} /></a>
      </div>
      {total > 1 && <div className="pp-controls">
        <button aria-label="Previous race" onClick={() => step(-1)}>←</button>
        <span className="pp-progress">{twoDigits(index + 1)}
          <span><i style={{ width: `${100 * (index + 1) / total}%` }} /></span>
          {twoDigits(total)}
        </span>
        <button aria-label="Next race" onClick={() => step(1)}>→</button>
      </div>}
    </div>
    <ol className="pp-wrap pp-podium" aria-label={race.race_name + " podium"}>
      {race.podium.map((row) => <li key={row.number}>
        <span className="pp-position">{twoDigits(row.position)}</span>
        <div>
          <b>{surname(row.driver_name)}</b>
          <small><i style={{ background: teamColour(row.team) }} />{row.team}</small>
        </div>
        <span className="pp-time">{row.time}</span>
      </li>)}
    </ol>
  </section>;
}
