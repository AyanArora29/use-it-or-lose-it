"""card_gain_cells_18.py - where the scoreboard card's gain on the held-out games comes from (Section 4.3).

Usage:  python code/analysis/card_gain_cells_18.py <data_dir> <repo_dir> [draws=400] [out.md]

The fit and the replay are those of card_stakes_12.py for its 24-leaf weighted tree, the paper's scoreboard card:
everything is fit on games through July 31, 2026, and August-September is scored once over the same perception draws
(seed 7). card_stakes_12.py reports the card's value per team-game. This script keeps the card's challenge frequency on
every pitch and cuts the value by inning band and stakes third, the thirds being the fitting window's pooled thirds of the
gain. The card's total must equal the one in results/2026-11-29/card_stakes_oot.json, and the script stops if it does not.

Also scored, on the same draws: the benchmark, the card with its thresholds rounded to whole percents, as Table C1
prints them, and the 24-leaf tree fit without the weights (the paper's 32%).

Part 5 holds every decision fixed and values an overturned call at the second win-probability model's gain (g_v1, the
model of Table A1's second pricing row) in place of the primary model's.

<data_dir> needs opps_2026.parquet and the outputs of oot_06.py (oot_summary_2026.json, oot_C_train_2026.npy).
"""
import json
import os
import sys

import numpy as np
import pandas as pd
from sklearn.tree import DecisionTreeRegressor

D_DIR, OURS = sys.argv[1], sys.argv[2]
DRAWS = int(sys.argv[3]) if len(sys.argv) > 3 else 400
OUT = sys.argv[4] if len(sys.argv) > 4 else None
sys.path.insert(0, os.path.join(OURS, "code", "engine")); sys.path.insert(0, os.path.join(OURS, "code", "analysis"))
from perception_fit_2026 import add_cells, posterior_pm  # noqa: E402

HMAX, DMAX = 40, 6
TREE_X = ["inn10", "absm", "outs", "on1", "on2", "on3", "balls", "strikes", "bat_lead", "bat_home"]   # as in card_stakes_12.py
LINES = []


def say(s=""):
    print(s, flush=True)
    LINES.append(s)


def prepare(o, C):
    """Scoreboard features and the break-even probability with one and with two challenges held (card_stakes_12.py)."""
    o = o.sort_values(["game_pk", "atBatIndex", "eventIndex"]).reset_index(drop=True)
    d = (np.clip(np.where(o["team_home"] == 1, o["sd_home"], -o["sd_home"]), -DMAX, DMAX) + DMAX).astype(int); hc = np.minimum(o["h"].values, HMAX)
    for t in (1, 2):
        m = C[hc, d, o["outs"].values, t] - C[hc, d, o["outs"].values, t - 1]; o[f"mtv_t{t}"] = m; o[f"pstar_t{t}"] = np.where(o["g"] > 0, m / (o["g"] + m), 1.0)
    o["absm"] = o["sd_home"].abs().clip(upper=6).astype(int); o["inn10"] = o["inning"].clip(upper=10).astype(int)
    o["bat_lead"] = np.sign(np.where(o["bat_home"] == 1, o["sd_home"], -o["sd_home"])).astype(int)
    return o


o_all = pd.read_parquet(f"{D_DIR}/opps_2026.parquet"); o_all = o_all[o_all["pos_pitcher"] == 0].copy()
o_all["team_home"] = o_all["team_home"].astype(int)
S = json.load(open(f"{D_DIR}/oot_summary_2026.json")); C_tr = np.load(f"{D_DIR}/oot_C_train_2026.npy")
tr = o_all[o_all["game_date"] <= "2026-07-31"].copy(); te = o_all[o_all["game_date"] > "2026-07-31"].copy()
tr, q = add_cells(tr, {k: tuple(v) for k, v in S["lev_q"].items()}); te, _ = add_cells(te, q)
pm = {s: posterior_pm(tr.loc[tr["side"] == s, "x_margin"].values, S["sigma"][s]) for s in ("bat", "fld")}
sig = S["sigma"]
fit, ev = prepare(tr, C_tr), prepare(te, C_tr)
q1, q2 = fit["g"].quantile([1 / 3, 2 / 3])                                  # pooled thirds of the gain on the fitting window
ev["tier"] = np.where(ev["g"] < q1, "low", np.where(ev["g"] < q2, "mid", "high"))
ev["band"] = pd.cut(ev["inning"], [0, 3, 6, 8, 99], labels=["1-3", "4-6", "7-8", "9+"]).astype(str)

# the scoreboard card: 24 leaves, each pitch weighted by its gain; a leaf's two thresholds are the medians of its pitches
tree = DecisionTreeRegressor(max_leaf_nodes=24, random_state=0).fit(fit[TREE_X], fit[["pstar_t1", "pstar_t2"]].values, sample_weight=fit["g"].values)
lf, le = tree.apply(fit[TREE_X]), tree.apply(ev[TREE_X])
med = fit.groupby(lf)[["pstar_t1", "pstar_t2"]].median()
T1, T2 = med["pstar_t1"].reindex(le).to_numpy(float), med["pstar_t2"].reindex(le).to_numpy(float)
R1, R2 = np.floor(100 * T1 + 0.5) / 100, np.floor(100 * T2 + 0.5) / 100     # whole percents, as printed
assert len(med) == 24 and not np.isnan(T1).any()
tree_u = DecisionTreeRegressor(max_leaf_nodes=24, random_state=0).fit(fit[TREE_X], fit[["pstar_t1", "pstar_t2"]].values)
med_u = fit.groupby(tree_u.apply(fit[TREE_X]))[["pstar_t1", "pstar_t2"]].median(); le_u = tree_u.apply(ev[TREE_X])
U1, U2 = med_u["pstar_t1"].reindex(le_u).to_numpy(float), med_u["pstar_t2"].reindex(le_u).to_numpy(float)


def simulate(D, seed=7):
    """Challenge frequency on every pitch for the benchmark, the card, the printed card and the unweighted tree. Draws as in card_stakes_12.py."""
    x = ev["x_margin"].values; g = ev["g"].values; truth = ev["truth"].values.astype(bool); side = ev["side"].to_numpy(dtype=object); inn = ev["inning"].values
    m1 = ev["mtv_t1"].values; m2 = ev["mtv_t2"].values
    A1, A2 = np.stack([T1, R1, U1]), np.stack([T2, R2, U2])
    groups = ev.groupby(["game_pk", "team_home"], sort=False).indices; rng = np.random.default_rng(seed)
    prop = np.zeros((4, len(ev)))
    for (gid, th), idx in groups.items():
        idx = np.asarray(idx); eps = rng.standard_normal((len(idx), D)); rng.standard_normal((len(idx), D))   # the second draw keeps the stream of card_stakes_12.py
        tok = np.full((4, D), 2, dtype=np.int8); last_inn = 0
        for j, i in enumerate(idx):
            if inn[i] >= 10 and inn[i] != last_inn: tok = np.where(tok == 0, 1, tok)
            last_inn = max(last_inn, inn[i]); alive = tok > 0
            if not alive.any(): continue
            sd = side[i]; pp = np.interp(x[i] + sig[sd] * eps[j], pm[sd][0], pm[sd][1])
            go = np.empty((4, D), dtype=bool)
            go[0] = pp * g[i] > (1 - pp) * np.where(tok[0] >= 2, m2[i], m1[i])
            go[1:] = pp > np.where(tok[1:] >= 2, A2[:, i, None], A1[:, i, None])
            go &= alive
            prop[:, i] = go.mean(1)
            if not truth[i]: tok = tok - go
    return prop


prop = simulate(DRAWS)
n_tg = ev.groupby(["game_pk", "team_home"]).ngroups
w = 100 * ev["g"].values * ev["truth"].values / n_tg                         # points per team-game for a sure challenge of this pitch
ev["v_obs"] = w * ev["challenged"].values; ev["v_ben"] = w * prop[0]; ev["v_card"] = w * prop[1]; ev["v_print"] = w * prop[2]; ev["v_unw"] = w * prop[3]
ev["c_card"] = prop[1]; ev["c_ben"] = prop[0]
ref = json.load(open(os.path.join(OURS, "results", "2026-11-29", "card_stakes_oot.json")))["oot"]
if DRAWS == ref["draws"]:
    assert abs(ev["v_card"].sum() - ref["policies"]["tree card, 24 leaves, weighted"]["value"]) < 1e-6, (ev["v_card"].sum(), ref["policies"]["tree card, 24 leaves, weighted"]["value"])
    assert abs(ev["v_ben"].sum() - ref["benchmark"]) < 1e-6 and abs(ev["v_obs"].sum() - ref["observed"]) < 1e-6
    assert abs(ev["v_unw"].sum() - ref["policies"]["tree card, 24 leaves, unweighted"]["value"]) < 1e-6

say("# The scoreboard card on the held-out games: where its gain comes from")
say()
say(f"Fit through July 31, scored on August-September: {ev['game_pk'].nunique():,} games, {n_tg:,} team-games, {len(ev):,} eligible pitches, {DRAWS} perception draws (seed 7).")
say(f"Values in win-probability points per team-game. Stakes thirds are the fitting window's, cut at {100 * q1:.2f} and {100 * q2:.2f} points.")
say(f"Observed {ev['v_obs'].sum():.4f}, card {ev['v_card'].sum():.4f}, benchmark {ev['v_ben'].sum():.4f}; the card with thresholds rounded to whole percents {ev['v_print'].sum():.4f}.")
if DRAWS == ref["draws"]:
    say("The card's and the benchmark's totals equal those of results/2026-11-29/card_stakes_oot.json.")

early = ((ev["band"] == "1-3") & (ev["tier"] == "high")).values
say()
say("## 1. High-stakes calls in the first three innings against all other calls")
say()
say("| Group | Pitches | Observed | Card | Card minus observed | Benchmark | Benchmark minus observed |")
say("|---|---|---|---|---|---|---|")
for lab, m in (("Innings 1-3, high stakes", early), ("All other pitches", ~early), ("All eligible pitches", np.ones(len(ev), dtype=bool))):
    a, c, b = ev.loc[m, "v_obs"].sum(), ev.loc[m, "v_card"].sum(), ev.loc[m, "v_ben"].sum()
    say(f"| {lab} | {int(m.sum()):,} | {a:.3f} | {c:.3f} | {c - a:+.3f} | {b:.3f} | {b - a:+.3f} |")
gain = ev["v_card"].sum() - ev["v_obs"].sum(); gain_e = ev.loc[early, "v_card"].sum() - ev.loc[early, "v_obs"].sum()
say()
say(f"The card's gain on high-stakes calls in innings 1-3 is {gain_e:+.4f} of its {gain:+.4f} in all ({100 * gain_e / gain:.0f}%); on all other pitches it is {gain - gain_e:+.4f}.")

# whole games resampled, fits, card and draws held fixed
G = ev.assign(e=early).groupby("game_pk").apply(lambda d: pd.Series({"all": d["v_card"].sum() - d["v_obs"].sum(), "early": (d["v_card"] - d["v_obs"])[d["e"]].sum()}))
rng = np.random.default_rng(27); Gv = G.values
bt = np.concatenate([Gv[rng.integers(0, len(G), size=(250, len(G)))].sum(1) for _ in range(12)])
lo_a, hi_a = np.percentile(bt[:, 0], [2.5, 97.5]); lo_e, hi_e = np.percentile(bt[:, 1], [2.5, 97.5]); lo_r, hi_r = np.percentile(bt[:, 0] - bt[:, 1], [2.5, 97.5])
say(f"Game-clustered 95% intervals (3,000 resamples of whole games; fits, card and draws held fixed): all pitches {lo_a:+.3f} to {hi_a:+.3f}; "
    f"innings 1-3, high stakes {lo_e:+.3f} to {hi_e:+.3f}; all other pitches {lo_r:+.3f} to {hi_r:+.3f}.")
we = ev[early & (ev["truth"].values == 1)]
say()
say(f"Wrong calls among the {int(early.sum()):,} high-stakes calls of innings 1-3: {len(we):,}. Teams challenged {int(we['challenged'].sum()):,} of them, "
    f"the card {we['c_card'].sum():,.1f} and the benchmark {we['c_ben'].sum():,.1f}, in expectation over the draws.")

say()
say("## 2. The 24-leaf tree fit without the weights")
say()
gu = ev["v_unw"].sum() - ev["v_obs"].sum(); gu_e = ev.loc[early, "v_unw"].sum() - ev.loc[early, "v_obs"].sum()
say(f"Value {ev['v_unw'].sum():.4f}, {gu:+.4f} against observed. On high-stakes calls in innings 1-3 it gains {gu_e:+.4f} ({100 * gu_e / gu:.0f}% of its gain) and on all other pitches {gu - gu_e:+.4f}.")
Gu = ev.assign(e=early).groupby("game_pk").apply(lambda d: pd.Series({"all": d["v_unw"].sum() - d["v_obs"].sum(), "early": (d["v_unw"] - d["v_obs"])[d["e"]].sum()}))
rng = np.random.default_rng(27); Guv = Gu.values
bu = np.concatenate([Guv[rng.integers(0, len(Gu), size=(250, len(Gu)))].sum(1) for _ in range(12)])
say(f"Game-clustered 95% intervals: all pitches {np.percentile(bu[:, 0], 2.5):+.3f} to {np.percentile(bu[:, 0], 97.5):+.3f}; innings 1-3, high stakes "
    f"{np.percentile(bu[:, 1], 2.5):+.3f} to {np.percentile(bu[:, 1], 97.5):+.3f}; all other pitches {np.percentile(bu[:, 0] - bu[:, 1], 2.5):+.3f} to {np.percentile(bu[:, 0] - bu[:, 1], 97.5):+.3f}.")

say()
say("## 3. Card minus observed value by inning band and stakes third")
say()
say("| Innings | Low stakes | Mid stakes | High stakes | All |")
say("|---|---|---|---|---|")
cell = ev.groupby(["band", "tier"])[["v_obs", "v_card", "v_ben"]].sum()
for ib in ("1-3", "4-6", "7-8", "9+"):
    d = [cell.loc[(ib, t), "v_card"] - cell.loc[(ib, t), "v_obs"] for t in ("low", "mid", "high")]
    say(f"| {ib} | " + " | ".join(f"{v:+.3f}" for v in d) + f" | {sum(d):+.3f} |")
d = [(cell.xs(t, level="tier")["v_card"] - cell.xs(t, level="tier")["v_obs"]).sum() for t in ("low", "mid", "high")]
say("| All | " + " | ".join(f"{v:+.3f}" for v in d) + f" | {sum(d):+.3f} |")

say()
say("## 4. Challenges per team-game by inning band: teams, the card and the benchmark")
say()
say("| Innings | Teams | Card | Benchmark |")
say("|---|---|---|---|")
for ib in ("1-3", "4-6", "7-8", "9+"):
    m = (ev["band"] == ib).values
    say(f"| {ib} | {ev.loc[m, 'challenged'].sum() / n_tg:.3f} | {prop[1][m].sum() / n_tg:.3f} | {prop[0][m].sum() / n_tg:.3f} |")
say(f"| All | {ev['challenged'].sum() / n_tg:.3f} | {prop[1].sum() / n_tg:.3f} | {prop[0].sum() / n_tg:.3f} |")

say()
say("## 5. The same decisions valued at the second win-probability model's prices")
say()
say("Every decision is held fixed: the challenges teams made, and the challenge frequencies of the card, of the tree fit without the weights and of the benchmark "
    "in the replay above, all of them fit or solved at primary prices. Only the value of an overturned call changes, to the second model's gain. "
    "The groups are the pitches of part 1.")
say()
w2 = 100 * ev["g_v1"].values * ev["truth"].values / n_tg
ev["s_obs"] = w2 * ev["challenged"].values; ev["s_ben"] = w2 * prop[0]; ev["s_card"] = w2 * prop[1]; ev["s_unw"] = w2 * prop[3]
say("| Group | Observed | Card | Card minus observed | Tree without weights minus observed | Benchmark minus observed |")
say("|---|---|---|---|---|---|")
for lab, m in (("Innings 1-3, high stakes", early), ("All other pitches", ~early), ("All eligible pitches", np.ones(len(ev), dtype=bool))):
    a, c, u, b = ev.loc[m, "s_obs"].sum(), ev.loc[m, "s_card"].sum(), ev.loc[m, "s_unw"].sum(), ev.loc[m, "s_ben"].sum()
    say(f"| {lab} | {a:.3f} | {c:.3f} | {c - a:+.3f} | {u - a:+.3f} | {b - a:+.3f} |")
G2 = ev.assign(e=early).groupby("game_pk").apply(lambda d: pd.Series({
    "all": d["s_card"].sum() - d["s_obs"].sum(), "early": (d["s_card"] - d["s_obs"])[d["e"]].sum(),
    "all_u": d["s_unw"].sum() - d["s_obs"].sum(), "gap": d["s_ben"].sum() - d["s_obs"].sum()}))
rng = np.random.default_rng(27); G2v = G2.values
b2 = np.concatenate([G2v[rng.integers(0, len(G2), size=(250, len(G2)))].sum(1) for _ in range(12)])
pc = lambda v: (np.percentile(v, 2.5), np.percentile(v, 97.5))   # noqa: E731
(la, ha), (le_, he), (lr, hr), (lu, hu), (lq, hq) = pc(b2[:, 0]), pc(b2[:, 1]), pc(b2[:, 0] - b2[:, 1]), pc(b2[:, 2]), pc(b2[:, 0] / b2[:, 3])
gap2 = ev["s_ben"].sum() - ev["s_obs"].sum(); gain2 = ev["s_card"].sum() - ev["s_obs"].sum(); gain2u = ev["s_unw"].sum() - ev["s_obs"].sum()
say()
say(f"Game-clustered 95% intervals for the card minus observed (3,000 resamples of whole games): all pitches {la:+.3f} to {ha:+.3f}; innings 1-3, high stakes {le_:+.3f} to {he:+.3f}; "
    f"all other pitches {lr:+.3f} to {hr:+.3f}. For the tree without weights, all pitches: {lu:+.3f} to {hu:+.3f}.")
G1 = ev.groupby("game_pk").apply(lambda d: pd.Series({"all": d["v_card"].sum() - d["v_obs"].sum(), "gap": d["v_ben"].sum() - d["v_obs"].sum()}))
rng = np.random.default_rng(27); G1v = G1.values
b1 = np.concatenate([G1v[rng.integers(0, len(G1), size=(250, len(G1)))].sum(1) for _ in range(12)])
lp, hp = pc(b1[:, 0] / b1[:, 1]); gap1 = ev["v_ben"].sum() - ev["v_obs"].sum()
say(f"As a share of the benchmark's gap at these prices ({gap2:.3f}): the card {100 * gain2 / gap2:.0f}% ({100 * lq:.0f}% to {100 * hq:.0f}%), the tree without weights {100 * gain2u / gap2:.0f}%. "
    f"At primary prices (gap {gap1:.3f}) the same resampling gives the card {100 * gain / gap1:.0f}% ({100 * lp:.0f}% to {100 * hp:.0f}%) and the tree without weights {100 * gu / gap1:.0f}%.")
s1, s2 = fit["g_v1"].quantile([1 / 3, 2 / 3])
early2 = ((ev["band"] == "1-3") & (ev["g_v1"] >= s2)).values
say(f"With the stakes thirds cut on the second model's gain instead (at {100 * s1:.2f} and {100 * s2:.2f} points on the fitting window), high-stakes calls in innings 1-3 are {int(early2.sum()):,} pitches "
    f"and the card gains {ev.loc[early2, 's_card'].sum() - ev.loc[early2, 's_obs'].sum():+.3f} on them at the second model's prices.")

if OUT:
    with open(OUT, "w", encoding="utf8") as fh:
        fh.write("\n".join(LINES) + "\n")
    print("saved", OUT)
