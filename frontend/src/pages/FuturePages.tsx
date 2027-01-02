import { CloudRain, LockKeyhole, Sparkles } from "lucide-react";
import { useState } from "react";
import { PageHeader } from "../components/PageHeader";
import { circuits, currentConstructors, driverStandings } from "../data/projectData";

function Choice({
  label,
  options,
  value,
  onChange,
}: {
  label: string;
  options: string[];
  value: string;
  onChange: (value: string) => void;
}) {
  return (
    <fieldset>
      <legend>{label}</legend>
      <div className="segmented">
        {options.map((option) => (
          <button
            type="button"
            key={option}
            aria-pressed={value === option}
            className={value === option ? "selected" : ""}
            onClick={() => onChange(option)}
          >
            {option}
          </button>
        ))}
      </div>
    </fieldset>
  );
}

export function WhatIfPage() {
  const [driver, setDriver] = useState(driverStandings[0]?.driver_name ?? "");
  const [circuit, setCircuit] = useState(circuits[0]?.circuit_name ?? "");
  const [weather, setWeather] = useState("Dry");
  const [grid, setGrid] = useState(5);
  const [strategy, setStrategy] = useState("One-stop");
  return (
    <>
      <PageHeader
        eyebrow="Future capability"
        title="What-if predictor"
        description="Preview only. Change the example race setup to explore the controls. No prediction is calculated."
      />
      <section className="future-layout">
        <form className="panel predictor-panel" onSubmit={(event) => event.preventDefault()}>
          <div className="panel-heading">
            <div>
              <p className="eyebrow">Conditions</p>
              <h2>Race setup</h2>
            </div>
            <CloudRain size={19} />
          </div>
          <label>
            Driver
            <select value={driver} onChange={(event) => setDriver(event.target.value)}>
              {driverStandings.map((entry) => (
                <option key={entry.number}>{entry.driver_name}</option>
              ))}
            </select>
          </label>
          <label>
            Grand Prix / circuit
            <select value={circuit} onChange={(event) => setCircuit(event.target.value)}>
              {circuits.map((entry) => (
                <option key={entry.circuit_id}>{entry.circuit_name}</option>
              ))}
            </select>
          </label>
          <Choice label="Weather" options={["Dry", "Wet"]} value={weather} onChange={setWeather} />
          <label>
            Starting grid: <strong>P{grid}</strong>
            <input
              type="range"
              min="1"
              max={currentConstructors.length * 2}
              value={grid}
              onChange={(event) => setGrid(Number(event.target.value))}
            />
          </label>
          <Choice
            label="Tyre strategy"
            options={["One-stop", "Two-stop"]}
            value={strategy}
            onChange={setStrategy}
          />
          <p className="data-note">Settings stay in this page and are never submitted.</p>
        </form>
        <article className="panel prediction-pending">
          <span className="coming-soon">
            <LockKeyhole size={14} /> Preview only
          </span>
          <Sparkles size={32} />
          <h2>Forecasts unavailable</h2>
          <p>The website does not run a model for this setup.</p>
          <div className="prediction-placeholders">
            <div>
              <span>Expected finish</span>
              <b>—</b>
            </div>
            <div>
              <span>Win chance</span>
              <b>—</b>
            </div>
            <div>
              <span>Podium chance</span>
              <b>—</b>
            </div>
          </div>
          <p className="muted">
            PodiumPredict evaluates historical races offline. Live forecasts are unavailable.
          </p>
        </article>
      </section>
    </>
  );
}
