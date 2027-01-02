"""Offline, deterministic charts for the two verified comparison ledgers."""

import csv
import json
import math
from collections import defaultdict
from statistics import mean

import compare_models as experiment
from analysis_common import publish_reports
from baseline_charts import INK, MUTED, Sheet
from logistic_gallery import STYLE, TEAL, ORANGE, PURPLE, coefficients, key, trace

LABELS = ("Logistic", "Forest", "XGBoost")
COLORS = (TEAL, PURPLE, ORANGE)
HISTORY = ("Driver history", "#536d86")
STAGES = ("Development", "Validation")


def read(folder):
    experiment.verify_files(folder)
    report = json.loads((folder / "metrics.json").read_bytes())
    for file in ("per_race", "importance"):
        with (folder / f"{file}.csv").open(encoding="utf8", newline="") as stream:
            rows = list(csv.DictReader(stream))
        expected = (experiment.DEVELOPMENT if folder.name == "development"
                    else [f"2025-{n:02}" for n in range(1, 25)])
        if sorted({r["event"] for r in rows}) != expected:
            raise ValueError("Unexpected or locked events")
        report[file] = rows
    return report


def bars(stages, chosen, metric, title, maximum):
    precision = metric == "precision_at_3"
    s = Sheet(title, "Higher is better. Tied scores share remaining podium slots." if precision
              else "Lower is better. Each Grand Prix has equal weight.")
    names = experiment.REFERENCES[:3] + chosen
    labels = ["Equal field", "Driver history", "Constructor", *LABELS]
    colors = ["#8491a1", HISTORY[1], "#445572", *COLORS, "#986e17"]
    if precision:
        names.append("form")
        labels.append("Recent form")
    for start, phase, report in zip((192, 496), STAGES, stages):
        s.text(start, 110, f"{phase}   /   {report['events']} GPs", 16, weight=700)
        for i, name in enumerate(names):
            value = report["scores"][name][metric]
            y = 128 + i * 42
            if start == 192:
                s.text(32, y + 19, labels[i], 16, weight=700 if name in chosen else 400)
            s.rect(start, y, 196, 26, "#edf1f5")
            s.rect(start, y, 196 * value / maximum, 26, colors[i])
            s.text(start + 206, y + 19, f"{value:.2%}" if precision else f"{value:.5f}", 16)
    s.text(32, 436, f"Scale   0 to {maximum:g}", color=MUTED)
    return s.raw()


def series(report, chosen, phase, mode):
    title, note = {
        "calibration": ("Reliability", "Mean forecast vs observed podium rate by decile. Hover for bin size."),
        "distribution": ("Probability distribution", "Share of forecasts per probability bin. Labels give lower edges."),
        "race": ("Log loss by Grand Prix", "Chronological race index. Lower is better. Hover for season and round."),
    }[mode]
    s = Sheet(f"{title}  /  {phase}", note)
    key(s, [*zip(LABELS, COLORS), HISTORY])
    ceiling = 1.
    if mode == "race":
        peak = max(float(r["log_loss"]) for r in report["per_race"] if r["model"] in [*chosen, "driver_5"])
        ceiling = math.ceil(peak * 10) / 10
    for i in range(6):
        y = 394 - 52 * i
        s.line(76, y, 780, y)
        s.text(64, y + 5, f"{i * ceiling / 5:.2f}", anchor="end")
    if mode == "calibration":
        s.line(76, 394, 780, 134, INK, 1, "5 5")
        for i in range(6):
            s.text(76 + i * 140.8, 424, f"{i/5:.1f}", anchor="middle")
    if mode == "distribution":
        for i in range(10):
            s.text(111 + 70 * i, 424, f"{i/10:.1f}", anchor="middle")
    for j, (name, color) in enumerate(zip([*chosen, "driver_5"], [*COLORS, HISTORY[1]])):
        bins = report["scores"][name]["reliability"]
        if mode == "distribution":
            for b in bins:
                height = 260 * b["n"] / report["entries"]
                s.rect(85 + 700 * b["lower"] + 13 * j, 394 - height, 12, height, color)
        elif mode == "calibration":
            trace(s, [(76 + 704 * b["predicted"], 394 - 260 * b["observed"],
                       f"{name} · {b['predicted']:.1%} predicted, {b['observed']:.1%} observed, n={b['n']}")
                      for b in bins], color, 5)
        else:
            races = [r for r in report["per_race"] if r["model"] == name]
            points = []
            for i, r in enumerate(races):
                x = 76 + 704 * i / (len(races) - 1)
                v = float(r["log_loss"])
                points.append((x, 394 - 260 * v / ceiling, f"{name} · {r['event']} · {v:.4f}"))
                if not j and (i % 5 == 0 or i == len(races) - 1):
                    s.text(x, 424, i + 1, anchor="middle")
            trace(s, points, color, 3)
    return s.raw()


def uncertainty(stages, chosen, ranking=False):
    field, ref = ("correct", "form") if ranking else ("log_loss", "driver_5")
    s = Sheet("Podium hits vs recent form" if ranking else "Log loss vs driver history",
              "Paired 95% intervals from 10,000 GP resamples. " +
              ("Positive favours the model." if ranking else "Negative favours the model."))
    results = [{p["model"]: p for p in stage["paired"] if p["metric"] == field and p["reference"] == ref}
               for stage in stages]
    lo = min(0, *(r[name]["low"] for r in results for name in chosen))
    hi = max(0, *(r[name]["high"] for r in results for name in chosen))

    def xpos(x):
        return 250 + 405 * (x - lo) / (hi - lo or 1)

    s.line(xpos(0), 97, xpos(0), 395, INK, 1, "4 4")
    for i, name in enumerate(chosen):
        for j, result in enumerate(results):
            r = result[name]
            y = 122 + i * 101 + j * 43
            s.text(30, y + 5, f"{LABELS[i]}   /   {STAGES[j]}", 16)
            s.line(xpos(r["low"]), y, xpos(r["high"]), y, COLORS[i], 3)
            s.point(xpos(r["difference"]), y, 6, COLORS[i], f"{r['low']:+.5f} to {r['high']:+.5f}")
            s.text(780, y + 5, f"{r['difference']:+.5f}", 16, "end", COLORS[i], 700)
    s.text(250, 427, f"{lo:+.3f}", anchor="middle")
    s.text(655, 427, f"{hi:+.3f}", anchor="middle")
    return s.raw()


def importance(rows, name, label, color):
    values = defaultdict(list)
    for r in rows:
        if r["model"] == name:
            values[r["feature"]].append(float(r["weight"]))
    measure = "normalized Gini decrease" if label == "Forest" else "normalized split gain"
    s = Sheet(f"{label}  /  development", f"Mean {measure} across folds retaining each input. Within-model shares.")
    top = sorted(((mean(v), k) for k, v in values.items()), reverse=True)[:10]
    for i, (value, feature) in enumerate(top):
        y = 100 + 33 * i
        s.text(32, y + 15, feature.replace("_", " "), 16)
        s.rect(335, y, 360 * value / top[0][0], 19, color)
        s.text(782, y + 15, f"{value:.1%}", 16, "end", color, 700)
    return s.raw()


def diagnostics(stages, chosen, seasons):
    if seasons:
        s = Sheet("Performance across seasons", "Log loss for each chronological season. Lower is better.")
        labels = ["2023", "2024", "2025"]
        data = {year: report["scores"] for stage in stages for year, report in stage["seasons"].items()}
        values = [[data[year][m]["log_loss"] for m in chosen + ["driver_5"]] for year in labels]
        key(s, [*zip(LABELS, COLORS), HISTORY])
    else:
        s = Sheet("Training and held-out loss", "Each point compares the mean training-prefix loss with the next-GP loss.")
        key(s, [("Training", "#97a9be"), ("Held out", INK)])
        labels, values = [], []
        for stage, phase in zip(stages, STAGES):
            for name, label in zip(chosen, LABELS):
                labels.append(f"{label}  /  {phase}")
                values.append([stage["scores"][name][m] for m in ("training_loss", "log_loss")])
    if seasons:
        for i, year in enumerate(labels):
            x = 100 + i * 236
            for j, color in enumerate([*COLORS, HISTORY[1]]):
                value = values[i][j]
                height = value * 675
                s.rect(x + j * 52, 384 - height, 47, height, color)
                s.text(x + j * 52 + 23, 377 - height, f"{value:.3f}", anchor="middle")
            s.text(x + 100, 418, year, 17, "middle", weight=700)
    else:
        start = .18
        for j, label in enumerate(labels):
            y = 146 + j * 46
            s.text(32, y + 5, label, 16)
            a, b = values[j]
            x1, x2 = [260 + (v - start) * 3000 for v in (a, b)]
            s.line(x1, y, x2, y, MUTED, 2)
            s.point(x1, y, 7, "#97a9be", f"{a:.5f}")
            s.point(x2, y, 6, INK, f"{b:.5f}")
            s.text(782, y + 5, f"Gap   {b-a:+.4f}", 15, "end")
        for i in range(5):
            s.text(260 + i * 90, 426, f"{start+i*.03:.2f}", anchor="middle")
    return s.raw()


def block_checks(stages, chosen):
    """Repeat the loss and hit comparisons with the LR study's moving blocks."""
    rows = []
    for label, stage in zip(STAGES, stages):
        scores = [dict(r, **{k: float(r[k]) for k in ("log_loss", "brier", "correct") if r[k] != ""})
                  for r in stage["per_race"]]
        for i, name in enumerate(chosen):
            pair = (name, chosen[(i + 1) % len(chosen)])
            for r in experiment.lr.paired(scores, name, pair):
                if r["block"] == experiment.lr.BLOCK:
                    rows.append(dict(stage=label, **r))
    return experiment.base.csv_bytes(rows)


def score_table(report, chosen, title):
    labels = ("Method", "Loss", "Brier", "Hits / 3", "Precision@3", "Perfect", "Mean sum")
    table = [f'<details class="race"><summary>{title} · scores in numbers</summary><table><thead><tr>',
             *(f"<th>{k}</th>" for k in labels), "</tr></thead><tbody>"]
    for name, label in zip(experiment.REFERENCES + chosen,
                           ["Equal field", "Driver history", "Constructor", "Recent form", *LABELS]):
        r = report["scores"][name]

        def value(k, digits=5):
            return f"{r[k]:.{digits}f}" if k in r else "—"

        cells = [label, value("log_loss"), value("brier"), value("correct", 3),
                 f"{r['precision_at_3']:.2%}", f"{r['perfect']:.2%}", value("mean_mass", 3)]
        table.append("<tr>" + "".join(f'<td data-label="{k}">{v}</td>' for k, v in zip(labels, cells)) + "</tr>")
    return "".join([*table, "</tbody></table></details>"])


def render(output=experiment.OUTPUT):
    lr_choice = experiment.lr.read_freeze(experiment.inputs.OUTPUT / "development")
    freeze = experiment.read_freeze(output / "development", lr_choice)
    if (output / "validation/frozen.json").read_bytes() != experiment.json_bytes(freeze):
        raise ValueError("Selections differ")
    stages = [read(output / phase) for phase in ("development", "validation")]
    chosen = [freeze["selected"][k] for k in ("logistic", "forest", "boost")]
    weights = stages[0]["importance"]
    files = {"block_sensitivity.csv": block_checks(stages, chosen)}
    sections = [score_table(data, chosen, title) for title, data in zip(STAGES, stages)]

    def section(anchor, heading, note, charts):
        sections.append(f'<section id="{anchor}"><h2>{heading}</h2><p>{note}</p><div class="grid">')
        for stem, svg in charts.items():
            files[stem + ".svg"] = svg
            sections.append(f'<figure><a href="{stem}.svg">{svg.decode()}</a></figure>')
        sections.append("</div></section>")

    section("scores", "01   /   The same races, seven methods",
            "Recent form only ranks drivers. The remaining methods estimate independent podium probabilities.", {
                "loss": bars(stages, chosen, "log_loss", "Log loss", .45),
                "brier": bars(stages, chosen, "brier", "Brier score", .15),
                "precision": bars(stages, chosen, "precision_at_3", "Precision at three", 1),
                "seasons": diagnostics(stages, chosen, True)})
    section("uncertainty", "02   /   How certain are the differences?",
            "A line spanning zero leaves the direction uncertain. These intervals condition on the selected settings.", {
                "paired-loss": uncertainty(stages, chosen),
                "paired-hits": uncertainty(stages, chosen, True)})
    for mode, title, note in (
        ("calibration", "03   /   Calibration", "The diagonal marks agreement. Extreme bins can contain very few entries."),
        ("distribution", "04   /   Raw probabilities", "Each bar counts the fraction of drivers in one probability range."),
        ("race", "05   /   Race-by-race variation", "Peaks indicate fields where the results were especially surprising.")):
        section(mode, title, note, {f"{mode}-{phase.lower()}": series(data, chosen, phase, mode)
                                   for phase, data in zip(STAGES, stages)})
    section("signals", "06   /   Generalization and feature associations",
            "Training loss uses races seen during fitting. Trees can share or concentrate credit among related predictors. "
            "The three feature scales have different meanings and cannot establish causal effects.", {
                "generalization": diagnostics(stages, chosen, False),
                "coefficients": coefficients({"coefficients": [dict(r, coefficient=r["weight"]) for r in weights
                                                              if r["model"] == chosen[0]]}, chosen[0]),
                "forest": importance(weights, chosen[1], LABELS[1], COLORS[1]),
                "boost": importance(weights, chosen[2], LABELS[2], COLORS[2])})
    scores = stages[1]["scores"]
    best = min(chosen, key=lambda n: scores[n]["log_loss"])
    top = max(chosen, key=lambda n: scores[n]["correct"])
    html = f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>PodiumPredict · Model comparison</title><style>{STYLE}
header p{{font-size:18px}}section{{scroll-margin-top:15px}}h2{{letter-spacing:-.025em}}
a:focus-visible{{outline:3px solid #e99445;outline-offset:-3px}}figure a{{min-width:620px}}
@media(max-width:660px){{header{{padding:24px 5%}}header small{{font-size:11px}}header p{{font-size:16px}}
figure a,figure svg{{min-width:0}}figure a::after{{content:"Open full-size chart ↗";display:block;
padding:8px 12px;color:#00695e;font-size:14px}}h2{{font-size:21px}}}}
</style><header><small>PODIUMPREDICT &nbsp; / &nbsp; V0.7.3 &nbsp; / &nbsp; RETROSPECTIVE</small>
<h1>Who makes the podium?</h1>
<p>On the 24 validation races, {LABELS[chosen.index(best)]} recorded the lowest model log loss
({scores[best]['log_loss']:.5f}). {LABELS[chosen.index(top)]} averaged {scores[top]['correct']:.2f}
correct selections out of three. The race sample leaves uncertainty about which model leads.</p>
<nav><a href="#scores">Scores</a><a href="#uncertainty">Intervals</a><a href="#calibration">Calibration</a>
<a href="#distribution">Distribution</a><a href="#race">Race log</a><a href="#signals">Features</a></nav></header>
<main><p>2023–24 development · 46 races &nbsp; / &nbsp; 2025 frozen validation · 24 races<br>
Expand the tables for exact scores or open a chart to zoom in.</p>
{''.join(sections)}<p><a href="block_sensitivity.csv">Four-race block sensitivity (CSV)</a></p>
<p>Retrospective roster proxy · Earlier eligible races only · No live forecasts</p></main></html>"""
    publish_reports(output / "gallery", {**files, "index.html": html.encode()})
    print(output / "gallery/index.html")


if __name__ == "__main__":
    render()
