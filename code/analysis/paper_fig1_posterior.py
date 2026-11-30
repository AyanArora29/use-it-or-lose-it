"""Figure 2: (a) posterior probability that the call was wrong given the perceived margin, by side (perception_pm_2026.npz);
(b) the prior: distribution of true margins on eligible pitches by side (opps_2026.parquet, position-player pitches excluded)."""
import sys, numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
D = sys.argv[1]; out = sys.argv[2]
names = {f.name for f in font_manager.fontManager.ttflist}
fam = next((f for f in ("Liberation Sans", "Arimo", "Helvetica", "Arial", "DejaVu Sans") if f in names), "DejaVu Sans")
plt.rcParams.update({"font.family": fam, "font.size": 10, "axes.titlesize": 11, "axes.labelsize": 10, "xtick.labelsize": 9.5, "ytick.labelsize": 9.5,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#8a8f98", "xtick.color": "#4a4f57", "ytick.color": "#4a4f57",
                     "axes.labelcolor": "#2b2f36", "text.color": "#2b2f36", "axes.grid": True, "grid.color": "#e3e6ea", "grid.linewidth": 0.8, "axes.axisbelow": True})
BLUE, ORANGE, GRAY = "#2b7bd6", "#e8692a", "#6f7680"
z = np.load(f"{D}/perception_pm_2026.npz")
o = pd.read_parquet(f"{D}/opps_2026.parquet", columns=["orig", "x_margin", "pos_pitcher"]); o = o[o["pos_pitcher"] == 0]
side = np.where(o["orig"] == "S", "bat", "fld")

fig, (a, b) = plt.subplots(1, 2, figsize=(6.5, 2.55), dpi=300, gridspec_kw={"wspace": 0.32})
# (a) posterior
for s, lab, col, ls in (("bat", "Batters, 3.04 in noise", BLUE, "-"), ("fld", "Fielding side, 1.88 in", ORANGE, "--")):
    g, p = z[f"grid_{s}"], z[f"p_{s}"]; m = (g >= -4) & (g <= 8)
    a.plot(g[m], 100 * p[m], color=col, lw=2.0, ls=ls, label=lab)
for s, col, dy in (("bat", BLUE, -9), ("fld", ORANGE, 7)):
    v = 100 * float(np.interp(1.0, z[f"grid_{s}"], z[f"p_{s}"]))
    a.plot([1.0], [v], "o", color=col, ms=5, mec="white", mew=1.2)
    a.annotate(f"{v:.0f}%", (1.0, v), xytext=(8, dy), textcoords="offset points", fontsize=9, color="#2b2f36")
a.axvline(0, color="#b7bcc4", lw=0.8, ls=":")
a.set_xlim(-4, 8); a.set_ylim(0, 100); a.set_yticks([0, 25, 50, 75, 100])
a.set_xlabel("Perceived margin, inches"); a.set_ylabel("Probability the call was wrong, %")
a.set_title("(a) Posterior: odds the call was wrong", loc="left")
a.legend(loc="upper left", frameon=False, fontsize=9, handlelength=2.2, borderaxespad=0.2)
# (b) prior
edges = np.arange(-8, 6.01, 0.5)
for s, lab, col, ls in (("bat", "Called strikes (batters)", BLUE, "-"), ("fld", "Called balls (fielding side)", ORANGE, "--")):
    x = o.loc[side == s, "x_margin"].values; h, _ = np.histogram(x, bins=edges); d = h / len(x) / 0.5
    c = 0.5 * (edges[:-1] + edges[1:]); b.plot(c, 100 * d, color=col, lw=2.0, ls=ls, label=lab)
b.text(1.3, 10.6, "Wrong calls:\n11.2% of called strikes\n4.6% of called balls", fontsize=8.5, color="#2b2f36", va="top")
b.axvspan(0, 6, color="#f1f3f5", zorder=0); b.axvline(0, color="#b7bcc4", lw=0.8, ls=":")
b.set_xlim(-8, 6); b.set_ylim(0, 16); b.set_yticks([0, 4, 8, 12, 16])
b.set_xlabel("True margin, inches"); b.set_ylabel("Share of opportunities, % per inch")
b.set_title("(b) Prior: true margins of called pitches", loc="left")
b.legend(loc="upper right", frameon=False, fontsize=9, handlelength=2.2, borderaxespad=0.2)
fig.savefig(out, dpi=300, bbox_inches="tight", facecolor="white", metadata={"Software": None})
print("saved", out, fam)
