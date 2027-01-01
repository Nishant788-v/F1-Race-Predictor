import { flagCodes, profileAssets } from "../data/profiles";
import type { Profile, ProfileAsset } from "../data/profiles";
import { currentSeason } from "../data/projectData";
import { shortName } from "../data/homepage";
import "../styles/profiles.css";

export function Flag({ nationality }: { nationality: string }) {
  return <span className="pf-flag"><img alt="" src={`/flags/${flagCodes[nationality]}.svg`} />{nationality}</span>;
}

export function Logo({ team }: { team: string }) {
  const logo = profileAssets.find((asset) => asset.entity === team && asset.season === Number(currentSeason)
    && ["logo", "wordmark"].includes(asset.type));
  return logo ? <img className="pf-logo" src={logo.path} alt="" /> : null;
}

export function Portrait({ driver, large }: { driver: Profile; large?: boolean }) {
  return <img className="pf-portrait" data-code={driver.code} loading={large ? "eager" : "lazy"} src={driver.portrait.path} alt={shortName(driver.driver_name)} />;
}

export function Stats({ items }: { items: [string, string | number][] }) {
  return <dl className="pf-stats">{items.map(([label, value]) =>
    <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>;
}

export function Timeline({ items }: { items: { year: number; event: string }[] }) {
  return <ol className="pf-timeline">{items.map(({ year, event }) =>
    <li key={year + event}><b>{year}</b><span>{event}</span></li>)}</ol>;
}

export function Sources({ links, images }: { links: [string, string][]; images: ProfileAsset[] }) {
  return <details className="pf-sources"><summary>Sources &amp; image credits</summary>
    {links.map(([label, url]) => <a key={url} href={url}>{label}</a>)}
    <p>Photographs are resized and cropped for display under the licences listed below. Archive portraits can show earlier team colours.
      Team names and trademarks belong to their respective owners.</p>
    <ul>{images.map((item) => <li key={item.path}><a href={item.url}>{item.entity.replace(/_/g, " ")} {item.season} · {item.author} · {item.type}</a> · <a href={item.licenseUrl}>{item.license}</a></li>)}</ul>
    <p>Flags by Twitter and other contributors · <a href="https://github.com/twitter/twemoji/tree/v14.0.2">Twemoji</a> · <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a></p>
  </details>;
}
