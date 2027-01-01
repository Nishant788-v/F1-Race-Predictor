import type { ReactNode } from "react";
import { archiveInfo, calendarPreview, dateLabel } from "../data/homepage";
import { currentSeason, updateMetadata } from "../data/projectData";

const photos = [
  ["1 singapore f1 night race 2012 city skyline.jpg", "chensiyuan", "by-sa"],
  ["2025 Japan GP - Mercedes - Kimi Antonelli - FP2.jpg", "Liauzh", "by-sa"],
  ["Andrea Kimi Antonelli 2025 Italian Grand Prix FP3.jpg", "Eustace Bagge", "by"],
  ["Kimi Antonelli at the 2025 US Grand Prix in Austin, TX (cropped).jpg", "Kuyper", "by-sa"],
  ["2026 Singapore GP - Red Bull - Max Verstappen - Sprint Race.jpg", "Liauzh", "by-sa"],
];

function Credits() {
  return <details>
    <summary>Photography &amp; circuit credits</summary>
    <p>Archive photographs illustrate the venues and competitors across seasons.
      WebP conversions, resizes and crops retain the linked licences.</p>
    <ul>
      {photos.map(([file, author, licence]) => <li key={file}>
        <a href={`https://commons.wikimedia.org/wiki/File:${encodeURIComponent(file.replace(/ /g, "_"))}`}>
          {file.replace(".jpg", "")}
        </a> · {author} · <a href={`https://creativecommons.org/licenses/${licence}/4.0/`}>CC {licence.toUpperCase()} 4.0</a>
      </li>)}
      {calendarPreview.map(({ circuit }) => {
        const credit = circuit?.attribution;
        return credit && <li key={credit.fileName}>
          <a href={credit.commonsUrl}>{credit.fileName}</a> · {credit.author} · <a href={credit.licenseUrl}>{credit.license}</a>
        </li>;
      })}
    </ul>
  </details>;
}

export function SiteFooter({ brand, links }: { brand: ReactNode; links: ReactNode }) {
  return <footer className="pp-footer">
    <div className="pp-wrap">
      <div className="pp-foot-top">
        {brand}
        <a href="https://github.com/Nishant788-v/F1-Race-Predictor">GitHub ↗</a>
      </div>
      <nav aria-label="Footer">{links}</nav>
      <p>{currentSeason} standings and results through Round {updateMetadata.round} · Updated {dateLabel(updateMetadata.last_updated_utc)} UTC
        {" · "}<a href={updateMetadata.api_source}>Jolpica F1</a> data, reformatted and analysed under{" "}
        <a href="https://creativecommons.org/licenses/by-nc-sa/4.0/">CC BY-NC-SA 4.0</a></p>
      {archiveInfo.races && <p>Separate historical archive through {currentSeason} Round {archiveInfo.races}
        {" · "}{archiveInfo.records.toLocaleString("en-GB")} driver results · {archiveInfo.features} pre-race features.
        {" "}Archive results are excluded from the season snapshot.</p>}
      <Credits />
      <p>PodiumPredict is an independent project, unaffiliated with Formula 1, the FIA or the teams.</p>
    </div>
  </footer>;
}
