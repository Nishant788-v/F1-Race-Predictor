"""Render local SVG review sheets from verified development and validation ledgers."""

import csv
import io
import json
from html import escape

from analysis_common import publish_reports
from evaluate_baselines import OUTPUT
from podium.features.common import digest

INK, LIGHT, MUTED = "#162942", "#dbe2e8", "#526580"
COLORS = ["#77869b", "#006e7c", "#cf501d", "#5c43ad"]
LABELS = ["Equal field", "Driver history", "Constructor", "Recent form"]


def load(folder):
    log = json.loads((folder / "experiment.json").read_bytes())
    files = {}
    for name, expected in log["sha256"].items():
        raw = (folder / name).read_bytes()
        if digest(raw) != expected:
            raise ValueError(f"Changed experiment artifact {name}")
        files[name] = raw
    report = json.loads(files["metrics.json"])
    rows = list(csv.DictReader(io.StringIO(files["per_race.csv"].decode())))
    if any(int(r["event"][:4]) > 2025 for r in rows):
        raise ValueError("Locked event")
    return report, rows, files["frozen.json"]


class Sheet:
    def __init__(self, title, subtitle):
        self.title = title
        self.parts = [
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 820 450" width="820" height="450">',
            f'<title>{escape(title)}</title><desc>{escape(subtitle)}</desc>',
            '<rect width="820" height="450" fill="white"/>',
            '<g font-family="Arial, sans-serif">',
        ]
        self.text(32, 45, title, 25, weight=700)
        self.text(32, 73, subtitle, 16, color=MUTED)

    def text(self, x, y, value, size=14, anchor="start", color=INK, weight=400):
        self.parts.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" '
                          f'font-weight="{weight}" text-anchor="{anchor}">{escape(str(value))}</text>')

    def rect(self, x, y, w, h, color):
        self.parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{color}"/>')

    def line(self, x1, y1, x2, y2, color=LIGHT, width=1, dash=""):
        self.parts.append(f'<path d="M{x1} {y1} L{x2} {y2}" fill="none" stroke="{color}" '
                          f'stroke-width="{width}" stroke-dasharray="{dash or "none"}"/>')

    def point(self, x, y, radius, color, hint):
        self.parts.append(f'<circle cx="{x}" cy="{y}" r="{radius}" fill="{color}" stroke="white">'
                          f'<title>{escape(hint)}</title></circle>')

    def legend(self):
        for i, x in enumerate((80, 270, 480)):
            self.rect(x, 97, 13, 13, COLORS[i])
            self.text(x + 21, 110, LABELS[i], 15)

    def raw(self):
        return "".join([*self.parts, "</g></svg>"]).encode("utf8")


def bars(dev, val, field, title, subtitle, maximum):
    s = Sheet(title, subtitle)
    models = dev["selected"] if field == "correct" else dev["selected"][:-1]
    for i, (x, label, report) in enumerate(((182, "2023–24   /   46 GPs", dev),
                                            (495, "2025   /   24 GPs", val))):
        s.text(x, 118, label, 16, weight=700)
        for j, model in enumerate(models):
            value = report["scores"][model][field]
            y = 150 + j * (68 if len(models) == 4 else 85)
            if i == 0:
                s.text(32, y + 21, LABELS[j], 17)
            s.rect(x, y, 210, 29, "#edf1f5")
            s.rect(x, y, 210 * value / maximum, 29, COLORS[j])
            s.text(x + 220, y + 21, f"{value:.4f}", 16, weight=700)
    s.text(32, 428, f"Common scale   0 – {maximum:g}", color=MUTED)
    return s.raw()


def reliability(report, label):
    s = Sheet("Reliability  /  " + label, "Observed podium rate versus forecast. Larger dots represent more entries.")
    s.legend()
    for i in range(6):
        x, y = 75 + 92 * i, 385 - 50 * i
        s.line(x, 135, x, 385)
        s.line(75, y, 535, y)
        s.text(x, 405, f"{i * 20}%", anchor="middle")
        s.text(64, y + 5, f"{i * 20}%", anchor="end")
    s.line(75, 385, 535, 135, MUTED, 1.6, "6 5")
    s.text(305, 432, "Mean forecast", 15, "middle")
    s.text(575, 158, "Calibration", 16, weight=700)
    s.text(575, 184, "Intercept  /  slope", color=MUTED)
    for j, model in enumerate(report["selected"][:-1]):
        info = report["scores"][model]
        s.text(575, 218 + j * 56, LABELS[j], 15, color=COLORS[j], weight=700)
        s.text(575, 239 + j * 56, f'{info["intercept"]:+.3f}  /  {info["slope"]:.3f}', 16)
        for b in info["reliability"]:
            s.point(75 + 460 * b["predicted"], 385 - 250 * b["observed"],
                    3 + .32 * b["n"] ** .5, COLORS[j],
                    f'{LABELS[j]} · {b["predicted"]:.1%} predicted · {b["observed"]:.1%} observed · n={b["n"]}')
    s.text(575, 397, "Dashed line = ideal", color=MUTED)
    s.text(575, 418, "10-point probability bins", color=MUTED)
    return s.raw()


def distribution(report, label):
    s = Sheet("Forecast distribution  /  " + label, "Share of entrants in each probability band. The final band includes 100%.")
    s.legend()
    for i in range(6):
        y = 380 - 48 * i
        s.line(70, y, 780, y)
        s.text(60, y + 5, f"{i * 20}%", anchor="end")
    for i in range(10):
        s.text(105 + 71 * i, 408, f"{i * 10}–{(i + 1) * 10}", 13, "middle")
    for j, model in enumerate(report["selected"][:-1]):
        for b in report["scores"][model]["reliability"]:
            height = b["n"] / report["entries"] * 240
            x = 76 + 71 * round(b["lower"] * 10) + 20 * j
            s.rect(x, 380 - height, 18, height, COLORS[j])
    s.text(425, 435, "Predicted probability (%)", 15, "middle")
    return s.raw()


def trajectory(report, rows, label):
    s = Sheet("Race log loss  /  " + label, "One point per Grand Prix in calendar order. Lower is better.")
    s.legend()
    for i in range(5):
        y = 380 - i * 60
        s.line(65, y, 782, y)
        s.text(54, y + 5, f"{i * .2:.1f}", anchor="end")
    for j, model in enumerate(report["selected"][:-1]):
        series = [r for r in rows if r["model"] == model]
        prev = None
        for i, row in enumerate(series):
            value = float(row["log_loss"])
            if not 0 <= value <= .8:
                raise ValueError("Adjust race log loss axis")
            x, y = 70 + 710 * i / (len(series) - 1), 380 - 300 * value
            if prev:
                s.line(*prev, x, y, COLORS[j], 1.8)
            s.point(x, y, 3, COLORS[j], f'{row["event"]} · {LABELS[j]} · {value:.4f}')
            prev = x, y
            if j == 0 and int(row["event"][-2:]) in (1, 6, 12, 18, 24):
                s.text(x, 408, row["event"], 13, "middle")
    return s.raw()


def seasons(dev, val):
    s = Sheet("Seasons  /  log loss", "The two development years are shown separately from frozen validation.")
    s.legend()
    for i, year in enumerate(("2023", "2024", "2025")):
        x = 76 + 244 * i
        for j, model in enumerate(dev["selected"][:-1]):
            report = val if year == "2025" else dev["sensitivity"][year]
            v = report["scores"][model]["log_loss"]
            s.rect(x + 62 * j, 372 - 520 * v, 49, 520 * v, COLORS[j])
            s.text(x + 62 * j + 24, 362 - 520 * v, f"{v:.3f}", 14, "middle")
        s.text(x + 86, 403, f'{year}   /   {report["events"]} GPs', 16, "middle", weight=700)
    s.line(538, 137, 538, 411, MUTED, 1, "4 4")
    return s.raw()


def uncertainty(dev, val):
    s = Sheet("Paired log-loss differences", "Model minus reference. Bars show 95% whole-GP bootstrap intervals. Negative favours the model.")

    def x(v):
        return 295 + (v + .18) * 1520

    for t in [-.15, -.10, -.05, 0, .05]:
        s.line(x(t), 116, x(t), 390, INK if t == 0 else LIGHT)
        s.text(x(t), 414, f"{t:+.2f}", anchor="middle")
    for i, report in enumerate((dev, val)):
        pairs = [c for c in report["sensitivity"]["paired_intervals"] if c["metric"] == "log_loss"]
        for j, c in enumerate(pairs):
            y = 139 + 141 * i + 40 * j
            label = ["Driver − equal", "Constructor − equal", "Constructor − driver"][j]
            s.text(29, y + 5, ["Dev", "2025"][i], 14, color=MUTED)
            s.text(84, y + 5, label, 15)
            color = COLORS[1 if j == 0 else 2]
            s.line(x(c["low"]), y, x(c["high"]), y, color, 3)
            s.point(x(c["difference"]), y, 6, color, label)
            s.text(788, y + 5, f'{c["difference"]:+.4f}', 15, "end", weight=700)
    return s.raw()


def gallery(root=OUTPUT):
    dev, dev_rows, freeze = load(root / "development")
    val, val_rows, validated = load(root / "validation")
    if freeze != validated or dev["selected"] != val["selected"]:
        raise ValueError("Inconsistent development and validation settings")
    files = {
        "log-loss": bars(dev, val, "log_loss", "Binary log loss", "Race averages in natural log units. Lower is better.", .5),
        "brier": bars(dev, val, "brier", "Brier score", "Mean squared probability error per GP. Lower is better.", .15),
        "seasons": seasons(dev, val), "intervals": uncertainty(dev, val),
        "top-three": bars(dev, val, "correct", "Correct podium selections", "Expected hits among three picks, averaging fairly over ties.", 3),
    }
    for key, label, data, rows in (("validation", "2025", val, val_rows), ("development", "2023–24", dev, dev_rows)):
        files["reliability-" + key] = reliability(data, label)
        files["distribution-" + key] = distribution(data, label)
        files["races-" + key] = trajectory(data, rows, label)
    order = ["log-loss", "brier", "top-three", "intervals", "seasons"]
    order += [name + "-" + phase for name in ("reliability", "distribution", "races")
              for phase in ("development", "validation")]
    cards = "".join(f'<figure id="{k}"><a href="{k}.svg">{files[k].decode()}</a></figure>' for k in order)
    page = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>PodiumPredict · Benchmark review</title>
<style>
body{margin:0;color:#162942;background:#edf1f5;font:16px/1.5 Arial,sans-serif}
header{color:white;background:#142741;border-top:5px solid #ed653a;padding:32px 5%}
small{letter-spacing:.15em;color:#add9dd;font-weight:bold}h1{font-size:clamp(30px,4vw,52px);margin:8px 0;letter-spacing:-.035em}
p{max-width:870px;margin:6px 0}main{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,620px),1fr));gap:20px;padding:24px 4%;max-width:1740px;margin:auto}
figure{margin:0;border:1px solid #d6dee8;background:white;overflow:auto}
svg{width:100%;height:auto;display:block;min-width:580px}a:focus-visible{outline:3px solid #cf501d;display:block}
footer{padding:8px 5% 40px;color:#526580}a{color:inherit}
</style><header><small>PODIUMPREDICT &nbsp; / &nbsp; V0.7.2 &nbsp; / &nbsp; LOCAL REVIEW</small>
<h1>Pre-race podium benchmarks</h1><p>46 development races · 24 validation races · Retrospective roster proxy</p>
<p>Driver history leads on probability loss. Recent form has the most top-three hits on average.
Its lead over driver history remains uncertain.</p></header>
<main>""" + cards + """</main><footer>Open any plot for a full-size SVG. Hover over race or reliability points for details.
Raw probabilities are unnormalized. Recent form supplies rankings only. Small bins are noisy.</footer></html>"""
    publish_reports(root / "gallery", {"index.html": page.encode(), **{k + ".svg": v for k, v in files.items()}})


if __name__ == "__main__":
    gallery()
    print(OUTPUT / "gallery/index.html")
