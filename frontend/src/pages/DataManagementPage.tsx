import { ArrowUpRight, CheckCircle2, CircleAlert } from "lucide-react";
import { archive, audit, coverage, features, gridConflicts, groups, missing, reportChecks } from "../data/dataStatus";
import { resultsUrl } from "../data/archive";
import { dateLabel } from "../data/homepage";
import { updateMetadata as snapshot } from "../data/projectData";
import "../styles/profiles.css";
import "../styles/insights.css";

const number = (value: number) => value.toLocaleString("en-US");
const timestamp = (date: string) => dateLabel(date) + " · " + date.slice(11, 19) + " UTC";
const checks = reportChecks();
const passed = checks.filter(check => check.ok).length;
const latest = coverage[0];
// Link to the matching dataset revision even after the redesign branch is removed.
const repository = "https://github.com/Nishant788-v/F1-Race-Predictor/tree/5a5d108a29681264e0e7681bb7b4195e82ac22ac/data/";

function Completeness({ cells, blanks }: { cells: number; blanks: number }) {
  if (!cells || !Number.isFinite(blanks) || blanks < 0 || blanks > cells) return <>Unavailable</>;
  const percent = (1 - blanks / cells) * 100;
  return <span className="ds-fill"><span><i style={{width:percent+"%"}} /></span>{percent.toFixed(2)}%</span>;
}

export function DataManagementPage() {
  return <article className="pp-wrap pf-page insights">
    <div className="pf-label">PodiumPredict · Data status</div>
    <header className="in-heading">
      <h1>Data management</h1>
      <a className="in-link" href="#/analytics">Analytics <ArrowUpRight size={18}/></a>
    </header>
    <p className="pf-muted">Read-only snapshots from <a href={archive.api_source}>Jolpica F1 ↗</a> and the project’s feature pipeline. Dates show when each dataset was generated.</p>
    <div className="ds-sources">
      <section>
        <div className="pf-label">Standings snapshot</div>
        <h2>{snapshot.season} · Round {snapshot.round}</h2>
        <p>{snapshot.completed_races_count} of {snapshot.calendar_race_count} races · {snapshot.driver_count} drivers · {snapshot.constructor_count} teams</p>
        <time dateTime={snapshot.last_updated_utc}>{timestamp(snapshot.last_updated_utc)}</time>
        <a href="#/driver-standings">View standings ↗</a>
      </section>
      <section>
        <div className="pf-label">Historical archive</div>
        <h2>{coverage[coverage.length-1].year}–{latest.year}</h2>
        <p>{archive.total_completed_races} races · {number(archive.total_driver_results)} driver results · {features.unique_circuits} circuits</p>
        <time dateTime={archive.generated_at_utc}>{timestamp(archive.generated_at_utc)}</time>
        <a href={repository+"historical"}>Archive files ↗</a>
      </section>
      <section>
        <div className="pf-label">Pre-race features</div>
        <h2>{features.feature_count} features</h2>
        <p>{groups.length} groups · {number(features.total_records)} rows · V{features.feature_schema_version}</p>
        <time dateTime={features.generated_at_utc}>{timestamp(features.generated_at_utc)}</time>
        <a href={repository+"features"}>Feature files ↗</a>
      </section>
    </div>
    <p className="ds-note">The {latest.year} archive includes {latest.events.length} Grands Prix. Championship totals use the separate
      Round {snapshot.round} snapshot, including sprint points and adjustments. Archive results never extend those totals.</p>

    <section className="ds-section">
      <div className="in-heading"><h2>Season coverage</h2><span className="pf-muted">Select a season to browse races</span></div>
      <div className="in-scroll" tabIndex={0} role="region" aria-label="Season coverage">
        <table className="in-table">
          <thead><tr><th>Season</th><th>Races / calendar</th><th>Driver results</th><th>Blank cells</th><th>Feature completeness</th></tr></thead>
          <tbody>{coverage.map(s => <tr key={s.year}>
            <th scope="row"><a href={"#/calendar/"+s.year}>{s.year} ↗</a></th>
            <td>{s.events.length} / {s.calendar}</td><td>{number(s.records)}</td>
            <td>{s.matches ? number(s.blanks) : "Review"}</td>
            <td>{s.matches ? <Completeness cells={s.cells} blanks={s.blanks}/> : "Review"}</td>
          </tr>)}</tbody>
        </table>
      </div>
    </section>

    <div className="ds-split ds-section">
      <section>
        <h2>Feature completeness</h2>
        <p className="pf-muted">{number(missing.missing_count)} of {number(missing.cells)} feature cells are blank ({missing.missing_pct.toFixed(2)}%).
          {" "}{number(missing.complete_rows)} rows are complete. {number(missing.incomplete_rows)} have at least one blank.</p>
        <p className="pf-muted">A first appearance or too few eligible finishes can leave a value unavailable. Blanks stay distinct from zero.</p>
        {groups.map(g => <details key={g.name} className="ds-group">
          <summary><span>{g.name} ({g.names.length})</span><Completeness cells={g.cells} blanks={g.blanks}/></summary>
          <p>{number(g.blanks)} blank cells out of {number(g.cells)}</p>
          <ul>{g.names.map(name => <li key={name}><code>{name}</code></li>)}</ul>
        </details>)}
      </section>
      <section>
        <h2>Validation <span className={passed === checks.length ? "ds-ok" : "ds-warn"}>{passed}/{checks.length}</span></h2>
        <p className="pf-muted">The browser checks coverage and report consistency. Feature integration and leakage results come from saved audits.</p>
        {checks.map(({name,detail,ok}) => <div className="ds-check" key={name}>
          <b>{name}</b><span className={ok ? "ds-ok" : "ds-warn"}>{ok ? <CheckCircle2 size={16}/> : <CircleAlert size={16}/>}{ok ? "Passed" : "Review"}</span>
          <small>{detail}</small>
        </div>)}
        <p className="pf-muted">The replay checked {number(audit.replay.values_checked)} values with {number(audit.replay.mismatches)} mismatches.
          Original publication and correction times are unavailable.</p>
        <a className="in-link" href={repository+"analysis"}>Validation reports <ArrowUpRight size={17}/></a>
      </section>
    </div>
    {gridConflicts.length > 0 && <details className="ds-note" open>
      <summary>Starting grid differences ({gridConflicts.length})</summary>
      <p>Season profiles show the earlier grid assignments. The archive excludes out-of-field slots from gains.
        Open each result for the race-day report.</p>
      {gridConflicts.map(({race,entry}) => <a key={race.id+entry.driverId} href={resultsUrl(race)}>
        {race.season} · R{race.round} · {entry.name} · Archive {entry.archive} / Snapshot {entry.snapshot} ↗
      </a>)}
    </details>}
  </article>;
}
