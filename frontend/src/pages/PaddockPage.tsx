import { useState } from "react";
import { ArrowLeft, ArrowRight, ArrowUpRight, Search, SlidersHorizontal } from "lucide-react";
import { profiles } from "../data/profiles";
import { currentConstructors } from "../data/projectData";
import venues from "../data/venues.json";
import { categories, defaults, filterStories, hrefFor, relatedTo, type Filters, type Story } from "../data/paddock";
import { stale, usePaddock } from "../hooks/usePaddock";
import { Byline, Credit, Credits, Headline, stamp, StoryImage, StoryTile } from "../components/Paddock";

function Brief({ slug }: { slug: string }) {
  const { rows: stories } = usePaddock();
  const item = stories.find((s) => s.id === slug && !s.external);
  const back = <a className="pd-back" href="#/paddock"><ArrowLeft size={18} /> The Paddock</a>;
  if (!item) return <div className="pp-wrap pd-page">{back}<h1>Story unavailable</h1></div>;
  const related = relatedTo(item, stories).slice(0,3);
  const venue = venues[item.circuit as keyof typeof venues];
  const links = [
    ...profiles.filter((p) => item.drivers.includes(p.id)).map((p) => ["drivers/" + p.number, p.driver_name]),
    ...currentConstructors.filter((t) => item.teams.includes(t.team_id)).map((t) => ["teams/" + t.team_id, t.display_name]),
  ];
  if (venue) links.push(["circuits/" + venue.id, "Circuit profile"]);
  if (item.event) links.push(["results/" + item.event, "Race classification"]);
  return <article className="pp-wrap pd-page pd-story">
    {back}
    <div className="pd-lead">
      <figure><StoryImage item={item} eager /><figcaption><Credit item={item} /></figcaption></figure>
      <div><span className="pd-tag">{item.category}</span><h1>{item.title}</h1>
        <Byline item={item} /><p>{item.summary}</p>
      </div>
    </div>
    <div className="pd-body">
      <section><h2>Key takeaways</h2>
        <ul>{item.takeaways?.map((fact) => <li key={fact}>{fact}</li>)}</ul>
        <p>PodiumPredict brief based on reporting by {item.source}.</p>
        <a className="pd-cta" href={item.url}>Read the original at {item.source} <ArrowUpRight size={20} /></a>
      </section>
      {links.length > 0 && <nav aria-label="Related profiles and races"><h2>Explore</h2>
        {links.map(([link,label]) => <a key={link} href={"#/" + link}>{label}<ArrowRight size={18} /></a>)}
      </nav>}
    </div>
    {related.length > 0 && <section className="pd-other"><h2>Related stories</h2>
      {related.map((r) => <Headline key={r.id} item={r} />)}
    </section>}
  </article>;
}

function Lead({ item }: { item: Story }) {
  return <a className="pd-lead" href={hrefFor(item)}>
    <StoryImage item={item} eager />
    <div><span className="pd-tag">{item.category}</span><h2>{item.title}</h2>
      <p>{item.summary}</p><Byline item={item} />
      <span className="pd-cta">Read story <ArrowRight size={19} /></span>
    </div>
  </a>;
}

const batch = 6;
const initial = { ...defaults, limit: batch, open: false };
function Index() {
  const { rows: stories, checked, updated, unavailable } = usePaddock();
  const drivers = profiles.filter((p) => stories.some((item) => item.drivers.includes(p.id)));
  const teams = currentConstructors.filter((t) => stories.some((item) => item.teams.includes(t.team_id)));
  const publishers = Array.from(new Set(stories.map((item) => item.source))).sort();
  const [state, set] = useState<typeof initial>(() => history.state?.paddock ?? initial);
  const change = (fields: Partial<typeof initial>) => {
    const next = { ...state, limit: batch, ...fields };
    history.replaceState({ ...history.state, paddock: next }, "");
    set(next);
  };
  const filtered = Object.keys(defaults).some((k) => Boolean(state[k as keyof Filters]));
  const results = filterStories(stories, state);
  const features = filtered ? [] : results.filter((s) => s.featured && s.category !== "Rumours");
  const [lead, ...picks] = features;
  const feed = results.filter((item) => !features.includes(item));
  const visible = feed.slice(0, state.limit);
  const active = [state.driver, state.team, state.source, state.date, state.oldest].filter(Boolean).length;
  return <div className="pp-wrap pd-page">
    <header className="pd-mast"><h1>The Paddock</h1>
      <div className="pd-tools">
        <label><Search size={18} aria-hidden="true" /><input type="search" aria-label="Search stories" placeholder="Search stories"
          value={state.query} onChange={(e) => change({query:e.target.value})} /></label>
        <button aria-expanded={state.open} aria-controls="pd-filters" onClick={() => change({open:!state.open, limit:state.limit})}>
          <SlidersHorizontal size={17} /> Filters{active > 0 && " (" + active + ")"}
        </button>
      </div>
    </header>
    <nav className="pd-topics" aria-label="Story categories">
      {["", ...categories.filter((c) => stories.some((s) => s.category === c))].map((name) => <button key={name} aria-pressed={state.category === name}
        onClick={() => change({category:name})}>{name || "Latest"}</button>)}
    </nav>
    <p className="pd-freshness" role="status">
      {unavailable && <strong>Refresh unavailable · </strong>}
      {stale(checked) && <strong>Headlines may be out of date · </strong>}
      RSS updated {stamp(updated)}{checked !== updated && " · Checked " + stamp(checked)}
    </p>
    <div id="pd-filters" hidden={!state.open} className="pd-filters">
      <label>Driver<select value={state.driver} onChange={(e) => change({driver:e.target.value})}>
        <option value="">All drivers</option>{drivers.map((d) => <option key={d.id} value={d.id}>{d.driver_name}</option>)}</select></label>
      <label>Team<select value={state.team} onChange={(e) => change({team:e.target.value})}>
        <option value="">All teams</option>{teams.map((t) => <option key={t.team_id} value={t.team_id}>{t.display_name}</option>)}</select></label>
      <label>Publisher<select value={state.source} onChange={(e) => change({source:e.target.value})}>
        <option value="">All sources</option>{publishers.map((s) => <option key={s}>{s}</option>)}</select></label>
      <label>Published on<input type="date" value={state.date} onChange={(e) => change({date:e.target.value})} /></label>
      <label>Order<select value={state.oldest ? "old" : "new"} onChange={(e) => change({oldest:e.target.value === "old"})}>
        <option value="new">Newest first</option><option value="old">Oldest first</option>
      </select></label>
    </div>
    {lead && <Lead item={lead} />}
    <div className={"pd-columns" + (picks.length ? " pd-split" : "")}>
      <section className="pd-feed">
        <div className="pd-section-title"><h2 aria-live="polite">{filtered ? (state.category || "Search results") + " (" + feed.length + ")" : "Latest developments"}</h2>
          {filtered && <button onClick={() => change(initial)}>Clear filters</button>}</div>
        {visible.map((item) => <a href={hrefFor(item)} key={item.id} className="pd-row">
          <StoryImage item={item} />
          <div><span className="pd-tag">{item.category}</span><h3>{item.title}{item.external && <ArrowUpRight size={19} aria-hidden="true" />}</h3><Byline item={item} /></div>
        </a>)}
        {!results.length && <p role="status">{stories.length ? "No stories match these filters." : "No stories available."}</p>}
        {feed.length > state.limit && <button className="pd-more" onClick={() => change({limit:state.limit+batch})}>Load more stories</button>}
      </section>
      {picks.length > 0 && <aside><h2>Editor’s picks</h2>
        {picks.map((item) => <StoryTile key={item.id} item={item} />)}
      </aside>}
    </div>
    <div className="pd-notes">
      <p>RSS headlines come from Formula 1. PodiumPredict editorial briefs are curated separately.</p>
      <p>Story dates come from the publisher. Headlines with an outward arrow open directly at Formula 1.</p>
      <Credits rows={[...features, ...visible]} />
    </div>
  </div>;
}

export default function PaddockPage({slug}: {slug?: string}) {
  return slug ? <Brief slug={slug} /> : <Index />;
}
