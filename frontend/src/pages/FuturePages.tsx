import { profiles } from "../data/profiles";
import { BarChart3, CloudRain, Gauge, GitCompareArrows, LockKeyhole, Sparkles } from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useState } from "react";
import { PageHeader } from "../components/PageHeader";
import { circuits, currentDrivers, currentSeason } from "../data/projectData";

export function WhatIfPage() {
  const [driver, setDriver] = useState(currentDrivers[0]?.driver_name ?? "");
  const [circuit, setCircuit] = useState(circuits[0]?.circuit_name ?? "");
  const [weather, setWeather] = useState("Dry");
  const [grid, setGrid] = useState(5);
  const [strategy, setStrategy] = useState("One-stop");
  return <>
    <PageHeader eyebrow="Future capability" title="What-if predictor" description="The prediction engine does not exist yet. The controls below are an interaction-ready interface only and produce no prediction." />
    <section className="future-layout"><form className="panel predictor-panel" onSubmit={(event) => event.preventDefault()}><div className="panel-heading"><div><p className="eyebrow">Conditions</p><h2>Race setup</h2></div><CloudRain size={19} /></div><label>Driver<select value={driver} onChange={(event) => setDriver(event.target.value)}>{currentDrivers.map((entry) => <option key={entry.number}>{entry.driver_name}</option>)}</select></label><label>Grand Prix / circuit<select value={circuit} onChange={(event) => setCircuit(event.target.value)}>{circuits.map((entry) => <option key={entry.circuit_id}>{entry.circuit_name}</option>)}</select></label><fieldset><legend>Weather</legend><div className="segmented">{["Dry", "Wet"].map((entry) => <button className={weather === entry ? "selected" : ""} key={entry} type="button" onClick={() => setWeather(entry)}>{entry}</button>)}</div></fieldset><label>Starting grid: <strong>P{grid}</strong><input type="range" min="1" max="20" value={grid} onChange={(event) => setGrid(Number(event.target.value))} /></label><fieldset><legend>Tyre strategy</legend><div className="segmented">{["One-stop", "Two-stop"].map((entry) => <button className={strategy === entry ? "selected" : ""} key={entry} type="button" onClick={() => setStrategy(entry)}>{entry}</button>)}</div></fieldset><p className="data-note">Inputs are not sent anywhere. Backend prediction integration is pending.</p></form><article className="panel prediction-pending"><span className="coming-soon"><LockKeyhole size={14} /> Coming soon</span><Sparkles size={32} /><h2>Prediction engine pending</h2><p>Expected finishing position, win probability, podium probability and contribution factors will appear here after a validated engine is implemented.</p><div className="prediction-placeholders"><div><span>Expected finish</span><b>—</b></div><div><span>Win chance</span><b>—</b></div><div><span>Podium chance</span><b>—</b></div></div><p className="muted">No calculation or probability is shown because the project does not provide a prediction model.</p></article></section>
  </>;
}

export function ComparisonPage({ initialDriver }: { initialDriver?: number }) {
  const [first, setFirst] = useState(initialDriver ?? currentDrivers[0]?.number ?? 0);
  const [second, setSecond] = useState(currentDrivers.find((driver) => driver.number !== first)?.number ?? 0);
  const firstDriver = currentDrivers.find((driver) => driver.number === first) ?? currentDrivers[0];
  const secondDriver = currentDrivers.find((driver) => driver.number === second) ?? currentDrivers[1];
  const metricRows = [
    ["Current points", firstDriver?.points ?? 0, secondDriver?.points ?? 0],
    ["Current wins", firstDriver?.wins ?? 0, secondDriver?.wins ?? 0],
    ["Championship position", firstDriver?.position ?? 0, secondDriver?.position ?? 0],
    ["Titles through the 2026 finale", profiles.find((p) => p.number === first)?.bio.titles ?? 0, profiles.find((p) => p.number === second)?.bio.titles ?? 0],
  ] as const;
  return <>
    <PageHeader eyebrow={`Driver comparison · ${currentSeason}`} title="Driver comparison" description="Compare points, wins and championship positions." />
    <section className="panel comparison-controls"><GitCompareArrows size={19} /><label>Driver A<select value={first} onChange={(event) => setFirst(Number(event.target.value))}>{currentDrivers.map((entry) => <option value={entry.number} key={entry.number}>{entry.driver_name}</option>)}</select></label><span>vs</span><label>Driver B<select value={second} onChange={(event) => setSecond(Number(event.target.value))}>{currentDrivers.map((entry) => <option value={entry.number} key={entry.number}>{entry.driver_name}</option>)}</select></label></section>
    <section className="panel comparison-table"><div className="compare-name"><div><small>Driver A</small><h2>{firstDriver?.driver_name}</h2><span>{firstDriver?.team}</span></div><strong>ACTUAL<br />METRICS</strong><div><small>Driver B</small><h2>{secondDriver?.driver_name}</h2><span>{secondDriver?.team}</span></div></div>{metricRows.map(([label, firstValue, secondValue]) => { const total = Math.max(firstValue, secondValue, 1); return <div className="comparison-row" key={label}><strong>{firstValue}</strong><div><span>{label}</span><div className="dual-bar"><i style={{ width: `${(firstValue / total) * 50}%` }} /><i style={{ width: `${(secondValue / total) * 50}%` }} /></div></div><strong>{secondValue}</strong></div>; })}<p className="data-note">Season points and wins reflect Round 22. World titles include the 2026 finale.</p></section>
  </>;
}

export function AnalyticsPage() {
  const chartData = currentDrivers.slice(0, 10).map((driver) => ({ name: driver.driver_name.split(" ").slice(-1)[0], points: driver.points, wins: driver.wins }));
  return <>
    <PageHeader eyebrow={`Current snapshot · ${currentSeason}`} title="Analytics" description="The chart uses the same current standings snapshot as the rest of the season experience. Historical progression is not fabricated." />
    <section className="analytics-stage"><article className="panel chart-panel"><div className="panel-heading"><div><p className="eyebrow">Available now</p><h2>Points by driver</h2></div><BarChart3 size={19} /></div><div className="chart-wrap"><ResponsiveContainer width="100%" height="100%"><BarChart data={chartData} margin={{ top: 8, right: 8, bottom: 0, left: -18 }}><CartesianGrid vertical={false} stroke="currentColor" strokeOpacity={0.12} strokeDasharray="3 5" /><XAxis dataKey="name" tick={{ fill: "currentColor", fontSize: 11 }} axisLine={false} tickLine={false} /><YAxis tick={{ fill: "currentColor", fontSize: 11 }} axisLine={false} tickLine={false} /><Tooltip contentStyle={{ background: "#17171d", border: "1px solid #34343d", borderRadius: 0 }} /><Bar dataKey="points" fill="#e10600" /></BarChart></ResponsiveContainer></div></article><article className="analytics-pending"><span className="coming-soon"><LockKeyhole size={14} /> Coming soon</span><Gauge size={30} /><h2>Historical pace & progression</h2><p>Race-by-race trends, qualifying performance, pit strategy and reliability analytics need additional validated source data and backend support.</p><ul><li>Championship progression</li><li>Driver performance trends</li><li>Strategy and stint analysis</li></ul></article></section>
  </>;
}
