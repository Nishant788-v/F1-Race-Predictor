"""Print layouts for the correlation atlas. Matplotlib is needed only for exports."""

import io

import matplotlib as mpl
import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.figure import Figure
from matplotlib.patches import Polygon, Rectangle

import visualize_correlations as v

BG, PANEL, INK, MUTED, LINE = "#101217", "#171b22", "#f6f7fa", "#bac3d0", "#343b47"
RED, BLUE = v.SIGNED[-1], v.SIGNED[0]
LABEL = dict(zip(v.NAMES, v.LABELS))
MONO = "DejaVu Sans Mono"


class Sheet:
    """Top-left layout coordinates in design pixels, exported at double density."""

    def __init__(self, w, h, section, title, subtitle, data, big=False):
        self.w, self.h = w, h
        self.fig = Figure(figsize=(w / 100, h / 100), dpi=100, facecolor=BG)
        FigureCanvasAgg(self.fig)
        self.ax = self.fig.add_axes([0, 0, 1, 1], xlim=(0, w), ylim=(h, 0))
        self.ax.set_axis_off()
        s = 1.32 if big else 1
        for x in [44, 55, 66]:
            self.ax.add_patch(Polygon([(x, 43), (x + 8, 43), (x + 16, 25), (x + 8, 25)],
                                      color=RED, linewidth=0))
        self.text(93, 34, "PODIUM", 15, bold=True, italic=True)
        self.text(166, 34, "PREDICT", 15, RED, bold=True, italic=True)
        self.text(270, 34, "PRE-RACE    /    " + section.upper(), 13, MUTED, mono=True)
        self.text(w - 44, 34, f"{data.records:,} DRIVER RESULTS     /     {len(v.NAMES)} FEATURES",
                  13, MUTED, align="right", mono=True)
        self.rect(44, 59, w - 88, 1, LINE)
        self.text(44, 94, title, 30 * s, bold=True)
        self.text(45, 135, subtitle, 17 * s, MUTED)
        self.rect(44, h - 50, w - 88, 1, LINE)
        self.text(44, h - 25, "PODIUMPREDICT   /   HISTORICAL GRAND PRIX DATA", 13, MUTED, mono=True)
        self.text(w - 44, h - 25, "FEATURE ANALYSIS    /    V0.6.9", 13, MUTED, mono=True, align="right")

    def text(self, x, y, value, size=16, color=INK, align="left", bold=False, mono=False,
             italic=False, rotation=0):
        return self.ax.text(x, y, value, color=color, ha=align, va="center", fontsize=size * .72,
                            fontfamily=MONO if mono else "DejaVu Sans",
                            fontweight="bold" if bold else "normal",
                            fontstyle="italic" if italic else "normal", rotation=rotation,
                            rotation_mode="anchor")

    def rect(self, x, y, w, h, color):
        self.ax.add_patch(Rectangle((x, y), w, h, facecolor=color, linewidth=0))

    def scale(self, x, y, width, palette, ticks, size=14):
        cmap = LinearSegmentedColormap.from_list("legend", palette, N=256)
        self.ax.imshow(np.linspace(0, 1, 512)[None, :], extent=(x, x + width, y + 13, y),
                       aspect="auto", cmap=cmap, interpolation="bilinear", zorder=2)
        for i, tick in enumerate(ticks):
            self.text(x + i * width / (len(ticks) - 1), y + 32, tick, size, MUTED, "center", mono=True)

    def export(self, fmt):
        stream = io.BytesIO()
        self.fig.savefig(stream, format=fmt, dpi=200, facecolor=BG,
                         metadata={"Date": None} if fmt == "svg" else {})
        raw = stream.getvalue()
        if fmt == "svg":
            raw = raw.replace(b"'DejaVu Sans';", b"'DejaVu Sans', Arial, sans-serif;")
            raw = raw.replace(b"'DejaVu Sans Mono';", b"'DejaVu Sans Mono', monospace;")
            return b"\n".join(line.rstrip() for line in raw.splitlines()) + b"\n"
        return raw


def colormap(palette):
    cmap = LinearSegmentedColormap.from_list("correlation", palette, N=1025)
    return cmap.with_extremes(bad=v.MISSING)


def full_matrix(data, method):
    counts = method == "counts"
    values = data.matrices[method]
    title = {"pearson": "PodiumPredict — Pearson Feature Correlation",
             "spearman": "PodiumPredict — Spearman Rank Correlation",
             "counts": "Shared observation coverage"}[method]
    subtitle = ("Only results with both values recorded contribute to a pair. Lighter cells have more observations."
                if counts else "Blue indicates an inverse relationship. Red indicates a positive relationship. Charcoal marks zero.")
    step, left, top = 23, 334, 505
    span = step * len(v.NAMES)
    sheet = Sheet(left + span + 55, top + span + 86, "03   /   coverage" if counts else
                  ("01   /   Pearson" if method == "pearson" else "02   /   Spearman"),
                  title, subtitle, data, big=True)
    if counts:
        palette = v.SEQUENTIAL
        lo = max(data.minimum, int(values.min() // 100 * 100))
        hi = data.records
        if lo >= hi:
            lo = 0
        limits = lo, hi
        values = np.ma.masked_less(values, data.minimum)
        ticks = [f"{round(n):,}" for n in np.linspace(lo, hi, 5)]
        note = f"Below {data.minimum} shared rows"
        caption = "VALID OBSERVATIONS"
    else:
        palette, limits = v.SIGNED, v.LIMITS
        ticks = ["−1", "−0.5", "0", "+0.5", "+1"]
        note = f"Undefined  /  {len(data.undefined)} pairs"
        caption = "SIGNED CORRELATION"
    sheet.text(44, 204, caption, 16, MUTED, mono=True)
    sheet.scale(293, 187, 582, palette, ticks, 17)
    sheet.rect(974, 190, 22, 22, v.MISSING)
    sheet.text(1010, 201, note, 19)
    sheet.text(sheet.w - 55, 201, "5 / 10 = window length     SD = standard deviation", 18,
               MUTED, align="right")
    sheet.text(left - 22, top - 75, "FEATURE", 16, MUTED, "right", mono=True)
    sheet.text(left - 22, top - 48, "By group", 22, align="right", bold=True)
    # Mesh rows follow the downward y-axis. Masked cells have their own non-scale colour.
    x = left + np.arange(len(v.NAMES) + 1) * step
    y = top + np.arange(len(v.NAMES) + 1) * step
    sheet.ax.pcolormesh(x, y, values, cmap=colormap(palette), vmin=limits[0], vmax=limits[1],
                        edgecolors=BG, linewidth=.35, zorder=1)
    for i, label in enumerate(v.LABELS):
        mid = (i + .5) * step
        sheet.text(left - 12, top + mid, label, 16, align="right")
        sheet.text(left + mid, top - 12, label, 16, rotation=90)
    for i, (a, b) in enumerate(zip(v.EDGES, v.EDGES[1:])):
        mid = step * (a + b) / 2
        sheet.text(44, top + mid, v.SHORT[i].upper(), 15, MUTED, "center", True, rotation=90)
        sheet.rect(66, top + a * step + 2, 3, (b - a) * step - 4, RED if i % 2 == 0 else MUTED)
        if a:
            for xx, yy, w, h in [(x[a] - 1, top, 2, span), (left, y[a] - 1, span, 2)]:
                sheet.ax.add_patch(Rectangle((xx, yy), w, h, color="#b5c0ca", lw=0, zorder=3))
    for i, j in np.argwhere(np.ma.getmaskarray(np.ma.masked_invalid(values))):
        sheet.text(x[j] + step / 2, y[i] + step / 2, "×", 20, BG, "center", True)
    return sheet


def group_heatmap(data, method):
    sheet = Sheet(1220, 920, "04   /   group comparison", f"{method.title()}  /  Feature groups",
                  "Mean absolute correlation   ·   Distinct pairs only   ·   Diagonal compares features within each group", data)
    x, y, dx, dy = 312, 226, 108, 65
    cmap = colormap(v.SEQUENTIAL)
    for i, label in enumerate(v.GROUP_LABELS):
        mid = y + (i + .5) * dy
        sheet.text(44, mid, f"{i+1:02}", 14, MUTED, mono=True)
        sheet.text(77, mid, label, 16.5, bold=True)
        sheet.text(x + (i + .5) * dx, y - 25, v.SHORT[i], 15, align="center", bold=True)
        for j, value in enumerate(data.groups[method][i]):
            color = cmap(value)
            luminance = sum(k * ((c + .055) / 1.055) ** 2.4
                            for k, c in zip((.2126, .7152, .0722), color))
            sheet.rect(x + j * dx, y + i * dy, dx - 3, dy - 3, color)
            sheet.text(x + (j + .5) * dx, mid - 1, f"{value:.3f}" if np.isfinite(value) else "—",
                       21, "#ffffff" if luminance < .18 else "#040608", "center", True, True)
    sheet.text(44, 800, "MEAN MAGNITUDE", 15, MUTED, mono=True)
    sheet.scale(278, 787, 580, v.SEQUENTIAL, ["0", "0.25", "0.50", "0.75", "1"])
    sheet.text(1175, 800, "Direction excluded", 16, MUTED, "right")
    return sheet


def rankings(data, direction):
    pairs = v.rank_pairs(data.pairs, direction)
    lo, hi = {"positive": (0, 1), "negative": (-1, 0), "absolute": (-1, 1)}[direction]
    title = {"positive": "Strongest positive correlations", "negative": "Strongest negative correlations",
             "absolute": "Strongest correlations by magnitude"}[direction]
    sheet = Sheet(1390, 289 + len(pairs) * 46, "05   /   pair ranking", title,
                  f"Top {len(pairs)} by Pearson   ·   Bars show signed coefficients. White markers show Spearman for the same pairs.", data)
    x, width = 630, 480

    def pos(r):
        return x + (r - lo) * width / (hi - lo)

    for a, label in [(44, "NO."), (96, "FEATURE A"), (352, "FEATURE B")]:
        sheet.text(a, 189, label, 14, MUTED, mono=True)
    for a, label in [(1210, "PEARSON"), (1346, "SPEARMAN")]:
        sheet.text(a, 189, label, 14, MUTED, align="right", mono=True)
    for i in range(len(pairs)):
        if i % 2 == 0:
            sheet.rect(32, 211 + i * 46, 1326, 46, PANEL)
    for tick in np.linspace(lo, hi, 5):
        sheet.rect(pos(tick), 211, 1, 46 * len(pairs), MUTED if tick == 0 else LINE)
        sheet.text(pos(tick), 189, f"{tick:+.2f}" if tick else "0", 14, MUTED, "center", mono=True)
    for i, pair in enumerate(pairs):
        y = 234 + i * 46
        sheet.text(44, y, f"{i+1:02}", 15, MUTED, mono=True)
        for a, key in [(96, "feature_a"), (352, "feature_b")]:
            sheet.text(a, y, LABEL[pair[key]], 17)
        p, s = float(pair["pearson"]), float(pair["spearman"])
        color = RED if p > 0 else BLUE
        sheet.rect(min(pos(p), pos(0)), y - 8, abs(pos(p) - pos(0)), 16, color)
        sheet.rect(pos(s) - 2.5, y - 13, 5, 26, BG)
        sheet.rect(pos(s) - 1.5, y - 12, 3, 24, INK)
        sheet.text(1210, y, f"{p:+.4f}", 17, color, "right", True, True)
        sheet.text(1346, y, f"{s:+.4f}", 17, INK, "right", mono=True)
    return sheet


def redundancy(data):
    rows = sorted(data.high, key=lambda p: -max(float(p["abs_" + m]) for m in v.METHODS))
    sheet = Sheet(1500, 305 + len(rows) * 52, "06   /   redundancy review",
                  f"{len(rows)} pairs for review", f"Absolute correlation ≥ {data.threshold:.2f} by either method   ·   "
                  "High correlation alone does not justify removing a feature.", data)
    for x, text in [(44, "GROUP  /  FEATURE A"), (424, "GROUP  /  FEATURE B"),
                    (822, "PEARSON"), (1090, "SPEARMAN"), (1402, "VALID")]:
        sheet.text(x, 192, text, 15, MUTED, mono=True)
    for i, pair in enumerate(rows):
        y = 243 + i * 52
        if i % 2 == 0:
            sheet.rect(32, y - 26, 1436, 52, PANEL)
        for x, side in [(44, "a"), (424, "b")]:
            group = list(v.GROUPS).index(pair["group_" + side])
            sheet.text(x, y, v.SHORT[group], 15, MUTED)
            sheet.text(x + 110, y, LABEL[pair["feature_" + side]], 17, bold=True)
        for x, m in [(822, "pearson"), (1090, "spearman")]:
            r = float(pair[m])
            color = RED if r > 0 else BLUE
            sheet.rect(x, y - 1, 142, 2, LINE)
            sheet.rect(x + 71, y - 12, 1, 24, MUTED)
            sheet.rect(x + 71 + min(0, r * 71), y - 6, abs(r * 71), 12, color)
            sheet.text(x + 241, y, f"{r:+.4f}", 18, color, "right", True, True)
        sheet.text(1456, y, f"{int(pair['valid_count']):,}", 17, INK, "right", mono=True)
    return sheet


def render(data, selected):
    """Render to memory so a failed export cannot invalidate an existing set."""
    files = {}

    def export(name, sheet, vector=False):
        files[name + ".png"] = sheet.export("png")
        if vector:
            files[name + ".svg"] = sheet.export("svg")
        sheet.fig.clear()

    with mpl.rc_context({"svg.hashsalt": "PodiumPredict", "svg.fonttype": "none",
                         "font.family": "DejaVu Sans", "font.size": 12}):
        for method in v.METHODS:
            if method in selected:
                export(method + "_heatmap", full_matrix(data, method), True)
            if "groups" in selected:
                export(method + "_group_heatmap", group_heatmap(data, method))
        if "coverage" in selected:
            export("observation_coverage", full_matrix(data, "counts"))
        if "top" in selected:
            for direction in ("positive", "negative", "absolute"):
                export(f"strongest_{direction}_correlations", rankings(data, direction))
        if "redundancy" in selected:
            export("feature_redundancy", redundancy(data))
    return files
