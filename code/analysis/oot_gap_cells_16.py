"""oot_gap_cells_16.py - the value gap by inning band and stakes tercile on the held-out games (Sections 1 and 4.2).

Usage:  python code/analysis/oot_gap_cells_16.py <data_dir> <repo_dir> [draws=100] [out.md]

The fit and the scoring are those of oot_06.py, with the same seeds: stakes terciles, cell support, the perception model, the
posterior and the dynamic program are fit on games through July 31, 2026, and the games of August-September are scored once
with that fit frozen. oot_06.py prints the gap by inning band; this script cuts it by stakes tercile as well. The terciles
are the card's pooled thirds of the gain on the training window. The inning-band totals must match oot_06.py's
(results/2026-11-01/run_oot.log), and the script stops if the first three innings' share is not 71%.
"""
import os
import sys

import numpy as np
import pandas as pd

D_DIR, OURS = sys.argv[1], sys.argv[2]
DRAWS = int(sys.argv[3]) if len(sys.argv) > 3 else 100
OUT = sys.argv[4] if len(sys.argv) > 4 else None
sys.path.insert(0, os.path.join(OURS, "code", "engine")); sys.path.insert(0, os.path.join(OURS, "code", "analysis"))
import dp_fast as F  # noqa: E402
from dp import build_card  # noqa: E402
from perception_fit_2026 import add_cells, posterior_pm  # noqa: E402
from robustness_2026 import fit_side  # noqa: E402
from tier1_dp_2026 import half_inning_paths, simulate  # noqa: E402

LINES = []


def say(s=""):
    print(s)
    LINES.append(s)


o = pd.read_parquet(f"{D_DIR}/opps_2026.parquet"); o = o[o["pos_pitcher"] == 0].copy()
hi = half_inning_paths(f"{D_DIR}/statcast_2026.parquet", set(o["game_pk"]))
o_tr = o[o["game_date"] <= "2026-07-31"].copy(); o_te = o[o["game_date"] > "2026-07-31"].copy()
o_tr, train_q = add_cells(o_tr); o_te, _ = add_cells(o_te, train_q)
cells = {s: sorted(o_tr.loc[(o_tr["side"] == s) & (o_tr["tokens"] >= 1), "cell"].unique()) for s in ("bat", "fld")}
fits = {s: fit_side(o_tr, s, cells[s]) for s in ("bat", "fld")}
pm = {}
for s in ("bat", "fld"):
    grid, p_m = posterior_pm(o_tr.loc[o_tr["side"] == s, "x_margin"].values, fits[s]["sigma"]); pm[s] = (grid, p_m, fits[s]["sigma"])


def streams(oo, seed):
    r_ = np.random.default_rng(seed)
    sig = np.where(oo["side"] == "bat", pm["bat"][2], pm["fld"][2])
    m = oo["x_margin"].values + r_.normal(0, 1, len(oo)) * sig
    p = np.where(oo["side"] == "bat", np.interp(m, pm["bat"][0], pm["bat"][1]), np.interp(m, pm["fld"][0], pm["fld"][1]))
    op = pd.DataFrame({"season": 2026, "game_id": oo["game_pk"].values, "team_home": oo["team_home"].values, "h": oo["h"].values,
                       "score_diff_home": oo["sd_home"].values, "g": oo["g"].values, "p": p, "m": m, "outs": oo["outs"].values,
                       "x": oo["x_margin"].values, "truth": oo["truth"].values, "role": oo["side"].values, "orig": oo["orig"].values,
                       "inning": oo["inning"].values, "balls": oo["balls"].values, "strikes": oo["strikes"].values, "bases_idx": oo["bases_idx"].values,
                       "tokens_obs": oo["tokens"].values, "challenged": oo["challenged"].values, "overturned": oo["isOverturned"].values,
                       "cell": oo["cell"].values, "abi": oo["atBatIndex"].values, "evi": oo["eventIndex"].values,
                       "pa_ending": oo["pa_ending"].values})
    return op.sort_values(["game_id", "abi", "evi"]).reset_index(drop=True)


ops = [streams(o_tr, 100 + r).assign(game_id=lambda d, r=r: d["game_id"] * 10 + r) for r in range(2)]
hi_tr = hi[hi["game_id"].isin(set(o_tr["game_pk"]))]
hi_all = pd.concat([hi_tr.assign(game_id=hi_tr["game_id"] * 10 + r) for r in range(2)], ignore_index=True)
V_tr, C_tr = F.solve_fast(F.make_arrays(pd.concat(ops, ignore_index=True), hi_all), n_iter=60, diagnostics={})
op_tr = ops[0].copy(); op_tr["game_id"] = op_tr["game_id"] // 10
card, q = build_card(op_tr, C_tr)                       # q: the card's pooled stakes terciles on the training window

op = streams(o_te, 101)
r, prop = simulate(op, C_tr, pm, "optimal", D=DRAWS, seed=7, card_fn=None, fit=None)
op["prop_optimal"] = prop
n_tg = op.groupby(["game_id", "team_home"]).ngroups
op["v_ben"] = 100 * op["prop_optimal"] * op["g"] * op["truth"] / n_tg
op["v_obs"] = 100 * op["challenged"] * op["g"] * op["truth"] / n_tg
op["inn_band"] = pd.cut(op["inning"], [0, 3, 6, 8, 99], labels=["1-3", "4-6", "7-8", "9+"]).astype(str)
op["lev"] = np.where(op["g"] < q[0], "low", np.where(op["g"] < q[1], "mid", "high"))
obs, ben = op["v_obs"].sum(), op["v_ben"].sum()
gap = ben - obs
say(f"# Held-out games: fit through July 31, scored on August-September ({op['game_id'].nunique():,} games, {n_tg:,} team-games, {len(op):,} pitches, {DRAWS} draws)")
say(f"\nObserved value {obs:.3f} and benchmark value {ben:.3f} points per team-game; gap {gap:.3f}. Stakes terciles cut at {100 * q[0]:.2f} and {100 * q[1]:.2f} points (training window).")
BANDS, LEVS = ("1-3", "4-6", "7-8", "9+"), ("low", "mid", "high")
cell = op.groupby(["inn_band", "lev"])[["v_obs", "v_ben"]].sum()
d = {(ib, lev): cell.loc[(ib, lev), "v_ben"] - cell.loc[(ib, lev), "v_obs"] for ib in BANDS for lev in LEVS}
for title, f in (("Benchmark minus observed value, points per team-game", lambda x: f"{x:+.3f}"), ("Share of the gap, percent", lambda x: f"{100 * x / gap:.1f}")):
    say(f"\n## {title}\n")
    say("| Innings | Low stakes | Mid stakes | High stakes | All |")
    say("|---|---|---|---|---|")
    for ib in BANDS:
        say(f"| {ib} | " + " | ".join(f(d[(ib, lev)]) for lev in LEVS) + f" | {f(sum(d[(ib, lev)] for lev in LEVS))} |")
    say("| All | " + " | ".join(f(sum(d[(ib, lev)] for ib in BANDS)) for lev in LEVS) + f" | {f(gap)} |")
early = sum(d[("1-3", lev)] for lev in LEVS) / gap
say(f"\nThe first three innings hold {100 * early:.1f}% of the gap (oot_06.py: 71.1%); high-stakes calls in those innings hold {100 * d[('1-3', 'high')] / gap:.1f}%.")
# game-clustered interval for the high-stakes share of the first three innings, fits and draws held fixed (as in oot_06.py)
e = (op["inn_band"] == "1-3") & (op["lev"] == "high")
G = pd.DataFrame({"game_id": op["game_id"], "all": op["v_ben"] - op["v_obs"], "cell": (op["v_ben"] - op["v_obs"]) * e}).groupby("game_id").sum()
rng = np.random.default_rng(3)
pick = rng.integers(0, len(G), size=(2000, len(G)))
sh = G["cell"].values[pick].sum(axis=1) / G["all"].values[pick].sum(axis=1)
say(f"Game-clustered 95% interval for that share, fits and draws held fixed: {100 * np.percentile(sh, 2.5):.0f}% to {100 * np.percentile(sh, 97.5):.0f}%.")
assert abs(early - 0.711) < 0.0015, early
if OUT:
    with open(OUT, "w", encoding="utf8") as fh:
        fh.write("\n".join(LINES) + "\n")
    print("saved", OUT)
