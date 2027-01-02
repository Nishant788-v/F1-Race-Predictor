"""SVG review panels with a numeric equivalent for every chart."""

from html import escape

from baseline_charts import MUTED, Sheet

TEAL, PURPLE, BLUE, AMBER = "#007776", "#674ca5", "#3763a3", "#b75011"
ML = ["logistic", "forest", "boost"]
LABELS = dict(logistic="Logistic", forest="Forest", boost="XGBoost", form="Recent form",
              grid_5="Recorded grid", direct="Grid order", grid_clean="Grid sensitivity",
              driver_5="Driver history", constructor_5="Constructor", equal="Equal field",
              logistic_raw_field="Logistic + field", logistic_platt="Logistic + Platt",
              logistic_temperature="Logistic + temp")


def label(name):
    return LABELS.get(name, name.replace("_", " ").title())


def table(headers, rows):
    def cell(x):
        if x is None:
            return "—"
        return f"{x:.6f}" if isinstance(x, float) else escape(str(x))
    body = "".join("<tr>" + "".join(f"<td>{cell(x)}</td>" for x in row) + "</tr>" for row in rows)
    titles = "".join(f"<th>{escape(h)}</th>" for h in headers)
    return (f"<details><summary>View values</summary><div class=scroll><table><thead><tr>{titles}"
            f"</tr></thead><tbody>{body}</tbody></table></div></details>")


def panel(sheet, headers, rows):
    return "<article><div class=scroll>" + sheet.raw().decode() + "</div>" + table(headers, rows) + "</article>"


def bars(title, note, data, maximum=None):
    s = Sheet(title, note)
    limit = maximum or max(v for _, v in data)
    for i, (name, value) in enumerate(data):
        y = 112 + i * 300 / len(data)
        color = AMBER if "grid" in name.lower() else TEAL
        s.text(32, y + 18, name, 16)
        s.rect(244, y, 426, 24, "#eef2f7")
        s.rect(244, y, 426 * value / limit, 24, color)
        s.text(695, y + 18, f"{value:.5f}", 16, weight=700)
    s.text(32, 432, f"Common scale from zero to {limit:.4f}", color=MUTED)
    return panel(s, ["Series", "Value"], data)


def chart(title, note, datasets, x_label, ticks, bounds, diagonal=False):
    """Each point contains x in [0,1], y in native units and a tooltip."""
    s = Sheet(title, note)
    lo, hi = bounds
    for i in range(6):
        y = 380 - i * 48
        s.line(86, y, 770, y)
        s.text(76, y + 5, f"{lo + (hi-lo)*i/5:.2f}", anchor="end")
    for x, tick in ticks:
        s.text(86 + 684*x, 404, tick, anchor="middle")
    s.text(428, 433, x_label, 15, anchor="middle", color=MUTED)
    if diagonal:
        s.line(86, 380, 770, 140, MUTED, 1, "6 5")
    rows = []
    for i, (name, points) in enumerate(datasets.items()):
        color = AMBER if "grid" in name else [TEAL, PURPLE, BLUE, AMBER][i]
        s.rect(40 + 197*i, 98, 12, 12, color)
        s.text(58 + 197*i, 109, label(name), 15, color=color, weight=700)
        previous = None
        for x, value, hint in points:
            xp, yp = 86 + x * 684, 380 - (value-lo)/(hi-lo)*240
            if previous and not diagonal:
                s.line(*previous, xp, yp, color, 2)
            s.point(xp, yp, 5 if diagonal else 4, color, f"{label(name)} · {hint} · {value:.5f}")
            previous = xp, yp
            rows.append([label(name), hint, value])
    return panel(s, ["Series", x_label, "Value"], rows)


def intervals(report):
    s = Sheet("Paired log-loss differences", "Method minus raw Logistic. Thin line uses four-GP blocks. Thick line uses individual GPs.")
    models = ["logistic_raw_field", "logistic_platt", "logistic_temperature", "boost", "forest", "grid_5"]
    data = [c for c in report["intervals"] if c["metric"] == "log_loss"
            and c["reference"] == "logistic" and c["model"] in models]
    lower, upper = min(c["low"] for c in data), max(c["high"] for c in data)
    def x(value):
        return 236 + (value-lower)/(upper-lower)*520
    s.line(x(0), 96, x(0), 390, MUTED, 1, "4 4")
    for c in data:
        y = 120 + 48*models.index(c["model"])
        color = AMBER if c["model"] == "grid_5" else TEAL
        if c["block"] == 1:
            s.text(32, y+6, label(c["model"]), 16)
        else:
            y += 10
        s.line(x(c["low"]), y, x(c["high"]), y, color, 4 if c["block"] == 1 else 1.5)
        s.point(x(c["difference"]), y, 5, color, f"{c['difference']:+.6f} [{c['low']:+.6f}, {c['high']:+.6f}]")
    for n in (lower, 0, upper):
        s.text(x(n), 416, f"{n:+.4f}", anchor="middle")
    return panel(s, ["Method", "Block", "Difference", "2.5%", "97.5%"],
                 [[label(c["model"]), c["block"], c["difference"], c["low"], c["high"]] for c in data])
