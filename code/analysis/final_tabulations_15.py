"""final_tabulations_15.py - tabulations behind sentences added to the paper on Nov 30, 2026.

Usage:  python code/analysis/final_tabulations_15.py <data_dir> <repo_dir> [out.md]

<data_dir> holds outputs of the nightly build (the rolling data release, or data/derived after build_all.py):
tier1_opps_with_breakeven.parquet, opps_2026.parquet, tier1_results_2026.json and tier1_card_2026.csv.
The card fit through July 31 (oot_card_train_2026.csv, an output of oot_06.py) is read from <data_dir> if it is there
and otherwise from <repo_dir>/results/2026-11-01/.

  1  the value gap between teams and the benchmark by inning band and stakes tercile (Sections 1, 4.2 and 7)
  2  challenges in the ninth inning, observed and benchmark, by side (Section 5)
  3  the excess of low-stakes challenges, and the part on called third strikes and ball fours (Section 4.2)
  4  value per overturned call, observed and benchmark (Sections 1 and 4.1)
  5  the fitted model of players' decisions replayed as a policy (Appendix B)
  6  negative estimated gains and the observed value with signed gains (Section 3.1, Appendix A)
  7  the change in win probability from the original call against Statcast's (Section 3.1)
  8  the card of Table 2, full-season fit against the fit through July 31 (Section 4.3)

Nothing is simulated: every figure is a sum over the published tables, so the output is a pure function of the inputs.
The benchmark's challenge frequency on each pitch (prop_optimal) is the average over the 200 perception draws of
tier1_dp_2026.py, with the benchmark's own inventory.
"""
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "engine"))
from dp import INN_BAND  # noqa: E402

D, REPO = sys.argv[1], sys.argv[2]
OUT = sys.argv[3] if len(sys.argv) > 3 else None
LINES = []


def say(s=""):
    print(s)
    LINES.append(s)


t = pd.read_parquet(os.path.join(D, "tier1_opps_with_breakeven.parquet"))
res = json.load(open(os.path.join(D, "tier1_results_2026.json")))
tg = t.groupby(["game_id", "team_home"]).ngroups
q1, q2 = t["g"].quantile([1 / 3, 2 / 3])
t["lev"] = np.where(t["g"] < q1, "low", np.where(t["g"] < q2, "mid", "high"))
t["inn_band"] = INN_BAND(t["inning"].values)
t["v_obs"] = 100 * t["challenged"] * t["truth"] * t["g"]          # value of the challenges teams made, by zone truth
t["v_ben"] = 100 * t["prop_optimal"] * t["truth"] * t["g"]        # value of the benchmark's challenges
obs, ben = t["v_obs"].sum() / tg, t["v_ben"].sum() / tg
assert abs(obs - 100 * res["observed_realized"]["gain"]) < 1e-6 and abs(ben - 100 * res["optimal"]["gain"]) < 1e-6
gap = ben - obs
say(f"# Tabulations added on Nov 30, 2026: {len(t):,} eligible pitches, {t['game_id'].nunique():,} games, {tg:,} team-games")
say(f"\nObserved value {obs:.4f} and benchmark value {ben:.4f} points per team-game, as in tier1_results_2026.json; gap {gap:.4f}.")

# ---- 1. the gap by inning band and stakes tercile ------------------------------------------------
BANDS, LEVS = ("1-3", "4-6", "7-8", "9+"), ("low", "mid", "high")
say(f"\n## 1. Benchmark minus observed value by inning band and stakes tercile, points per team-game (terciles cut at {100 * q1:.2f} and {100 * q2:.2f} points)\n")
say("| Innings | Low stakes | Mid stakes | High stakes | All |")
say("|---|---|---|---|---|")
cell = t.groupby(["inn_band", "lev"])[["v_obs", "v_ben"]].sum() / tg
for ib in BANDS:
    d = [cell.loc[(ib, lev), "v_ben"] - cell.loc[(ib, lev), "v_obs"] for lev in LEVS]
    say(f"| {ib} | " + " | ".join(f"{x:+.3f}" for x in d) + f" | {sum(d):+.3f} |")
d = [(cell.xs(lev, level="lev")["v_ben"] - cell.xs(lev, level="lev")["v_obs"]).sum() for lev in LEVS]
say("| All | " + " | ".join(f"{x:+.3f}" for x in d) + f" | {sum(d):+.3f} |")
say("\nShare of the gap, percent:\n")
say("| Innings | Low stakes | Mid stakes | High stakes | All |")
say("|---|---|---|---|---|")
for ib in BANDS:
    d = [cell.loc[(ib, lev), "v_ben"] - cell.loc[(ib, lev), "v_obs"] for lev in LEVS]
    say(f"| {ib} | " + " | ".join(f"{100 * x / gap:.1f}" for x in d) + f" | {100 * sum(d) / gap:.1f} |")
say("| All | " + " | ".join(f"{100 * (cell.xs(lev, level='lev')['v_ben'] - cell.xs(lev, level='lev')['v_obs']).sum() / gap:.1f}" for lev in LEVS) + " | 100.0 |")
e = t[(t["inn_band"] == "1-3") & (t["lev"] == "high")]
say(f"\nHigh-stakes calls in innings 1-3: {len(e):,} calls, {int(e['truth'].sum()):,} of them wrong; teams challenged {int(e['challenged'].sum()):,} "
    f"and the benchmark {e['prop_optimal'].sum():,.1f}; {int(((e['truth'] == 1) & (e['challenged'] == 0)).sum()):,} wrong calls went unchallenged. "
    f"Observed value {e['v_obs'].sum() / tg:.3f} and benchmark value {e['v_ben'].sum() / tg:.3f} points per team-game; "
    f"the difference is {100 * (e['v_ben'].sum() - e['v_obs'].sum()) / tg / gap:.1f}% of the gap.")

# ---- 2. the ninth inning -------------------------------------------------------------------------
bat = (t["orig"] == "S").values
say("\n## 2. Challenges in the ninth inning, observed and benchmark\n")
say("| Innings | Side | Observed challenges | Benchmark challenges | Benchmark over observed |")
say("|---|---|---|---|---|")
for lab, m in (("Ninth", (t["inning"] == 9).values), ("Ninth and later", (t["inning"] >= 9).values)):
    for side, s in (("batting", bat), ("fielding", ~bat)):
        ob, be = t.loc[m & s, "challenged"].sum(), t.loc[m & s, "prop_optimal"].sum()
        say(f"| {lab} | {side} | {ob:,.0f} | {be:,.1f} | {be / ob:.2f} |")

# ---- 3. the excess of low-stakes challenges ------------------------------------------------------
low = (t["lev"] == "low").values
term = (bat & (t["strikes"] == 2).values) | (~bat & (t["balls"] == 3).values)    # called third strikes and ball fours
ex_all = t.loc[low, "challenged"].sum() - t.loc[low, "prop_optimal"].sum()
ex_term = t.loc[low & term, "challenged"].sum() - t.loc[low & term, "prop_optimal"].sum()
say("\n## 3. The excess of low-stakes challenges\n")
say(f"Low-stakes challenges: {t.loc[low, 'challenged'].sum():,.0f} observed and {t.loc[low, 'prop_optimal'].sum():,.1f} benchmark, an excess of {ex_all:,.1f}. "
    f"On called third strikes and ball fours: {t.loc[low & term, 'challenged'].sum():,.0f} and {t.loc[low & term, 'prop_optimal'].sum():,.1f}, "
    f"an excess of {ex_term:,.1f}, {100 * ex_term / ex_all:.1f}% of the low-stakes excess.")

# ---- 4. value per overturned call ----------------------------------------------------------------
say("\n## 4. Value per overturned call (tier1_results_2026.json)\n")
for lab, k in (("Observed", "observed_realized"), ("Benchmark", "optimal")):
    r = res[k]
    say(f"- {lab}: {100 * r['gain']:.4f} points and {r['succ']:.4f} overturned calls per team-game, {100 * r['gain'] / r['succ']:.3f} points per overturned call")

# ---- 5. the fitted model of players' decisions, replayed -----------------------------------------
m_, o_ = res["observed_model"], res["observed_realized"]
miss = 100 * (o_["gain"] - m_["gain"])
say("\n## 5. The fitted model of players' decisions replayed as a policy (tier1_results_2026.json, observed_model)\n")
say(f"Replayed with its own inventory, the fitted probit makes {m_['used']:.3f} challenges per team-game and overturns {m_['succ']:.3f} "
    f"(teams: {o_['used']:.3f} and {o_['succ']:.3f}). It earns {100 * m_['gain']:.4f} points per team-game against the teams' {100 * o_['gain']:.4f}: "
    f"{miss:.3f} less, {100 * miss / gap:.0f}% of the gap between teams and the benchmark.")

# ---- 6 and 7. the opportunity table: signed gains and the check against Statcast ----------------
o = pd.read_parquet(os.path.join(D, "opps_2026.parquet"))
o = o[o["pos_pitcher"] == 0]
assert len(o) == len(t)
neg = int((o["g_raw"] < 0).sum())
won = (o["challenged"] == 1) & (o["truth"] == 1)
say("\n## 6. Negative estimated gains\n")
say(f"The estimated gain of a reversal is negative on {neg:,} of {len(o):,} eligible pitches ({100 * neg / len(o):.2f}%). The reward sets these to zero for every policy. "
    f"Observed value with the reward as used: {100 * o.loc[won, 'g'].sum() / tg:.4f} points per team-game; with signed gains: {100 * o.loc[won, 'g_raw'].sum() / tg:.4f}.")
u = o[(o["challenged"] == 0) & o["delta_home_win_exp"].notna()]
a, b = u["dwp_home_actual_v2"].astype(float), u["delta_home_win_exp"].astype(float)
say("\n## 7. Change in home win probability from the original call, primary model against Statcast's delta_home_win_exp\n")
say(f"Unchallenged eligible pitches: {len(u):,}. Correlation {np.corrcoef(a, b)[0, 1]:.3f}; mean absolute difference {100 * (a - b).abs().mean():.3f} points; "
    f"mean absolute Statcast change {100 * b.abs().mean():.3f} points. Pre-pitch win probability against Statcast's home_win_exp on all {len(o):,}: "
    f"correlation {np.corrcoef(o['wp_home_pre_v2'].astype(float), o['home_win_exp'].astype(float))[0, 1]:.4f}.")

# ---- 8. the card, full season against the fit through July 31 ------------------------------------
full = pd.read_csv(os.path.join(D, "tier1_card_2026.csv"))
p = os.path.join(D, "oot_card_train_2026.csv")
july = pd.read_csv(p if os.path.exists(p) else os.path.join(REPO, "results", "2026-11-01", "oot_card_train_2026.csv"))
m = full.merge(july, on=["inn_band", "lev", "cnt"], suffixes=("_full", "_july"))
pct = lambda x: np.floor(100 * x.values + 0.5).astype(int)   # noqa: E731
say("\n## 8. The card of Table 2: full-season fit against the fit through July 31 (percent)\n")
say("| Innings | Count | Stakes | Challenges held | Full season | Through July 31 |")
say("|---|---|---|---|---|---|")
n_diff, biggest = 0, 0
for k, held in (("pstar_t2", 2), ("pstar_t1", 1)):
    f_, j_ = pct(m[k + "_full"]), pct(m[k + "_july"])
    for i in np.where(f_ != j_)[0]:
        say(f"| {m['inn_band'][i]} | {m['cnt'][i]} | {m['lev'][i]} | {held} | {f_[i]} | {j_[i]} |")
    n_diff += int((f_ != j_).sum())
    biggest = max(biggest, int(np.abs(f_ - j_).max()))
say(f"\n{n_diff} of the {2 * len(m)} thresholds differ after rounding, by at most {biggest} points. Table 2 prints the full-season fit; "
    "the tests on August-September use the fit through July 31.")

if OUT:
    with open(OUT, "w", encoding="utf8") as fh:
        fh.write("\n".join(LINES) + "\n")
    print("saved", OUT)
