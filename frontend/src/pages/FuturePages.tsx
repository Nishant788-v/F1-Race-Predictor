import { CloudRain, LockKeyhole, Sparkles } from "lucide-react";
import { useState } from "react";
import { PageHeader } from "../components/PageHeader";
import { circuits, currentConstructors, driverStandings } from "../data/projectData";

export function WhatIfPage() {
  const [driver, setDriver] = useState(driverStandings[0]?.driver_name ?? "");
  const [circuit, setCircuit] = useState(circuits[0]?.circuit_name ?? "");
  const [weather, setWeather] = useState("Dry");
  const [grid, setGrid] = useState(5);
  const [strategy, setStrategy] = useState("One-stop");
  return <>
    <PageHeader eyebrow="Future capability" title="What-if predictor" description="The prediction engine does not exist yet. The controls below are an interaction-ready interface only and produce no prediction." />
    <section className="future-layout"><form className="panel predictor-panel" onSubmit={(event) => event.preventDefault()}><div className="panel-heading"><div><p className="eyebrow">Conditions</p><h2>Race setup</h2></div><CloudRain size={19} /></div><label>Driver<select value={driver} onChange={(event) => setDriver(event.target.value)}>{driverStandings.map((entry) => <option key={entry.number}>{entry.driver_name}</option>)}</select></label><label>Grand Prix / circuit<select value={circuit} onChange={(event) => setCircuit(event.target.value)}>{circuits.map((entry) => <option key={entry.circuit_id}>{entry.circuit_name}</option>)}</select></label><fieldset><legend>Weather</legend><div className="segmented">{["Dry", "Wet"].map((entry) => <button aria-pressed={weather === entry} className={weather === entry ? "selected" : ""} key={entry} type="button" onClick={() => setWeather(entry)}>{entry}</button>)}</div></fieldset><label>Starting grid: <strong>P{grid}</strong><input type="range" min="1" max={currentConstructors.length * 2} value={grid} onChange={(event) => setGrid(Number(event.target.value))} /></label><fieldset><legend>Tyre strategy</legend><div className="segmented">{["One-stop", "Two-stop"].map((entry) => <button aria-pressed={strategy === entry} className={strategy === entry ? "selected" : ""} key={entry} type="button" onClick={() => setStrategy(entry)}>{entry}</button>)}</div></fieldset><p className="data-note">Inputs are not sent anywhere. Backend prediction integration is pending.</p></form><article className="panel prediction-pending"><span className="coming-soon"><LockKeyhole size={14} /> Coming soon</span><Sparkles size={32} /><h2>Prediction engine pending</h2><p>These example controls produce no predictions. Race outcomes and probabilities are unavailable.</p><div className="prediction-placeholders"><div><span>Expected finish</span><b>—</b></div><div><span>Win chance</span><b>—</b></div><div><span>Podium chance</span><b>—</b></div></div><p className="muted">No calculation or probability is shown because the project does not provide a prediction model.</p></article></section>
  </>;
}
