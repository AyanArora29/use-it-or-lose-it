"""Figure 1: (a) posterior probability that the call was wrong given the perceived margin, by side (perception_pm_2026.npz);
(b) the prior: distribution of true margins on eligible pitches by side (opps_2026.parquet, position-player pitches excluded).

Usage: python paper_fig1_posterior.py <data dir> <out.png>

The canvas is fixed at 1857 by 829 pixels (300 dpi), the size of the image this script produced before its labels were
moved, so the figure takes the same space on the page. The script stops if a label touches a curve or another label.
"""
import sys, numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
D = sys.argv[1]; out = sys.argv[2]
names = {f.name for f in font_manager.fontManager.ttflist}
fam = next((f for f in ("Liberation Sans", "Arimo", "Helvetica", "Arial", "DejaVu Sans") if f in names), "DejaVu Sans")
plt.rcParams.update({"font.family": fam, "font.size": 10, "axes.titlesize": 10, "axes.labelsize": 10, "xtick.labelsize": 9.5, "ytick.labelsize": 9.5,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#8a8f98", "xtick.color": "#4a4f57", "ytick.color": "#4a4f57",
                     "axes.labelcolor": "#2b2f36", "text.color": "#2b2f36", "axes.grid": True, "grid.color": "#e3e6ea", "grid.linewidth": 0.8, "axes.axisbelow": True})
BLUE, ORANGE, GRAY = "#2b7bd6", "#e8692a", "#6f7680"
PXW, PXH, DPI = 1857, 829, 300
z = np.load(f"{D}/perception_pm_2026.npz")
o = pd.read_parquet(f"{D}/opps_2026.parquet", columns=["orig", "x_margin", "pos_pitcher"]); o = o[o["pos_pitcher"] == 0]
side = np.where(o["orig"] == "S", "bat", "fld")

fig = plt.figure(figsize=((PXW + 0.5) / DPI, (PXH + 0.5) / DPI), dpi=DPI)
# the two plot rectangles, in pixels from the left and bottom edges, are those of the earlier image
a = fig.add_axes([181.0 / PXW, 152.1 / PXH, 651.4 / PXW, 589.0 / PXH])
b = fig.add_axes([1040.8 / PXW, 152.1 / PXH, 651.4 / PXW, 589.0 / PXH])
curves, labels = [], []
# (a) posterior
for s, lab, col, ls in (("bat", "Batters, 3.04 in noise", BLUE, "-"), ("fld", "Fielding side, 1.88 in", ORANGE, "--")):
    g, p = z[f"grid_{s}"], z[f"p_{s}"]; m = (g >= -4) & (g <= 8)
    curves += a.plot(g[m], 100 * p[m], color=col, lw=2.0, ls=ls, label=lab)
for s, col, off, ha, va in (("bat", BLUE, (8, -9), "left", "baseline"), ("fld", ORANGE, (-6, 4), "right", "bottom")):
    v = 100 * float(np.interp(1.0, z[f"grid_{s}"], z[f"p_{s}"]))
    a.plot([1.0], [v], "o", color=col, ms=5, mec="white", mew=1.2)
    labels.append(a.annotate(f"{v:.0f}%", (1.0, v), xytext=off, textcoords="offset points", fontsize=9, color="#2b2f36", ha=ha, va=va,
                             bbox=dict(boxstyle="square,pad=0.1", fc="white", ec="none"), zorder=4))
a.axvline(0, color="#b7bcc4", lw=0.8, ls=":")
a.set_xlim(-4, 8); a.set_ylim(0, 100); a.set_yticks([0, 25, 50, 75, 100])
a.set_xlabel("Perceived margin, inches"); a.set_ylabel("Probability the call was wrong, %")
ta = a.set_title("(a) Posterior: odds the call was wrong", loc="left")
la = a.legend(loc="upper left", frameon=False, fontsize=8.5, handlelength=1.9, borderaxespad=0.2)
# (b) prior
edges = np.arange(-8, 6.01, 0.5)
for s, lab, col, ls in (("bat", "Called strikes (batters)", BLUE, "-"), ("fld", "Called balls (fielding side)", ORANGE, "--")):
    x = o.loc[side == s, "x_margin"].values; h, _ = np.histogram(x, bins=edges); d = h / len(x) / 0.5
    c = 0.5 * (edges[:-1] + edges[1:]); curves += b.plot(c, 100 * d, color=col, lw=2.0, ls=ls, label=lab)
labels.append(b.text(1.3, 12.6, "Wrong calls:\n11.2% of called strikes\n4.6% of called balls", fontsize=8.5, color="#2b2f36", va="top"))
b.axvspan(0, 6, color="#f1f3f5", zorder=0); b.axvline(0, color="#b7bcc4", lw=0.8, ls=":")
b.set_xlim(-8, 6); b.set_ylim(0, 20); b.set_yticks([0, 5, 10, 15, 20])
b.set_xlabel("True margin, inches"); yb = b.set_ylabel("Share of opportunities, % per inch")
tb = b.set_title("(b) Prior: true margins of called pitches", loc="left")
lb = b.legend(loc="upper left", frameon=False, fontsize=8.5, handlelength=1.9, borderaxespad=0.2)

# no label may touch a curve, another label or the edge of the canvas
fig.canvas.draw(); rend = fig.canvas.get_renderer()
texts = labels + [ta, tb, yb, a.xaxis.label, a.yaxis.label, b.xaxis.label] + list(la.get_texts()) + list(lb.get_texts())
boxes = [(t.get_text().split("\n")[0], t.get_window_extent(rend)) for t in texts]
PAD = 12.0  # pixels at 300 dpi, about three points
bad = []
for name, bb in boxes:
    if bb.x0 < 2 or bb.y0 < 2 or bb.x1 > PXW - 2 or bb.y1 > PXH - 2:
        bad.append(f"{name}: off the canvas")
    for ln in curves:
        xy = ln.get_transform().transform(np.column_stack([np.interp(np.linspace(0, 1, 4000), np.linspace(0, 1, len(ln.get_xdata())), ln.get_xdata()),
                                                           np.interp(np.linspace(0, 1, 4000), np.linspace(0, 1, len(ln.get_ydata())), ln.get_ydata())]))
        hit = (xy[:, 0] > bb.x0 - PAD) & (xy[:, 0] < bb.x1 + PAD) & (xy[:, 1] > bb.y0 - PAD) & (xy[:, 1] < bb.y1 + PAD)
        if hit.any():
            bad.append(f"{name}: touches the curve {ln.get_label()}")
for i in range(len(boxes)):
    for j in range(i + 1, len(boxes)):
        p, q = boxes[i][1], boxes[j][1]
        if p.x0 < q.x1 + PAD and q.x0 < p.x1 + PAD and p.y0 < q.y1 + PAD and q.y0 < p.y1 + PAD:
            bad.append(f"{boxes[i][0]} / {boxes[j][0]}: labels touch")
fig.savefig(out, dpi=DPI, facecolor="white", metadata={"Software": None})
print("saved", out, fam, fig.canvas.get_width_height())
if bad or fig.canvas.get_width_height() != (PXW, PXH):
    sys.exit("layout check failed (the image is saved; with another font the labels can collide): " + "; ".join(bad))
print("layout check passed:", len(boxes), "labels,", len(curves), "curves")
