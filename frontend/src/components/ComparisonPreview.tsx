import { previewEvent, previewEvents, type Comparison } from "../data/comparison";
import { preview } from "../data/comparisonFeatures";
import { Metrics } from "./ComparisonStats";

export default function ComparisonPreview({ data, labels, eventId, select }: {
  data: Comparison; labels: string[]; eventId?: string; select: (id?: string) => void;
}) {
  const events = previewEvents(data);
  const event = previewEvent(events, eventId);
  if (!events.length) return <p>No pre-race data in this selection.</p>;
  if (!event) return <section><h2>Race unavailable</h2>
    <p>This race is outside the current selection.</p>
    <button className="pf-action" onClick={() => select()}>Reset race selection</button>
  </section>;
  const values = [event.a,event.b].map(item => item && preview(event.race,item.result));
  return <section>
    <h2>Before the race</h2>
    <select aria-label="Feature cutoff" value={event.race.id} onChange={e => select(e.target.value.replace("/","-"))}>
      {events.map(({ race }) => <option key={race.id} value={race.id}>{race.season} · R{race.round} · {race.name}</option>)}
    </select>
    <p>{[event.a,event.b].map((item,i) => labels[i] + " · " + (item?.result.team ?? "No entry")).join(" / ")}</p>
    <p>V0.6 features exclude this race. Each five-race window follows prior appearances across seasons and circuits from 2022, using eligible observations only. A dash means missing history or no matching entry.</p>
    <Metrics labels={labels} rows={[
      ["Points per GP · 5", values.map(v => v?.form), undefined, "decimal"],
      ["Team points per GP · 5", values.map(v => v?.constructorPoints), undefined, "decimal"],
      ["Prior circuit entries", values.map(v => v?.starts)],
      ["Points per GP here", values.map(v => v?.circuit), undefined, "decimal"],
      ["DNF rate · 5", values.map(v => v?.retirement), undefined, "rate"],
      ["Average grid · 5", values.map(v => v?.grid), undefined, "decimal"],
      ["Places gained · 5", values.map(v => v?.places), undefined, "signed"],
      ["Finish spread · 5", values.map(v => v?.spread), undefined, "decimal"],
      ["Teammate pairs · 10", values.map(v => v?.pairs)],
      ["Ahead of teammate · 10", values.map(v => v?.teammate), undefined, "rate"],
    ]} />
    <p>Team points combine both cars. Circuit figures use all earlier visits. Teammate rates use paired finishes in the previous ten appearances, including other teammates.</p>
  </section>;
}
