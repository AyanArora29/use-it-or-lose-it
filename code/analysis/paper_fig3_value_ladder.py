"""Figure: the value of challenge policies and of sharper perception, win-probability points per team-game, full 2026 season.

Usage: python paper_fig3_value_ladder.py <tier1_results_2026.json> <appendix_d_rows.csv> <out.png>

Values are read from the published headline file (observed, more-likely-than-not, card, benchmark, oracle) and from the frozen
robustness rows behind the perception-scale table (batters at the fielding-side scale; 1.0 inch; 0.5 inch). Nothing is recomputed here.

The canvas is fixed at 2224 by 843 pixels (300 dpi), the size of the image this script produced before its labels were
moved, so the figure takes the same space on the page. The script stops if a label touches a guide line, a bar or another label.
"""
import json
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib import font_manager

res_path, rows_path, out = sys.argv[1], sys.argv[2], sys.argv[3]
r = json.load(open(res_path))
d = pd.read_csv(rows_path).set_index("source_variant")["opt_pp"]

names = {f.name for f in font_manager.fontManager.ttflist}
fam = next((f for f in ("Liberation Sans", "Arimo", "Helvetica", "Arial", "DejaVu Sans") if f in names), "DejaVu Sans")
plt.rcParams.update({"font.family": fam, "font.size": 10, "axes.labelsize": 10, "xtick.labelsize": 9.5, "ytick.labelsize": 9.5,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False, "axes.edgecolor": "#8a8f98",
                     "xtick.color": "#4a4f57", "ytick.color": "#2b2f36", "axes.labelcolor": "#2b2f36", "text.color": "#2b2f36",
                     "axes.grid": True, "grid.color": "#e3e6ea", "grid.linewidth": 0.8, "axes.axisbelow": True})
BLUE, ORANGE, DARK, LIGHT = "#2b7bd6", "#e8692a", "#3a3f47", "#aeb4bc"
PXW, PXH, DPI = 2224, 843, 300

g = lambda k: 100 * r[k]["gain"]
bars = [
    ("Challenge when more likely than not", g("naive50"), BLUE),
    ("Teams, observed", g("observed_realized"), DARK),
    ("Card, 48 thresholds, model's stakes", g("card"), BLUE),
    ("Benchmark, rule (1)", g("optimal"), BLUE),
    ("Batters see as well as fielders", float(d["counterfactual: batters perceive at catcher-level σ"]), ORANGE),
    ("One-inch noise, both sides", float(d["counterfactual: σ = 1.0 in both sides"]), ORANGE),
    ("Half-inch noise, both sides", float(d["counterfactual: σ = 0.5 in both sides"]), ORANGE),
    ("Oracle, every correctable call", g("oracle"), LIGHT),
]
obs, bench, orc = g("observed_realized"), g("optimal"), g("oracle")

fig = plt.figure(figsize=((PXW + 0.5) / DPI, (PXH + 0.5) / DPI), dpi=DPI)
# the plot rectangle, in pixels from the left and bottom edges, is that of the earlier image
ax = fig.add_axes([682.7 / PXW, 152.1 / PXH, 1511.3 / PXW, 658.3 / PXH])
ys = list(range(len(bars)))[::-1]
white = dict(boxstyle="square,pad=0.08", fc="white", ec="none")
rects, vals = [], []
for y, (lab, v, col) in zip(ys, bars):
    rects += list(ax.barh(y, v, height=0.66, color=col, zorder=3))
    # white behind each value, so that a guide line or grid line stops at the number instead of running through it
    vals.append(ax.text(v + 0.05, y, f"{v:.2f}", va="center", ha="left", fontsize=9, bbox=white, zorder=4))
ax.set_yticks(ys)
ax.set_yticklabels([b[0] for b in bars])
ax.tick_params(axis="y", length=0)
ax.set_xlim(0, 7.3)
ax.set_ylim(-0.6, len(bars) + 0.55)
ax.set_xlabel("Value of corrected calls, win-probability points per team-game")
ax.xaxis.grid(True)
ax.yaxis.grid(False)

# the two gaps, drawn above the bars
ytop = len(bars) - 0.05
# gaps are differences of the two-decimal values printed on the bars, so the labels agree with the bars and the text
# the second gap runs to the oracle: it is a ceiling under perfect information, not a gain that sharper eyes would deliver
gap_alloc = round(bench, 2) - round(obs, 2)
gap_eyes = round(orc, 2) - round(bench, 2)
gaps = []
for x0, x1, lab, col in ((obs, bench, f"allocation gap, {gap_alloc:.2f}", BLUE), (bench, orc, f"perfect-information ceiling, {gap_eyes:.2f}", ORANGE)):
    ax.annotate("", xy=(x1, ytop), xytext=(x0, ytop), arrowprops=dict(arrowstyle="<->", color=col, lw=1.3, shrinkA=0, shrinkB=0))
    xt = x0 - 0.08 if x1 - x0 < 1 else 0.5 * (x0 + x1)
    gaps.append(ax.text(xt, ytop + 0.12 if x1 - x0 >= 1 else ytop, lab, ha="right" if x1 - x0 < 1 else "center", va="bottom" if x1 - x0 >= 1 else "center", fontsize=9, color=col))
guides = (obs, bench, orc)
for x in guides:
    ax.plot([x, x], [-0.6, ytop], color="#b7bcc4", lw=0.8, ls=":", zorder=1)

handles = [plt.Rectangle((0, 0), 1, 1, color=BLUE), plt.Rectangle((0, 0), 1, 1, color=ORANGE)]
# the legend sits left of the oracle's guide line, on white, so no line runs through its text
leg = ax.legend(handles, ["Today's decision noise", "Sharper perception"], loc="center right", bbox_to_anchor=((orc - 0.22) / 7.3, 0.70),
                frameon=True, facecolor="white", edgecolor="none", framealpha=1.0, fontsize=9, handlelength=1.2, borderaxespad=0.0, borderpad=0.3)

# no label may touch a guide line, a bar, another label or the edge of the canvas
fig.canvas.draw(); rend = fig.canvas.get_renderer()
texts = vals + gaps + list(leg.get_texts()) + [t for t in ax.get_yticklabels()] + [ax.xaxis.label]
boxes = [(t.get_text(), t.get_window_extent(rend)) for t in texts]
PAD = 8.0  # pixels at 300 dpi, about two points
bad = []
for name, bb in boxes:
    if bb.x0 < 2 or bb.y0 < 2 or bb.x1 > PXW - 2 or bb.y1 > PXH - 2:
        bad.append(f"{name}: off the canvas")
    for x in guides:
        gx, gy0 = ax.transData.transform((x, -0.6)); _, gy1 = ax.transData.transform((x, ytop))
        if bb.y1 < gy0 or bb.y0 > gy1:
            continue
        clear = gx < bb.x0 - PAD or gx > bb.x1 + PAD
        covered = bb.x0 + PAD < gx < bb.x1 - PAD and name in [v.get_text() for v in vals]
        if not (clear or covered):
            bad.append(f"{name}: touches the guide line at {x:.2f}")
    for rc in rects:
        e = rc.get_window_extent(rend)
        if bb.x0 < e.x1 + PAD and e.x0 < bb.x1 + PAD and bb.y0 < e.y1 and e.y0 < bb.y1 and name not in [b[0] for b in bars]:
            bad.append(f"{name}: touches a bar")
for i in range(len(boxes)):
    for j in range(i + 1, len(boxes)):
        p, q = boxes[i][1], boxes[j][1]
        if p.x0 < q.x1 + PAD and q.x0 < p.x1 + PAD and p.y0 < q.y1 and q.y0 < p.y1:
            bad.append(f"{boxes[i][0]} / {boxes[j][0]}: labels touch")
lb = leg.get_window_extent(rend)
for x in guides:
    gx, _ = ax.transData.transform((x, 0))
    if lb.x0 - PAD < gx < lb.x1 + PAD:
        bad.append(f"legend: touches the guide line at {x:.2f}")
fig.savefig(out, dpi=DPI, facecolor="white", metadata={"Software": None})
print("saved", out, fam, fig.canvas.get_width_height(), [(b[0], round(b[1], 3)) for b in bars])
if bad or fig.canvas.get_width_height() != (PXW, PXH):
    sys.exit("layout check failed (the image is saved; with another font the labels can collide): " + "; ".join(bad))
print("layout check passed:", len(boxes), "labels,", len(guides), "guide lines,", len(rects), "bars")
