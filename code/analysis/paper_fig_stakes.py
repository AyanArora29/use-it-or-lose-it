"""Figure: challenges by the stakes of the call, observed and benchmark, full 2026 season.

Usage: python paper_fig_stakes.py <paper_exhibits_2026.md> <out.png>

(a) challenges per team-game on low-, mid- and high-stakes calls, observed and benchmark; the number over each pair is
    observed challenges divided by the benchmark's.
(b) the same ratio on low-stakes calls, split into called third strikes, called ball fours and all other calls, with the
    95% intervals of the published table.

Values are read from the table "Challenges by stakes, observed and benchmark" that paper_exhibits_2026.py writes
(results/2026-11-29/paper_exhibits_2026.md). Nothing is recomputed here. Fonts and palette as in paper_fig2_value_use.py.
"""
import re
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

src, out = sys.argv[1], sys.argv[2]

BLUE, GRAY = "#2a78d6", "#7f8790"          # blue = benchmark, gray = observed (as in Figure 2)
INK, INK2, GRID = "#1f2937", "#4b5563", "#e5e7eb"


def read_table(path):
    """Rows of the challenges-by-stakes table: label -> (observed per team-game, benchmark per team-game, ratio, low, high)."""
    rows, on = {}, False
    for ln in open(path, encoding="utf8"):
        if ln.startswith("## "):
            on = ln.startswith("## Challenges by stakes")
            continue
        if not on or not ln.startswith("|") or ln.startswith("|---") or ln.startswith("| Calls"):
            continue
        c = [x.strip() for x in ln.strip().strip("|").split("|")]
        m = re.match(r"([\d.]+) \(([\d.]+)-([\d.]+)\)", c[5])
        rows[c[0]] = (float(c[3]), float(c[4]), float(m.group(1)), float(m.group(2)), float(m.group(3)))
    return rows


r = read_table(src)
plt.rcParams.update({"font.family": "Liberation Sans", "font.size": 8.5, "axes.titlesize": 9, "axes.labelsize": 8.5,
                     "xtick.labelsize": 8.5, "ytick.labelsize": 8.5, "legend.fontsize": 8, "axes.edgecolor": "#9ca3af",
                     "xtick.color": INK2, "ytick.color": INK2, "axes.labelcolor": INK, "text.color": INK})
fig, (a, b) = plt.subplots(1, 2, figsize=(7.0, 1.85), gridspec_kw={"width_ratios": [1, 1.12], "wspace": 0.62})

# (a) challenges per team-game by stakes
keys = ["Low stakes", "Mid stakes", "High stakes"]
obs = [r[k][0] for k in keys]; ben = [r[k][1] for k in keys]; ratio = [r[k][2] for k in keys]
xi = np.arange(len(keys)); w = 0.33; off = 0.215
a.bar(xi - off, obs, w, color=GRAY, label="Observed", zorder=3)
a.bar(xi + off, ben, w, color=BLUE, label="Benchmark", zorder=3)
for i in range(len(keys)):
    a.text(xi[i], max(obs[i], ben[i]) + 0.05, f"{ratio[i]:.2f} times", ha="center", va="bottom", fontsize=8, color=INK)
a.set_xticks(xi); a.set_xticklabels(["Low", "Mid", "High"]); a.set_xlabel("Stakes of the call")
a.set_ylabel("Challenges per team-game"); a.set_ylim(0, 2.05); a.set_yticks([0, 0.5, 1.0, 1.5, 2.0]); a.set_xlim(-0.6, len(keys) - 0.4)
a.legend(loc="lower left", bbox_to_anchor=(-0.02, 1.0), ncol=2, frameon=False, handlelength=1.4, handleheight=1.0,
         columnspacing=1.6, handletextpad=0.6, borderaxespad=0.0)
a.set_title("(a) Challenges used, by stakes", loc="left", pad=18)
for s in ("top", "right"):
    a.spines[s].set_visible(False)
a.grid(axis="y", color=GRID, lw=0.6); a.set_axisbelow(True); a.tick_params(length=2.5, width=0.6)

# (b) low-stakes calls: observed over benchmark, with intervals
rows = [("Called third strikes", "Called third strikes, low stakes (batters)"),
        ("Called ball fours", "Called ball fours, low stakes (fielding side)"),
        ("All other calls", "All other low-stakes calls")]
ys = np.arange(len(rows))[::-1]
for y, (lab, key) in zip(ys, rows):
    v, lo, hi = r[key][2], r[key][3], r[key][4]
    b.barh(y, v, height=0.5, color=GRAY, zorder=3)
    b.plot([lo, hi], [y, y], color=INK, lw=1.0, zorder=4)
    for e in (lo, hi):
        b.plot([e, e], [y - 0.09, y + 0.09], color=INK, lw=1.0, zorder=4)
    b.text(hi + 0.08, y, f"{v:.2f}", va="center", ha="left", fontsize=8, color=INK)
b.plot([1.0, 1.0], [-0.55, len(rows) - 0.52], color=BLUE, lw=1.3, zorder=5)
b.text(1.0, len(rows) - 0.48, "benchmark", ha="center", va="bottom", fontsize=8, color=BLUE)
b.set_yticks(ys); b.set_yticklabels([lab for lab, _ in rows]); b.tick_params(axis="y", length=0)
b.set_xlim(0, 4.1); b.set_xticks([0, 1, 2, 3, 4]); b.set_ylim(-0.55, len(rows) - 0.25)
b.set_xlabel("Observed over benchmark challenges")
b.set_title("(b) Low-stakes calls, by type", loc="left", pad=18)
for s in ("top", "right", "left"):
    b.spines[s].set_visible(False)
b.grid(axis="x", color=GRID, lw=0.6); b.set_axisbelow(True); b.tick_params(axis="x", length=2.5, width=0.6)

fig.subplots_adjust(left=0.085, right=0.985, top=0.84, bottom=0.17)
fig.savefig(out, dpi=300, bbox_inches="tight", pad_inches=0.03, metadata={"Software": None})
plt.close(fig)
print("saved", out, {k: r[k] for k in keys}, {lab: r[key][2:] for lab, key in rows})
