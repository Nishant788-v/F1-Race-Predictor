"""Run development first, then validate the frozen choices without opening the locked split."""

import argparse
import csv
import io
import platform
from dataclasses import replace
from pathlib import Path
from statistics import mean

import numpy as np
import pandas as pd

from podium.evaluation import baseline_engine as engine
from podium.snapshots import v071
from podium.evaluation import baseline_metrics as metrics
from podium import ml_dataset as ml
from analysis_common import publish_reports

OUTPUT = ml.DATA.parent / "build" / "baselines-v0.7.2"
GRID = {f: engine.STRENGTHS for f in engine.FAMILIES}


def csv_bytes(rows):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=rows[0].keys(), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode()


def select(race_scores):
    """A common fixed grid and a deterministic smaller-k tie break, independently by family."""
    expected = set(v071.DEVELOPMENT)
    if {r["event"] for r in race_scores} != expected:
        raise ValueError("Selection must use only the 46 development GPs")
    scores, settings = {}, {}
    for family in engine.FAMILIES:
        grid = {}
        for k in engine.STRENGTHS:
            results = [r for r in race_scores if r["model"] == f"{family}_{k}"]
            if len(results) != 46 or {r["event"] for r in results} != expected:
                raise ValueError("Incomplete candidate")
            grid[k] = mean(r["log_loss"] for r in results)
        scores[family] = {str(k): v for k, v in grid.items()}
        settings[family] = [min(grid, key=lambda k: (grid[k], k))]
    return dict(settings=settings, candidates=scores, objective="minimum race-mean log loss",
                development_end="2024-24", dataset=engine.MANIFEST)


def sensitivity(races, saved, settings, validation, main, details):
    selected = engine.model_names(settings)
    report = {}
    for season in (2025,) if validation else (2023, 2024):
        subset = {key: rows for key, rows in saved.items() if key.startswith(str(season))}
        report[str(season)] = metrics.summarize(*metrics.evaluate(races, subset, selected), selected)
    for name, exclude in [("without_short_fields", lambda r: r.short),
                          ("without_uncertain_dns_events", lambda r: r.uncertain)]:
        # Exclusions here are reporting masks. Do not erase already observed race history.
        subset = {r.key: saved[r.key] for r in races if r.key in saved and not exclude(r)}
        report[name] = metrics.summarize(*metrics.evaluate(races, subset, selected), selected)
    adjusted = [replace(r, roster=tuple(e for e in r.roster if e.driver not in r.uncertain),
                        outcomes={d: v for d, v in r.outcomes.items() if d not in r.uncertain},
                        uncertain=frozenset()) for r in races]
    alt, _ = engine.replay(adjusted, settings, validation, check_form=False)
    report["replay_without_uncertain_dns"] = metrics.summarize(
        *metrics.evaluate(adjusted, alt, selected), selected)
    archived = metrics.evaluate(races, saved, ["archived_form"])[0]
    report["archived_form"] = dict(changed_inputs=sum(r["form"] != r["archived_form"] for r in details),
                                   correct=mean(r["correct"] for r in archived),
                                   perfect=mean(r["perfect"] for r in archived))
    report["groups"] = metrics.slices(details, selected)
    report["paired_intervals"] = metrics.intervals(main, selected)
    return report


def experiment(races, manifest, frozen=None):
    validation = frozen is not None
    settings = frozen["settings"] if validation else GRID
    saved, folds = engine.replay(races, settings, validation)
    names = engine.model_names(settings)
    scores, details = metrics.evaluate(races, saved, names)
    if not validation:
        frozen = select(scores)
    selected = engine.model_names(frozen["settings"])
    results = metrics.summarize(scores, details, names)
    results["selected"] = selected
    results["sensitivity"] = sensitivity(races, saved, frozen["settings"], validation, scores, details)
    predictions = [row for rows in saved.values() for row in rows]
    contributions = []
    for row in details:
        y = row["podium"]
        entry = dict(event=row["event"], driver=row["driver"], podium=y,
                     short_field=row["short"], uncertain_dns=row["uncertain"])
        for m in selected[:-1]:
            entry[m + "_loss"] = metrics.loss(y, row[m])
            entry[m + "_brier"] = (y - row[m]) ** 2
        contributions.append(entry)
    scripts = [Path(__file__), Path(engine.__file__), Path(metrics.__file__), Path(v071.__file__)]
    metadata = dict(version="0.7.2", stage="validation" if validation else "development",
                    dataset_manifest_sha256=engine.MANIFEST, source_sha256=manifest["source_sha256"],
                    dataset_artifacts=manifest["artifact_sha256"],
                    code_sha256={p.name: ml.common.digest(p.read_bytes().replace(b"\r\n", b"\n")) for p in scripts},
                    python=platform.python_version(), numpy=np.__version__, pandas=pd.__version__,
                    prior="earlier eligible podiums / earlier eligible entries", candidates=settings,
                    ties="expected outcome under uniform boundary ties", form="last five eligible points",
                    bootstrap=dict(seed=metrics.SEED, draws=metrics.DRAWS, unit="whole GP", level=.95),
                    log_floor=metrics.EPS, end=races[-1].key, availability=ml.MODE)
    files = {
        "predictions.csv": csv_bytes(predictions), "per_race.csv": csv_bytes(scores),
        "outcomes_and_losses.csv": csv_bytes(contributions), "folds.json": ml.json_bytes(folds),
        "metrics.json": ml.json_bytes(results), "frozen.json": ml.json_bytes(frozen),
    }
    metadata["sha256"] = {k: ml.common.digest(v) for k, v in files.items()}
    files["experiment.json"] = ml.json_bytes(metadata)
    return files, frozen, results


def run(validation=False, output=OUTPUT):
    dev, manifest = engine.load_races()
    files, frozen, summary = experiment(dev, manifest)
    if validation:
        # Check the complete saved development run before reading validation inputs.
        for name, expected in files.items():
            if (output / "development" / name).read_bytes() != expected:
                raise ValueError(f"Development {name} changed. Review and freeze again.")
        races, manifest = engine.load_races(validation=True)
        files, _, summary = experiment(races, manifest, frozen)
    publish_reports(output / ("validation" if validation else "development"), files)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--validate", action="store_true", help="Require a saved development freeze and score 2025")
    try:
        result = run(parser.parse_args().validate)
    except (ValueError, OSError, KeyError, csv.Error) as error:
        raise SystemExit(f"FAIL: {error}") from error
    print(result["events"], "GPs,", result["entries"], "entries")
    for name, score in result["scores"].items():
        print(name, "log loss", score.get("log_loss"), "correct", score["correct"])
    print("Selected", result["selected"])
