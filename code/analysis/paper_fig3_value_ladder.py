"""Figure 3: the value of challenge policies and of sharper perception, win-probability points per team-game, full 2026 season.

Usage: python make_fig3.py <tier1_results_2026.json> <appendix_d_rows.csv> <out.png>

Values are read from the published headline file (observed, more-likely-than-not, card, benchmark, oracle) and from the frozen
robustness rows behind Table D1 (batters at the fielding-side scale; 1.0 inch; 0.5 inch). Nothing is recomputed here.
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

fig, ax = plt.subplots(figsize=(6.5, 2.85), dpi=300)
ys = list(range(len(bars)))[::-1]
for y, (lab, v, col) in zip(ys, bars):
    ax.barh(y, v, height=0.66, color=col, zorder=3)
    ax.text(v + 0.07, y, f"{v:.2f}", va="center", ha="left", fontsize=9.5)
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
gap_alloc = round(bench, 2) - round(obs, 2)
gap_eyes = round(orc, 2) - round(bench, 2)
for x0, x1, lab, col in ((obs, bench, f"allocation gap, {gap_alloc:.2f}", BLUE), (bench, orc, f"better eyes, {gap_eyes:.2f}", ORANGE)):
    ax.annotate("", xy=(x1, ytop), xytext=(x0, ytop), arrowprops=dict(arrowstyle="<->", color=col, lw=1.3, shrinkA=0, shrinkB=0))
    xt = x0 - 0.08 if x1 - x0 < 1 else 0.5 * (x0 + x1)
    ax.text(xt, ytop + 0.12 if x1 - x0 >= 1 else ytop, lab, ha="right" if x1 - x0 < 1 else "center", va="bottom" if x1 - x0 >= 1 else "center", fontsize=9, color=col)
for x in (obs, bench, orc):
    ax.plot([x, x], [-0.6, ytop], color="#b7bcc4", lw=0.8, ls=":", zorder=1)

handles = [plt.Rectangle((0, 0), 1, 1, color=BLUE), plt.Rectangle((0, 0), 1, 1, color=ORANGE)]
ax.legend(handles, ["Today's decision noise", "Sharper perception"], loc="center right", bbox_to_anchor=(1.0, 0.70), frameon=False, fontsize=9, handlelength=1.2, borderaxespad=0.3)
fig.savefig(out, dpi=300, bbox_inches="tight", facecolor="white", metadata={"Software": None})
print("saved", out, fam, [(b[0], round(b[1], 3)) for b in bars])
