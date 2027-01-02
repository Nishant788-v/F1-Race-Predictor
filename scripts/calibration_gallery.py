"""Render an offline V0.7.4 review from verified, paired results."""

import csv
import json

from calibration_charts import ML, bars, chart, intervals, label, table
from evaluate_calibration import OUTPUT, verify, conditions, ml
from podium.snapshots import v071

STYLE = """
*{box-sizing:border-box} body{margin:0;background:#eff3f6;color:#162942;font:16px/1.5 system-ui}
header{background:#142842;color:white;border-top:6px solid #00a99b}
main,header div{width:min(100% - 32px,1500px);margin:auto;padding:28px 0}
header p{max-width:820px;color:#d4e1ed}h1{font-size:clamp(2rem,4vw,3.5rem);margin:8px 0;line-height:1.1}
small{letter-spacing:.14em;font-weight:700;color:#75e1d4}a{color:white;margin-right:24px}
section{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:18px}
article,aside{background:white;border:1px solid #d6e0e8;border-radius:12px;overflow:hidden}
aside{margin:16px 0;padding:18px;border-left:5px solid #b75011}
h2{margin:32px 0 6px}summary{cursor:pointer;color:#006e70;font-weight:650;padding:14px 22px}
svg{display:block;width:100%;min-width:650px;height:auto}
.scroll{overflow:auto}details .scroll{max-height:420px}
table{font:14px/1.5 system-ui;border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}
th,td{text-align:right;white-space:nowrap;padding:7px 12px}th{background:#213952;color:white;position:sticky;top:0}
tr:nth-child(even){background:#f2f6f9}td:first-child,th:first-child{text-align:left}
@media(max-width:1180px){section{grid-template-columns:100%}}@media print{section{display:block}article{break-inside:avoid}}
"""


def read(stage):
    files = verify(OUTPUT / stage)
    report = json.loads(files["metrics.json"])
    rows = list(csv.DictReader(files["per_race.csv"].decode().splitlines()))
    expected = (v071.DEVELOPMENT if stage == "development"
                else tuple(f"{y}-{n:02}" for y,n in v071.VALIDATION))
    if any(tuple(r["event"] for r in rows if r["model"] == m) != expected for m in report["scores"]):
        raise ValueError("Missing, unordered or locked gallery events")
    if {r["model"] for r in rows} != report["scores"].keys():
        raise ValueError("Unexpected model")
    return report, rows, files["frozen.json"]


def diagrams(scores, family):
    names = [family, family+"_raw_field", family+"_platt", family+"_temperature"]
    ticks = [(i/5, f"{i*20}%") for i in range(6)]
    reliability, distribution = {}, {}
    for n in names:
        bins = {round(b["lower"]*10): b for b in scores[n]["reliability"]}
        total = sum(b["n"] for b in bins.values())
        reliability[n] = [(b["predicted"], b["observed"], f"{b['predicted']:.3%} · n={b['n']}")
                          for b in bins.values()]
        distribution[n] = [(i/10+.05, bins.get(i, {}).get("n", 0)/total,
                            f"{10*i}–{10*i+10}%") for i in range(10)]
    return (chart("Logistic reliability", "Observed podium fraction by forecast bin. Dashed line shows perfect agreement.",
                  reliability, "Mean forecast", ticks, (0, 1), True)
            + chart("Logistic forecast distribution", "Fraction of all entrants in each ten-point bin. Empty bins included.",
                    distribution, "Probability band", ticks, (0, 1)))


def timeline(rows, field, names, title, note):
    series = {}
    for n in names:
        pairs = [(r["event"], float(r[field])) for r in rows if r["model"] == n]
        series[n] = [(i/(len(pairs)-1), value, event) for i, (event, value) in enumerate(pairs)]
    ticks = [(x, key) for i, (x, _, key) in enumerate(series[names[0]])
             if i % (6 if len(pairs)>30 else 4) == 0]
    values = [p[1] for line in series.values() for p in line]
    return chart(title, note, series, "Season and round", ticks,
                 (min(values)-.08, max(values)+.08) if field == "mass" else (0, max(values)*1.05))


def panels(report, rows):
    scores = report["scores"]
    def compare(title, note, names, metric):
        return bars(title, note, [(label(n), scores[n][metric]) for n in names])
    basic = ["equal", "driver_5", "constructor_5"]
    yield compare("Statistical baselines", "Log loss per GP. Lower is better.", basic, "log_loss")
    yield compare("Historical models", "Precision at three. Recent form is a ranking control.",
                  ["form", *ML], "precision_at_3")
    yield compare("Recorded grid · retrospective only", "Mean correct picks out of three. Grid publication time is unknown.",
                  ["direct", "grid_5", "boost", "form"], "correct")
    yield compare("Grid sensitivity · retrospective only", "Log loss. Smaller smoothing strengths are development only.",
                  [n for n in scores if n.startswith("grid_")], "log_loss")
    for metric, name in [("log_loss", "Log loss"), ("brier", "Brier score")]:
        yield compare(name, "Lower is better. Amber marks a different information set.",
                      [*basic, *ML, "logistic_raw_field", "grid_5"], metric)
    for family in ML:
        variants = ["", "_platt", "_temperature", "_raw_field", "_platt_field", "_temperature_field"]
        keys = ["Raw", "Platt", "Temperature", "Raw + field", "Platt + field", "Temperature + field"]
        yield bars(label(family)+" · probability transforms", "Mean log loss. Expand the table to compare small differences.",
                   [(key, scores[family+suffix]["log_loss"]) for key, suffix in zip(keys, variants)])
    yield intervals(report)
    yield diagrams(scores, "logistic")
    yield timeline(rows, "mass", ["logistic", "logistic_raw_field"],
                   "Expected podiums per race", "Logistic before and after the offset. Uncertain or short rosters stay unchanged.")
    yield timeline(rows, "log_loss", [*ML, "grid_5"], "Race-by-race log loss",
                   "Hover over any point for the GP and loss. Amber is retrospective only.")
    for group in ["any_missing", "first_after_team_change"]:
        g = report["groups"][group]
        yield bars(label(group), f"Within-group race loss · {g['entries']} entries · {g['events']} GPs · {g['positives']} podiums",
                   [(label(m), g["scores"][m]["log_loss"]) for m in [*ML, "logistic_raw_field", "grid_5"]])


def main():
    dev, dr, frozen = read("development")
    val, vr, other = read("validation")
    if frozen != other or ml.json_bytes(json.loads(frozen)["conditions"]) != ml.json_bytes(conditions()):
        raise ValueError("Mismatched research freeze")
    html = f"""<!doctype html><html lang=en><meta charset=utf-8>
    <meta name=viewport content="width=device-width,initial-scale=1"><title>PodiumPredict · Calibration</title>
    <style>{STYLE}</style><header><div><small>PODIUMPREDICT / OFFLINE RESEARCH / V0.7.4</small>
    <h1>Who takes the three places?</h1>
    <p>Logistic estimates the strongest historical probabilities in 2025. XGBoost leads historical picks.
    The recorded grid leads both comparisons, with a different information set.</p>
    <a href="#validation">2025 validation</a><a href="#development">2023–24 development</a>
    </div></header><main><aside><b>Recorded grid is diagnostic only.</b> Final result records cannot establish
    what was published 60 minutes before the scheduled start. No 2026 scores.</aside>"""
    seasons = {**dev["seasons"], **val["seasons"]}
    html += "<section>"
    for metric, title in [("log_loss", "Season stability · log loss"), ("correct", "Season stability · correct picks")]:
        html += chart(title, "Outer development forecasts in 2023–24. Settings frozen for 2025.",
                      {n: [(i/2, r["scores"][n][metric], y) for i,(y,r) in enumerate(seasons.items())]
                       for n in [*ML, "grid_5"]}, "Season", [(i/2,y) for i,y in enumerate(seasons)],
                      (0, .36 if metric == "log_loss" else 3))
    html += "</section>"
    for key, title, report, rows in [("validation","2025 · previously examined validation",val,vr),
                                     ("development","2023–24 · nested development",dev,dr)]:
        html += (f"<h2 id={key}>{title}</h2><p>{report['events']} Grands Prix · {report['entries']} entries · "
                 f"{report['positives']} podiums</p><section>" + "".join(panels(report, rows)) + "</section>")
        measures = ["log_loss","brier","skill","correct","precision_at_3","perfect","average_precision","auc",
                    "ece","intercept","slope","mean_mass","top3_share","extreme","extreme_errors"]
        html += "<h3>Full scorecard</h3>" + table(["Model", *measures],
                [[n, *(s.get(k) for k in measures)] for n,s in report["scores"].items()])
        html += "<h3>Robustness · mean log loss</h3>" + table(["Slice","GPs","Entries","Podiums",*ML,"grid_5"],
                [[n,g["events"],g["entries"],g["positives"],
                  *(g["scores"].get(m,{}).get("log_loss") for m in [*ML,"grid_5"])]
                 for n,g in report["groups"].items()])
    folder = OUTPUT / "gallery"
    folder.mkdir(exist_ok=True)
    (folder/"index.html").write_text(html+"</main></html>", encoding="utf8")
    print(folder/"index.html")


if __name__ == "__main__":
    main()
