"""paper_exhibits_2026.py - the paper's tables that are plain tabulations of the published opportunity tables.

Usage:  python code/analysis/paper_exhibits_2026.py <data_dir> [out.md]

<data_dir> holds outputs of the nightly build (the rolling data release, or data/derived after build_all.py):
opps_2026.parquet, tier1_opps_with_breakeven.parquet and tier1_card_2026.csv.

  Table 1   opportunities, challenges and overturns by role
  Table B1  agreement between the reconstructed verdict and the ABS ruling on challenged pitches
  Table G1  observed challenges by card cell against the card's break-even
  Stakes    challenges by stakes tercile, observed against the benchmark (Section 6.2, Appendix G)

The output is a pure function of the three input files. The only random numbers are a seeded game bootstrap (seed 11)
for the intervals of the last table.
"""
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "engine"))
from dp import CNT_CLASS, INN_BAND  # noqa: E402

D = sys.argv[1]
OUT = sys.argv[2] if len(sys.argv) > 2 else None
LINES = []


def say(s=""):
    print(s)
    LINES.append(s)


o = pd.read_parquet(os.path.join(D, "opps_2026.parquet"))
o = o[o["pos_pitcher"] == 0].copy()
n_games = o["game_pk"].nunique()
tg = 2 * n_games
ch = o[o["challenged"] == 1].copy()
say(f"# Paper exhibits from the opportunity table: {len(o):,} eligible pitches, {n_games:,} games, {tg:,} team-games, {len(ch):,} challenges")


def value(df):
    """Win-probability gain of the overturned calls, points per team-game."""
    return 100 * df.loc[df["isOverturned"] == 1, "g"].clip(lower=0).sum() / tg


# ---- Table 1 ------------------------------------------------------------------------------------
say("\n## Table 1. Opportunities, challenges and overturns by role\n")
say("| Role | Eligible pitches | Share ABS would overturn | Challenges | Overturned | Overturn rate | Value of overturns, points per team-game |")
say("|---|---|---|---|---|---|---|")
role = ch["role"].astype(str).str.lower().str[0]
for label, orig, key in (("Batters (called strikes)", "S", "b"), ("Catchers (called balls)", "B", "c"), ("Pitchers (share the catchers' calls)", None, "p")):
    c = ch[role == key]
    head = f"| {label} | | |"
    if orig:
        e = o[o["orig"] == orig]
        head = f"| {label} | {len(e):,} | {100 * e['truth'].mean():.1f}% |"
    say(head + f" {len(c):,} | {int(c['isOverturned'].sum()):,} | {100 * c['isOverturned'].mean():.1f}% | {value(c):.2f} |")
say(f"| All | {len(o):,} | {100 * o['truth'].mean():.1f}% | {len(ch):,} | {int(ch['isOverturned'].sum()):,} | {100 * ch['isOverturned'].mean():.1f}% | {value(ch):.2f} |")

# ---- Table B1 -----------------------------------------------------------------------------------
say("\n## Table B1. Agreement between the reconstructed verdict and the ABS ruling on challenged pitches\n")
agree = (ch["truth"] == ch["isOverturned"]).astype(int)
dist = ch["x_margin"].abs()
say("| Distance from the zone edge, inches | Challenged pitches | Agreement |")
say("|---|---|---|")
for lo, hi, lab in ((0, 0.10, "under 0.10"), (0.10, 0.25, "0.10 to 0.25"), (0.25, 0.50, "0.25 to 0.50"), (0.50, 1.00, "0.50 to 1.00"), (1.00, np.inf, "1.00 and more")):
    m = (dist >= lo) & (dist < hi)
    say(f"| {lab} | {int(m.sum()):,} | {100 * agree[m].mean():.2f}% |")
for e, grp in ch.groupby("edge"):
    say(f"| by edge: {e} | {len(grp):,} | {100 * agree[grp.index].mean():.2f}% |")
say(f"\nAll challenged pitches: {int(agree.sum()):,} of {len(ch):,} agree ({100 * agree.mean():.2f}%).")
for r in ch[agree == 0].itertuples():
    say(f"- disagreement: {r.game_date}, game {r.game_pk}, call {r.call_original}, margin {r.x_margin:+.3f} in, edge {r.edge}, ABS {'overturned' if r.isOverturned else 'upheld'}")
say(f"- within half an inch of the edge: {100 * (dist < 0.5).mean():.1f}% of challenged pitches, {100 * (o['x_margin'].abs() < 0.5).mean():.1f}% of eligible pitches; "
    f"more than four inches from the edge: {100 * (o['x_margin'].abs() > 4).mean():.0f}% of eligible pitches")

# ---- Table G1 -----------------------------------------------------------------------------------
t = pd.read_parquet(os.path.join(D, "tier1_opps_with_breakeven.parquet"))
card = pd.read_csv(os.path.join(D, "tier1_card_2026.csv"))
q1, q2 = t["g"].quantile([1 / 3, 2 / 3])
t["lev"] = np.where(t["g"] < q1, "low", np.where(t["g"] < q2, "mid", "high"))
t["inn_band"] = INN_BAND(t["inning"].values)
t["cnt"] = CNT_CLASS(t["balls"].values, t["strikes"].values)
c = t[t["challenged"] == 1]
g = c.groupby(["inn_band", "cnt", "lev"]).agg(challenges=("overturned", "size"), overturn=("overturned", "mean"),
                                              two_held=("tokens_obs", lambda s: float((s >= 2).mean()))).reset_index()
g = g.merge(card[["inn_band", "cnt", "lev", "pstar_t2", "pstar_t1"]], on=["inn_band", "cnt", "lev"])
say(f"\n## Table G1. Observed challenges by card cell (stakes terciles cut at {100 * q1:.2f} and {100 * q2:.2f} points; {len(c):,} challenges)\n")
say("| Innings, call | Stakes | Challenges | Overturn rate, % | Break-even, two held, % | Break-even, one held, % | Share made with two held, % |")
say("|---|---|---|---|---|---|---|")
for ib in ("1-3", "4-6", "7-8", "9+"):
    for cnt in ("PA-ending", "count-changing"):
        for lev in ("low", "mid", "high"):
            r = g[(g["inn_band"] == ib) & (g["cnt"] == cnt) & (g["lev"] == lev)].iloc[0]
            say(f"| {ib}, {cnt} | {lev} | {int(r['challenges']):,} | {100 * r['overturn']:.0f} | {100 * r['pstar_t2']:.0f} | {100 * r['pstar_t1']:.0f} | {100 * r['two_held']:.0f} |")
n_ok = int((g["overturn"] >= g["pstar_t2"]).sum())
say(f"\nCells where the realized overturn rate is at or above the two-held break-even: {n_ok} of {len(g)}.")

# ---- Challenges by stakes: observed against the benchmark ---------------------------------------
# prop_optimal is the benchmark's challenge frequency on each opportunity (tier1_dp_2026.py: averaged over its perception
# draws, with its own inventory). Its sum is the benchmark's number of challenges. Stakes terciles are the card's, as above.
tg2 = t.groupby(["game_id", "team_home"]).ngroups
bat = (t["orig"] == "S").values
third_strike = bat & (t["strikes"] == 2).values       # a called strike with two strikes
ball_four = ~bat & (t["balls"] == 3).values           # a called ball with three balls
cuts = [(f"{lab} stakes", (t["lev"] == lev).values) for lev, lab in (("low", "Low"), ("mid", "Mid"), ("high", "High"))]
for lev, lab in (("low", "Low"), ("high", "High")):
    cuts += [(f"{lab} stakes, batting side", (t["lev"] == lev).values & bat), (f"{lab} stakes, fielding side", (t["lev"] == lev).values & ~bat)]
cuts += [(f"Called third strikes, {lev} stakes (batters)", third_strike & (t["lev"] == lev).values) for lev in ("low", "mid", "high")]
cuts += [(f"Called ball fours, {lev} stakes (fielding side)", ball_four & (t["lev"] == lev).values) for lev in ("low", "mid", "high")]
low = (t["lev"] == "low").values
cuts += [("Called third strikes and ball fours together, low stakes", (third_strike | ball_four) & low),
         ("All other low-stakes calls", ~(third_strike | ball_four) & low)]
cuts += [("Batting side", bat), ("Fielding side", ~bat), ("All", np.ones(len(t), dtype=bool))]
games, inv = np.unique(t["game_id"].values, return_inverse=True)
pick = np.random.default_rng(11).integers(0, len(games), size=(2000, len(games)))
say(f"\n## Challenges by stakes, observed and benchmark ({len(t):,} opportunities, {tg2:,} team-games; intervals from 2,000 resamples of whole games)\n")
say("| Calls | Observed challenges | Benchmark challenges | Observed per team-game | Benchmark per team-game | Observed over benchmark (95% interval) |")
say("|---|---|---|---|---|---|")
for lab, m in cuts:
    ob = np.bincount(inv, weights=t["challenged"].values * m, minlength=len(games))
    be = np.bincount(inv, weights=t["prop_optimal"].values * m, minlength=len(games))
    rb = ob[pick].sum(axis=1) / be[pick].sum(axis=1)
    say(f"| {lab} | {ob.sum():,.0f} | {be.sum():,.1f} | {ob.sum() / tg2:.3f} | {be.sum() / tg2:.3f} | {ob.sum() / be.sum():.2f} ({np.percentile(rb, 2.5):.2f}-{np.percentile(rb, 97.5):.2f}) |")

if OUT:
    with open(OUT, "w", encoding="utf8") as fh:
        fh.write("\n".join(LINES) + "\n")
    print("saved", OUT)
