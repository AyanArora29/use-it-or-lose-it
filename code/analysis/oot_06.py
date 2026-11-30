"""Out-of-time headline for the full paper: everything learned (leverage terciles, cell support, perception noise and
thresholds, the posterior table, the dynamic program, and the decision card) is fit on games through July 31, 2026;
August-September games are scored once, with that fit frozen. Same methodology as the published time-holdout robustness row
(robustness_2026.py), extended to the card, naive-50, per-inning and per-side decompositions, and a game-clustered bootstrap.

Also reports the in-sample full-season numbers from the same code path for the companion column, and the card's in-sample
recovery on the training window.
"""
import os, sys, time, json, numpy as np, pandas as pd
D_DIR, OURS = sys.argv[1], sys.argv[2]
DRAWS = int(sys.argv[3]) if len(sys.argv) > 3 else 100
sys.path.insert(0, os.path.join(OURS, "code", "engine")); sys.path.insert(0, os.path.join(OURS, "code", "analysis"))
import dp_fast as F
from dp import build_card, card_lookup, DMAX
from perception_fit_2026 import add_cells, fit_probit, posterior_pm
from robustness_2026 import fit_side
from tier1_dp_2026 import half_inning_paths, simulate, realized_observed
t0 = time.time()

o = pd.read_parquet(f"{D_DIR}/opps_2026.parquet"); o = o[o["pos_pitcher"] == 0].copy()
hi = half_inning_paths(f"{D_DIR}/statcast_2026.parquet", set(o["game_pk"]))
o_tr = o[o["game_date"] <= "2026-07-31"].copy(); o_te = o[o["game_date"] > "2026-07-31"].copy()
o_tr, train_q = add_cells(o_tr); o_te, _ = add_cells(o_te, train_q)
cells = {s: sorted(o_tr.loc[(o_tr["side"] == s) & (o_tr["tokens"] >= 1), "cell"].unique()) for s in ("bat", "fld")}
fits = {s: fit_side(o_tr, s, cells[s]) for s in ("bat", "fld")}
pm = {}
for s in ("bat", "fld"):
    grid, p_m = posterior_pm(o_tr.loc[o_tr["side"] == s, "x_margin"].values, fits[s]["sigma"]); pm[s] = (grid, p_m, fits[s]["sigma"])
print(f"train {o_tr.game_pk.nunique():,} games / {len(o_tr):,} opps; test {o_te.game_pk.nunique():,} games / {len(o_te):,} opps; "
      f"sigma_bat {pm['bat'][2]:.3f}, sigma_fld {pm['fld'][2]:.3f}; leverage cuts {dict((k, tuple(round(v,4) for v in q)) for k, q in train_q.items())}")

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

# DP on two training replications (as in tier1), card from replication 0
ops = [streams(o_tr, 100 + r).assign(game_id=lambda d, r=r: d["game_id"] * 10 + r) for r in range(2)]
hi_tr = hi[hi["game_id"].isin(set(o_tr["game_pk"]))]
hi_all = pd.concat([hi_tr.assign(game_id=hi_tr["game_id"] * 10 + r) for r in range(2)], ignore_index=True)
diag = {}
V_tr, C_tr = F.solve_fast(F.make_arrays(pd.concat(ops, ignore_index=True), hi_all), n_iter=60, diagnostics=diag)
print(f"training DP: {diag}; V(2) tie first pitch {V_tr[1, DMAX, 2]*100:.3f} pp (full-season published 2.476)")
op_tr = ops[0].copy(); op_tr["game_id"] = op_tr["game_id"] // 10
card, q = build_card(op_tr, C_tr); look = card_lookup(card, q)
card.to_csv(f"{D_DIR}/oot_card_train_2026.csv", index=False)
np.save(f"{D_DIR}/oot_C_train_2026.npy", C_tr)

def score(op, label, D):
    obs = realized_observed(op, "truth"); n = len(obs)
    out = {"observed": obs}
    for pol in ("optimal", "card", "naive50", "oracle"):
        r, prop = simulate(op, C_tr, pm, pol, D=D if pol != "oracle" else 1, seed=7, card_fn=look, fit=None)
        out[pol] = r
        if pol == "optimal":
            op["prop_optimal"] = prop
    g = {k: v["gain"].mean() * 100 for k, v in out.items()}
    u = {k: v["used"].mean() for k, v in out.items()}
    sr = {k: v["succ"].sum() / max(v["used"].sum(), 1e-9) for k, v in out.items()}
    print(f"\n== {label}: {n:,} team-games, {D} draws ==")
    for k in ("observed", "optimal", "card", "naive50", "oracle"):
        print(f"  {k:<9} {g[k]:.3f} pp | used {u[k]:.3f} | success {sr[k]:.3f}")
    gap = g["optimal"] - g["observed"]
    print(f"  capture observed/optimal = {g['observed']/g['optimal']:.3f}; card recovers {(g['card']-g['observed'])/gap*100:.1f}% of the gap; optimal/oracle = {g['optimal']/g['oracle']:.3f}")
    # game-clustered bootstrap (fits and policy draws fixed)
    m = out["observed"].merge(out["optimal"][["game_id", "team_home", "gain"]], on=["game_id", "team_home"], suffixes=("_obs", "_opt")) \
                       .merge(out["card"][["game_id", "team_home", "gain"]].rename(columns={"gain": "gain_card"}), on=["game_id", "team_home"])
    G = m.groupby("game_id")[["gain_obs", "gain_opt", "gain_card"]].sum(); rng = np.random.default_rng(3); caps = []; cards = []
    for _ in range(2000):
        smp = G.sample(len(G), replace=True, random_state=int(rng.integers(1e9)))
        caps.append(smp.gain_obs.sum() / smp.gain_opt.sum()); cards.append((smp.gain_card.sum() - smp.gain_obs.sum()) / (smp.gain_opt.sum() - smp.gain_obs.sum()))
    print(f"  95% game bootstrap: capture [{np.percentile(caps,2.5):.3f}, {np.percentile(caps,97.5):.3f}]; card share of gap [{np.percentile(cards,2.5)*100:.1f}%, {np.percentile(cards,97.5)*100:.1f}%]")
    return out, g

# test window (the headline)
op_te = streams(o_te, 101)
out_te, g_te = score(op_te, "Out of time: fit through Jul 31, scored on Aug-Sep", DRAWS)
# training window in-sample (card recovery reference)
out_tr, g_tr = score(op_tr, "Training window in sample (through Jul 31)", max(DRAWS // 2, 30))

# decompositions on the test window: missed value by inning band and by side/role, optimal vs observed
op = op_te
mtv = C_tr[np.minimum(op["h"].values, F.HMAX), (np.clip(np.where(op["team_home"] == 1, op["score_diff_home"], -op["score_diff_home"]), -DMAX, DMAX) + DMAX).astype(int), op["outs"].values, :]
n_tg = op.groupby(["game_id", "team_home"]).ngroups
op["val_opt"] = op["prop_optimal"] * op["g"] * op["truth"]
op["val_obs"] = op["challenged"] * op["g"] * op["truth"]
op["inn_band"] = pd.cut(op["inning"], [0, 3, 6, 8, 99], labels=["1-3", "4-6", "7-8", "9+"])
dec = op.groupby("inn_band", observed=True)[["val_opt", "val_obs"]].sum() * 100 / n_tg
dec["missed"] = dec["val_opt"] - dec["val_obs"]; dec["share_of_missed"] = dec["missed"] / dec["missed"].sum()
print("\nTest window, value per team-game (pp) by inning band:\n" + dec.round(3).to_string())
# role: batter vs catcher vs pitcher for observed (challenger role) and side for optimal
role = np.where(op["role"] == "bat", "batter", "fielders")
dec2 = pd.DataFrame({"side": role, "val_opt": op["val_opt"], "val_obs": op["val_obs"]}).groupby("side")[["val_opt", "val_obs"]].sum() * 100 / n_tg
dec2["missed"] = dec2["val_opt"] - dec2["val_obs"]; dec2["share_of_missed"] = dec2["missed"] / dec2["missed"].sum()
print("\nTest window, by side (batting vs fielding):\n" + dec2.round(3).to_string())
ch = o_te[o_te["challenged"] == 1]
print("\nObserved challenges by role on the test window: " + "; ".join(f"{r}: n={len(d)}, overturn {d['truth'].mean():.3f}, value {(d['g']*d['truth']).sum()*100/n_tg:.3f} pp" for r, d in ch.groupby("role")))
json.dump({"test": g_te, "train": g_tr, "sigma": {s: pm[s][2] for s in pm}, "lev_q": {k: [float(x) for x in v] for k, v in train_q.items()},
           "n_train_games": int(o_tr.game_pk.nunique()), "n_test_games": int(o_te.game_pk.nunique())}, open(f"{D_DIR}/oot_summary_2026.json", "w"), indent=1)
print(f"\nRuntime {time.time()-t0:.0f}s")
