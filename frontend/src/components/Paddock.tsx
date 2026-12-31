import { ArrowRight, ArrowUpRight } from "lucide-react";
import { hrefFor, illustration, matches, photoFor, type Story, type Subject } from "../data/paddock";
import { usePaddock } from "../hooks/usePaddock";
import "../styles/paddock.css";

export function stamp(date: string) {
  const day = new Date(date).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
  return day + (date.includes("T") ? " · " + date.slice(11,16) + " UTC" : "");
}

export function Byline({ item }: { item: Story }) {
  return <span className="pd-byline"><span>{item.external ? "RSS headline" : "Editorial brief"} · {item.source}</span><time dateTime={item.date}>{stamp(item.date)}</time></span>;
}

export function StoryImage({ item, eager }: { item: Story; eager?: boolean }) {
  const photo = photoFor(illustration(item));
  if (!photo) return null;
  return <span className={"pd-photo" + (illustration(item).startsWith("person:") ? " pd-person" : "")}>
    <img src={photo.path} loading={eager ? "eager" : "lazy"} alt="" />
  </span>;
}

export function Credit({ item }: { item: Story }) {
  const p = photoFor(illustration(item));
  if (!p) return null;
  return <span className="pd-credit"><a href={p.url}>{p.caption}</a> · {p.author} · <a href={p.licenseUrl}>{p.license}</a></span>;
}

export function Credits({ rows }: { rows: Story[] }) {
  const images = new Map(rows.map((r) => [illustration(r), r]));
  return images.size ? <details className="pd-credits"><summary>Paddock photography</summary>
    <p>Archive images illustrate the people, cars and venues. Crops and WebP conversions retain the original licences.</p>
    {Array.from(images.values(), (item) => <Credit key={item.id} item={item} />)}
  </details> : null;
}

export function StoryTile({ item }: { item: Story }) {
  return <a className="pd-tile" href={hrefFor(item)}>
    <StoryImage item={item} />
    <span className="pd-tag">{item.category}</span>
    <strong>{item.title}</strong>
    <Byline item={item} />
  </a>;
}

export function Headline({ item }: { item: Story }) {
  return <a className="pd-headline" href={hrefFor(item)}>
    <span className="pd-tag">{item.category}</span>
    <strong>{item.title}{item.external && <ArrowUpRight size={18} aria-hidden="true" />}</strong>
    <Byline item={item} />
  </a>;
}

export function InsidePaddock({ subject }: { subject?: Subject }) {
  const { rows: stories } = usePaddock();
  const rows = stories.filter((item) => item.category !== "Rumours" && (!subject || matches(item, subject)));
  if (!rows.length) return null;
  const lead = subject ? rows.find((r) => !r.external) : rows.find((r) => r.featured);
  const rest = rows.filter((item) => item !== lead).slice(0,3);
  return <section className="pd-inside">
    <div className="pd-section-title"><h2>Inside the Paddock</h2>
      <a href="#/paddock">All Paddock stories <ArrowRight size={18} /></a>
    </div>
    <div className={"pd-related" + (lead && rest.length ? " pd-duo" : "")}>
      {lead && <StoryTile item={lead} />}
      {!!rest.length && <div>{rest.map((item) => <Headline key={item.id} item={item} />)}</div>}
    </div>
    {lead && <Credits rows={[lead]} />}
  </section>;
}
