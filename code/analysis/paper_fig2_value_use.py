"""Figure 1 for the SSAC abstract, v2 layout (Sep 29): legend off the data, labels that never collide.

(a) four lines: legend in two columns ABOVE the axes (the old upper-right legend sat on the
    1st-challenge tie line between innings 5 and 8); y-range trimmed to the data; 1.5 pt lines.
(b) grouped bars with a surface gap inside each pair; success-rate labels inside the bar caps in
    ink (old labels sat above the caps and touched: "52%40%"); legend above the axes like (a).
Fonts: Liberation Sans (Arial metrics). Palette (Sep 29): blue #2a78d6 for model values (1st challenge in (a), benchmark in (b)),
orange #eb6834 for the 2nd challenge, gray #7f8790 for observed use. Validated: gray/blue and blue/orange pass the CVD-separation,
normal-vision and 3:1 contrast checks; the earlier gray/green pair (#9aa0a6/#1baf7a) failed deutan separation (dE 5.6).
"""
import os
import numpy as np, pandas as pd, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt

BLUE, ORANGE, GRAY = '#2a78d6', '#eb6834', '#7f8790'   # blue = model values (1st challenge; benchmark), orange = 2nd challenge, gray = observed
INK, INK2, GRID = '#1f2937', '#4b5563', '#e5e7eb'
BAR_LABEL = 6.6   # success-rate labels inside the bar caps; 7.6 through Nov 29 ran a little wider than the bars and the labels of a pair nearly touched


def load(out):
    m = pd.read_csv(os.path.join(out, 'tier1_mtv_2026.csv')); top = m[m.half == 'top']
    def series(col, d): return (top[top.d_team == d].groupby('inning')[col].mean() * 100).reindex(range(1, 10))
    tie1, tie2 = series('MTV1', 0), series('MTV2', 0)
    two1 = (series('MTV1', 2) + series('MTV1', -2)) / 2; two2 = (series('MTV2', 2) + series('MTV2', -2)) / 2
    d = pd.read_csv(os.path.join(out, 'tier1_decomposition_2026.csv')); d = d[d['by'] == 'inning band']
    return tie1, two1, tie2, two2, d.inn_band.tolist(), d.obs_used.tolist(), d.opt_used.tolist(), d.obs_succ_rate.tolist(), d.opt_succ_rate.tolist()


def figure1(out, path=None):
    tie1, two1, tie2, two2, bands, obs_used, opt_used, obs_rate, opt_rate = load(out)
    # round 3 (Sep 30): ticks 8.5, legend 8, bar labels 7.6 (smallest labels a little stronger), wider gap inside each bar pair
    plt.rcParams.update({'font.family': 'Liberation Sans', 'font.size': 8.5, 'axes.titlesize': 9, 'axes.labelsize': 8.5,
                         'xtick.labelsize': 8.5, 'ytick.labelsize': 8.5, 'legend.fontsize': 8, 'axes.edgecolor': '#9ca3af',
                         'xtick.color': INK2, 'ytick.color': INK2, 'axes.labelcolor': INK, 'text.color': INK})
    fig, (a, b) = plt.subplots(1, 2, figsize=(7.0, float(os.environ.get('FIG_HEIGHT', '2.4'))), gridspec_kw={'width_ratios': [1.18, 1], 'wspace': 0.34})
    x = np.arange(1, 10)
    tie_only = os.environ.get('FIG_TIE_ONLY', '1') == '1'   # v7 default: tied games only, matching the text
    if tie_only:
        a.plot(x, tie1.values, color=BLUE, lw=1.7, solid_capstyle='round', label='First challenge')
        a.plot(x, tie2.values, color=ORANGE, lw=1.7, ls=(0, (4, 2)), label='Second challenge')
        pad = 18
    else:
        a.plot(x, tie1.values, color=BLUE, lw=1.7, solid_capstyle='round', label='First challenge, tie game')
        a.plot(x, two1.values, color=BLUE, lw=1.5, ls=(0, (4, 2)), label='First challenge, two-run game')
        a.plot(x, tie2.values, color=ORANGE, lw=1.7, solid_capstyle='round', label='Second challenge, tie game')
        a.plot(x, two2.values, color=ORANGE, lw=1.5, ls=(0, (4, 2)), label='Second challenge, two-run game')
        pad = 30
    a.set_xticks(x); a.set_xlim(0.7, 9.3); a.set_ylim(0, 1.75); a.set_yticks([0, 0.5, 1.0, 1.5])
    a.set_xlabel('Inning'); a.set_ylabel('Win-probability points')
    a.legend(loc='lower left', bbox_to_anchor=(-0.02, 1.0), ncol=2, frameon=False, handlelength=2.2, columnspacing=1.4,
             handletextpad=0.6, borderaxespad=0.0)
    a.set_title('(a) Marginal challenge value in tied games' if tie_only else '(a) Value of holding a challenge, by inning', loc='left', pad=pad)
    for s in ['top', 'right']: a.spines[s].set_visible(False)
    a.grid(axis='y', color=GRID, lw=0.6); a.set_axisbelow(True)
    a.tick_params(length=2.5, width=0.6)

    xi = np.arange(len(bands)); w = 0.33; off = 0.215   # gap inside a pair = 2*off - w = 0.10
    b.bar(xi - off, obs_used, w, color=GRAY, label='Observed', zorder=3)
    b.bar(xi + off, opt_used, w, color=BLUE, label='Benchmark', zorder=3)
    for i in range(len(bands)):
        b.text(xi[i] - off, obs_used[i] - 0.035, f'{obs_rate[i]*100:.0f}%', ha='center', va='top', fontsize=BAR_LABEL, color=INK, zorder=4)
        b.text(xi[i] + off, opt_used[i] - 0.035, f'{opt_rate[i]*100:.0f}%', ha='center', va='top', fontsize=BAR_LABEL, color=INK, zorder=4)
    b.set_xticks(xi); b.set_xticklabels(bands); b.set_xlabel('Inning'); b.set_ylabel('Challenges per team-game')
    b.set_ylim(0, 1.1); b.set_yticks([0, 0.25, 0.5, 0.75, 1.0]); b.set_xlim(-0.6, len(bands) - 0.4)
    b.legend(loc='lower left', bbox_to_anchor=(-0.02, 1.0), ncol=2, frameon=False, handlelength=1.4, handleheight=1.0,
             columnspacing=1.6, handletextpad=0.6, borderaxespad=0.0)
    b.set_title('(b) Challenges used, by inning band', loc='left', pad=pad)
    for s in ['top', 'right']: b.spines[s].set_visible(False)
    b.grid(axis='y', color=GRID, lw=0.6); b.set_axisbelow(True)
    b.tick_params(length=2.5, width=0.6)
    fig.subplots_adjust(left=0.085, right=0.985, top=(0.84 if tie_only else 0.80), bottom=0.17)
    p = path or os.path.join(out, 'fig1_value_and_use.png')
    if os.environ.get('FIG_TIGHT', '1') == '1':   # round 3: crop the outer margins so the x-axis labels sit close to the caption
        fig.savefig(p, dpi=300, bbox_inches='tight', pad_inches=0.03)
    else:
        fig.savefig(p, dpi=300)
    plt.close(fig)
    print(f"Figure 1 v2: MTV1 inn1/9 = {tie1[1]:.2f}/{tie1[9]:.2f}; MTV2 = {tie2[1]:.2f}/{tie2[9]:.2f}; bands {list(zip(bands, [round(v,3) for v in obs_used], [round(v,3) for v in opt_used]))}")
    return p


if __name__ == '__main__':
    import sys
    figure1(sys.argv[1] if len(sys.argv) > 1 else '.')
