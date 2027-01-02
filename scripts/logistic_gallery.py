"""Build a standalone local review from the two checked experiment directories."""

import csv
import json
import math
from collections import defaultdict
from html import escape
from statistics import mean

import numpy as np
from scipy.optimize import root
from scipy.special import expit, logit

from analysis_common import publish_reports
from baseline_charts import Sheet, INK, MUTED, LIGHT
from evaluate_baselines import csv_bytes
from evaluate_logistic import OUTPUT, EXAMPLES, REFERENCES, read_freeze
from podium.features.common import digest

TEAL, ORANGE, PURPLE = "#00695e", "#ba421b", "#6143a4"
PALETTE = ["#7d8a97", ORANGE, "#476281", PURPLE, TEAL]


def read(stage):
    directory = OUTPUT / stage
    meta = json.loads((directory / "experiment.json").read_bytes())
    for file, checksum in meta["outputs"].items():
        if digest((directory / file).read_bytes()) != checksum:
            raise ValueError(f"Changed {stage} {file}")
    data = {}
    for stem in ("forecasts", "coefficients", "per_race", "contributions", "predictions"):
        with (directory / f"{stem}.csv").open(encoding="utf8", newline="") as stream:
            data[stem] = list(csv.DictReader(stream))
        if any(int(row["event"][:4]) >= 2026 for row in data[stem]):
            raise ValueError("Locked record")
    data["metrics"] = json.loads((directory / "metrics.json").read_bytes())
    return data


def development_diagnostics(data, freeze):
    """Check the two pooled calibration moments without altering any forecasts."""
    labels = {(r["event"], r["driver"]): int(r["podium"]) for r in data["forecasts"]}
    rows = data["predictions"]
    y = np.array([labels[r["event"], r["driver"]] for r in rows])
    summary = []
    for config in freeze["development"]:
        name = config["name"]
        score = data["metrics"]["scores"][name]
        x = logit(np.clip([float(r[name]) for r in rows], 1e-15, 1 - 1e-15))

        def moments(params):
            residual = expit(params[0] + params[1] * x) - y
            return [residual.sum(), residual @ x]

        # A neutral start avoids saturation for extreme C=10 forecasts.
        diagnostic = root(moments, [0., 0.], tol=1e-11)
        if not diagnostic.success or max(abs(diagnostic.fun)) > 1e-7:
            raise ValueError(f"Review diagnostic stability for {name}")
        if score["slope"] is not None and not np.allclose(
                diagnostic.x, [score["intercept"], score["slope"]], atol=1e-7, rtol=0):
            raise ValueError(f"Calibration diagnostic disagreement for {name}")
        summary.append(dict(config, intercept=diagnostic.x[0], slope=diagnostic.x[1],
                            fallback=score["slope"] is None, correct=score["correct"]))
    return csv_bytes(summary)


def comparison(stages, selected, metric, title, maximum):
    s = Sheet(title, "Expected hits after sharing tied slots equally." if metric == "correct"
              else "Equal weight per Grand Prix. Lower is better.")
    names = [*REFERENCES[:3], *selected]
    labels = ["Equal field", "Driver history", "Constructor", "Compact LR", "Full LR"]
    if metric == "correct":
        names.append("form")
        labels.append("Recent form")
    for x, label, data in zip((190, 494), ("Development  ·  46 GPs", "Validation  ·  24 GPs"), stages):
        s.text(x, 112, label, 16, weight=700)
        for i, name in enumerate(names):
            y = 132 + i * (48 if len(names) == 6 else 54)
            v = data["metrics"]["scores"][name][metric]
            if x == 190:
                s.text(32, y + 21, labels[i], 16, weight=700 if i == 4 else 400)
            s.rect(x, y, 206, 28, "#edf1f5")
            s.rect(x, y, v * 206 / maximum, 28, (PALETTE + ["#866319"])[i])
            s.text(x + 214, y + 20, f"{v:.4f}", 16, weight=700)
    s.text(32, 434, f"Common scale   0 – {maximum:g}", color=MUTED)
    return s.raw()


def key(s, items):
    for x, (name, color) in zip((72, 260, 444, 632), items):
        s.rect(x, 96, 12, 12, color)
        s.text(x + 20, 108, name, 15)


def trace(s, points, color, radius=4):
    for a, b in zip(points, points[1:]):
        s.line(a[0], a[1], b[0], b[1], color, 2)
    for x, y, title in points:
        s.point(x, y, radius, color, title)


def search(freeze):
    s = Sheet("Regularization  /  development only", "Mean log loss across 46 folds. Higher C weakens the L2 penalty.")
    groups = [("Full", TEAL), ("Full + flags", "#387caf"), ("Compact", PURPLE), ("Compact + flags", ORANGE)]
    key(s, groups)
    for i in range(6):
        y = 385 - i * 48
        s.line(75, y, 778, y)
        s.text(60, y + 5, f"{.27 + i * .05:.2f}", anchor="end")
    for i, (family, flags) in enumerate((("full", False), ("full", True), ("compact", False), ("compact", True))):
        entries = sorted((r for r in freeze["development"] if r["family"] == family and r["indicators"] == flags),
                         key=lambda r: r["C"])
        points = []
        for j, row in enumerate(entries):
            x = 100 + j * 160
            if i == 0:
                s.text(x, 417, f'C = {row["C"]:g}', 15, "middle")
            points.append((x, 385 - 960 * (row["log_loss"] - .27),
                           f'{groups[i][0]} · C={row["C"]:g} · {row["log_loss"]:.5f}'))
        trace(s, points, groups[i][1], 7 if not flags else 4)
    return s.raw()


def curves(data, phase, winner, distribution=False):
    title = "Probability distribution" if distribution else "Reliability"
    subtitle = ("Share of forecasts in each 10-point band." if distribution else
                "Observed versus predicted podium rate. Dashed line shows ideal calibration.")
    s = Sheet(f"{title}  /  {phase}", subtitle)
    models = [(winner, TEAL, "Logistic"), ("driver_5", ORANGE, "Driver history")]
    key(s, [(label, color) for _, color, label in models])
    for j in range(6):
        y = 380 - 48 * j
        s.line(78, y, 780, y)
        s.text(65, y + 5, f"{20*j}%", anchor="end")
        if not distribution:
            s.text(78 + j * 140, 403, f"{20*j}%", anchor="middle")
    if distribution:
        for j in range(10):
            s.text(113 + j * 70, 404, f"{10*j}–{10*(j+1)}", anchor="middle")
    else:
        s.line(78, 380, 778, 140, MUTED, 1.5, "5 5")
    s.text(428, 433, "Predicted probability (%)", 15, "middle")
    for i, (model, color, label) in enumerate(models):
        points = []
        for row in data["metrics"]["scores"][model]["reliability"]:
            p, y, n = row["predicted"], row["observed"], row["n"]
            if distribution:
                h = 240 * n / data["metrics"]["entries"]
                x = 89 + 70 * round(row["lower"] * 10) + 26 * i
                s.rect(x, 380 - h, 22, h, color)
                s.text(x + 11, 374 - h, n, 12, "middle")
            else:
                points.append((78 + 700 * p, 380 - 240 * y, f"{label} · {p:.1%} predicted · {y:.1%} observed · n={n}"))
        if points:
            trace(s, points, color, 5)
    return s.raw()


def timeline(data, phase, winner, mass=False):
    field = "mass" if mass else "log_loss"
    s = Sheet(("Field probability sums" if mass else "Race log loss") + "  /  " + phase,
              "Raw forecasts. Dashed line marks three podium places." if mass
              else "Average driver loss per race. Lower is better.")
    key(s, [("Logistic", TEAL), ("Driver history", ORANGE)])
    series = [[r for r in data["per_race"] if r["model"] == m] for m in (winner, "driver_5")]
    lo, hi = (1.5, 4) if mass else (0, max(1, math.ceil(max(float(r[field]) for g in series for r in g) * 5) / 5))
    for j in range(6):
        value = lo + j * (hi - lo) / 5
        y = 380 - 48 * j
        s.line(74, y, 780, y, INK if value == 3 else LIGHT, 1, "5 5" if value == 3 else "")
        s.text(62, y + 5, f"{value:.2f}", anchor="end")
    for group, color in zip(series, (TEAL, ORANGE)):
        points = []
        for i, r in enumerate(group):
            x = 81 + i * 689 / (len(group) - 1)
            v = float(r[field])
            if not lo <= v <= hi:
                raise ValueError("Review chart axis")
            points.append((x, 380 - 240 * (v - lo) / (hi - lo), f'{r["event"]} · {v:.4f}'))
            if color == TEAL and int(r["event"][-2:]) in (1, 6, 12, 18, 24):
                s.text(x, 409, r["event"], 13, "middle")
        trace(s, points, color, 3)
    return s.raw()


def coefficients(data, winner):
    groups = defaultdict(list)
    for row in data["coefficients"]:
        if row["model"] == winner:
            groups[row["feature"]].append(float(row["coefficient"]))
    s = Sheet("Standardized coefficients  /  development", "Mean per training SD. Thin lines span the minimum and maximum across folds.")
    s.line(535, 96, 535, 410, INK)
    for j, (name, values) in enumerate(sorted(groups.items(), key=lambda pair: -abs(mean(pair[1])))[:10]):
        y = 113 + 30 * j
        v = mean(values)
        color = TEAL if v > 0 else ORANGE
        s.text(30, y + 5, name.replace("_", " "), 16)
        s.line(535 + 1040 * min(values), y, 535 + 1040 * max(values), y, color, 2)
        s.point(535 + 1040 * v, y, 6, color, name)
        s.text(786, y + 5, f"{v:+.3f}", 16, "end", color, 700)
    for i in (-.15, 0, .15):
        s.text(535 + 1040 * i, 429, f"{i:.2f}", anchor="middle")
    return s.raw()


def intervals(stages):
    s = Sheet("Paired uncertainty  /  log loss", "Full Logistic Regression minus driver history. Negative favours Logistic Regression.")
    key(s, [("Whole races", TEAL), ("4-race blocks", PURPLE)])
    for v in (-.1, -.075, -.05, -.025, 0, .025):
        x = 540 + 3200 * v
        s.line(x, 130, x, 385, INK if v == 0 else LIGHT)
        s.text(x, 412, f"{v:.3f}", anchor="middle")
    for i, stage in enumerate(stages):
        for r in stage["metrics"]["intervals"]:
            if r["reference"] != "driver_5" or r["metric"] != "log_loss":
                continue
            block = r["block"] == 4
            color = PURPLE if block else TEAL
            y = 159 + i * 137 + 51 * block
            s.text(30, y + 5, ["Development", "Validation"][i], 16)
            s.line(540 + 3200 * r["low"], y, 540 + 3200 * r["high"], y, color, 4)
            s.point(540 + 3200 * r["delta"], y, 7, color, "Paired difference")
            s.text(790, y + 5, f'[{r["low"]:.4f}, {r["high"]:.4f}]', 14, "end")
    return s.raw()


def race_table(event, stages):
    rows = [r for data in stages for r in data["forecasts"] if r["event"] == event]
    contributions = defaultdict(list)
    for data in stages:
        for r in data["contributions"]:
            if r["event"] == event:
                contributions[r["driver"]].append(r)
    title = f'{event} · {escape(rows[0]["race"])}'
    labels = ["Rank", "Driver", "Constructor", "Driver rate", "Team rate", "Logistic", "Result", "Podium"]
    body = []
    for row in rows:
        result = row["result"]
        parts = contributions[row["driver"]]
        notes = []
        for r in parts[:4]:
            notes.append(f'{escape(r["feature"])} = {float(r["value"]):.3g} ({float(r["contribution"]):+.3f})')
        bias = float(parts[0]["intercept"])
        total = sum(float(r["contribution"]) for r in parts)
        explain = (f'<details><summary>{escape(row["name"])}</summary><div>Intercept {bias:+.3f} · '
                   f'All terms {total:+.3f}<br>' + "<br>".join(notes) + "</div></details>")
        cells = [row["rank"], explain, escape(row["team"]), *(f'{float(row[k]):.2%}' for k in
                 ("historical", "constructor", "logistic")), "P" + result if result.isdigit() else escape(result),
                 row["podium"]]
        body.append(f'<tr class="p{row["podium"]}">' + "".join(
            f'<td data-label="{label}">{value}</td>' for label, value in zip(labels, cells)) + "</tr>")
    return (f'<details class="race" id="gp-{event}"><summary>{title} · {len(rows)} drivers</summary>'
            '<table><thead><tr>' + "".join(f"<th>{label}</th>" for label in labels) +
            "</tr></thead><tbody>" + "".join(body) + "</tbody></table></details>")


STYLE = """
*{box-sizing:border-box}body{margin:0;background:#edf1f3;color:#162942;font:16px/1.5 Arial,sans-serif}
header{background:#12243c;color:#fff;border-top:5px solid #38baa6;padding:36px 5%}
header small{color:#9be4d9;font-weight:bold;letter-spacing:2px}h1{font-size:clamp(30px,4vw,54px);letter-spacing:-.045em;margin:7px 0}
p{max-width:900px}nav{display:flex;gap:24px;flex-wrap:wrap}a{color:inherit;text-underline-offset:4px}
main{width:93%;max-width:1750px;margin:auto;padding:8px 0 48px}h2{margin:28px 0 12px;font-size:25px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,625px),1fr));gap:16px}
figure{margin:0;background:white;border:1px solid #dae2e6;overflow:auto}svg{display:block;width:100%;height:auto;min-width:620px}
figure a{display:block}summary{cursor:pointer;font-weight:bold}.race{margin:8px 0;background:white}
.race>summary{padding:16px 20px;border-left:4px solid #00695e}table{width:100%;border-collapse:collapse}
th,td{text-align:right;padding:10px;border-bottom:1px solid #dbe2e8;font-variant-numeric:tabular-nums}
th{color:white;background:#213958}td:nth-child(2),td:nth-child(3),th:nth-child(2),th:nth-child(3){text-align:left}
td:nth-child(6){font-weight:bold;color:#00695e}.p1{background:#dcf4ed}td details div{font-size:14px;overflow-wrap:anywhere;max-width:370px}
@media(max-width:970px){table,tbody,tr,td{display:block}thead{position:absolute;display:block;width:1px;height:1px;overflow:hidden;clip-path:inset(100%)}tr{padding:12px;border-top:1px solid #ccd6e1}
.grid{grid-template-columns:minmax(0,1fr)}figure{min-width:0;max-width:100%}
td,td:nth-child(2),td:nth-child(3){display:grid;grid-template-columns:100px minmax(0,1fr);text-align:right;gap:8px;padding:5px;font-size:15px;border:0}
td:before{content:attr(data-label);color:#526580;text-align:left;font-weight:400}td details div{text-align:left}nav{gap:14px}}
"""


def printable_tables(stages):
    lines = ["# Retrospective podium forecasts · V0.7.3", "",
             "Each race uses earlier eligible GPs only. Driver and team rates are the frozen V0.7.2 "
             "references. Logistic probabilities are raw. Rank uses full precision. Actual results "
             "and targets were joined after prediction.", ""]
    for event in EXAMPLES:
        rows = [r for data in stages for r in data["forecasts"] if r["event"] == event]
        lines.extend([f'## {event} · {rows[0]["race"]}', "",
                      "| Rank | Driver | Constructor | Driver rate | Team rate | Logistic | Actual | Podium |",
                      "| ---: | --- | --- | ---: | ---: | ---: | --- | ---: |"])
        for row in rows:
            result = row["result"]
            if result.isdigit():
                result = "P" + result
            lines.append(f'| {row["rank"]} | {row["name"]} | {row["team"]} | '
                         f'{float(row["historical"]):.2%} | {float(row["constructor"]):.2%} | '
                         f'{float(row["logistic"]):.2%} | {result} | {row["podium"]} |')
        lines.append("")
    return "\n".join(lines).encode()


def render():
    freeze = read_freeze(OUTPUT / "development")
    if (OUTPUT / "validation/frozen.json").read_bytes() != (OUTPUT / "development/frozen.json").read_bytes():
        raise ValueError("Mismatched finalists")
    stages = [read("development"), read("validation")]
    winner = freeze["primary"]
    plots = {}
    sections = []

    def section(name, title, charts):
        sections.append(f'<section id="{name}"><h2>{title}</h2><div class="grid">')
        for stem, svg in charts.items():
            plots[stem + ".svg"] = svg
            sections.append(f'<figure><a href="{stem}.svg">{svg.decode()}</a></figure>')
        sections.append("</div></section>")

    section("scores", "Probability and ranking", {
        "log-loss": comparison(stages, freeze["finalists"], "log_loss", "Log loss", .5),
        "brier": comparison(stages, freeze["finalists"], "brier", "Brier score", .15),
        "top-three": comparison(stages, freeze["finalists"], "correct", "Correct selections out of three", 3),
        "intervals": intervals(stages)})
    section("fit", "Development choices", {"regularization": search(freeze),
                                           "coefficients": coefficients(stages[0], winner)})
    for name, title, function, option in [
        ("reliability", "Calibration", curves, False), ("distribution", "Distribution", curves, True),
        ("race", "Results by race", timeline, False), ("mass", "Probability sums", timeline, True)]:
        section(name, title, {name + "-" + period: function(data, period, winner, option)
                              for data, period in zip(stages, ("development", "validation"))})
    races = "".join(race_table(key, stages) for key in EXAMPLES)
    html = f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>PodiumPredict · Logistic Regression review</title><style>{STYLE}</style>
<header><small>PODIUMPREDICT &nbsp; / &nbsp; V0.7.3</small><h1>Retrospective podium forecasts</h1>
<p>46 development races &nbsp; · &nbsp; 24 frozen validation races &nbsp; · &nbsp; 1,397 forecasts</p>
<p>The full model reduced validation log loss by 18.2% against driver history. The difference in
top-three hits against recent form was inconclusive. All probabilities are raw.</p>
<nav><a href="#scores">Scores</a><a href="#fit">Coefficients</a><a href="#reliability">Calibration</a>
<a href="#race">Race history</a><a href="#fields">Driver tables</a></nav></header>
<main><p>Open a chart for its full-size SVG. On narrow screens, swipe within charts to read all labels.
Hover over points for values. LR denotes Logistic Regression.</p>
{''.join(sections)}<section id="fields"><h2>Six retrospective race fields</h2>
<p>Expand a race, then select a driver for the four largest contributions to log odds.
Inputs show values after training-fold imputation. Green rows mark actual podiums. Ranks use unrounded probabilities.</p>
{races}</section><p>Retrospective roster proxy · Source publication times remain incomplete.
Development settings were selected after comparing all 46 folds. No locked-period scores.</p></main></html>"""
    publish_reports(OUTPUT / "gallery", {**plots, "index.html": html.encode(),
                                         "development_diagnostics.csv": development_diagnostics(stages[0], freeze),
                                         "race_tables.md": printable_tables(stages)})
    print(OUTPUT / "gallery/index.html")


if __name__ == "__main__":
    render()
