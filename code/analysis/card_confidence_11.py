"""How well must a player know his own confidence for the card to work?

The card policy challenges when the player's confidence that the call was wrong exceeds the card's threshold for the cell
and the number of challenges held. card_curve_08.py tested confidence = posterior + Gaussian error on the probability scale,
which also lets a player doubt calls he saw clearly (a posterior of zero becomes five or ten points half the time). This
script puts that test beside three others on the same perception draws:

  additive   confidence = posterior + s * z, clipped to [0, 1]              (card_curve_08.py; s = 0.05, 0.10, 0.20)
  log-odds   logit(confidence) = logit(posterior) + s * z                   (s = 0.25, 0.5, 1.0: about 5, 10 and 20 points
                                                                             at a 30% call, nothing at an obvious one)
  five bins  confidence rounded to the nearest of 0, 25, 50, 75, 100%       (the player cannot tell 22% from 34%)
  three bins confidence rounded to the nearest of 0, 50, 100%
  rounded    exact confidence, thresholds rounded to the nearest of 10, 25, 50, 75%
  plain      five-bin confidence against thresholds rounded up to 25, 50, 75 or 100%: challenge if the bin is at or above it

Everything else is card_curve_08.py: the 24-cell card (48 thresholds, each the median break-even of its cell), the 2026
opportunity streams, the fitted perception noise, retention and the extra-inning grant, seed 7, the same random draws for
every policy. Recovery = (card - observed) / (benchmark - observed).

Usage: python card_confidence_11.py <data_dir> <repo_dir> [draws=60] [subset=all|a|b]
"""
import os, sys, json, time, numpy as np, pandas as pd
D_DIR, OURS = sys.argv[1], sys.argv[2]; DRAWS = int(sys.argv[3]) if len(sys.argv) > 3 else 60
SUBSET = sys.argv[4] if len(sys.argv) > 4 else "all"
sys.path.insert(0, os.path.join(OURS, "code", "engine")); sys.path.insert(0, os.path.join(OURS, "code", "analysis"))
from perception_fit_2026 import add_cells
from tier1_dp_2026 import load_pm
HMAX, DMAX = 40, 6
t0 = time.time(); log = lambda m: print(f"[{time.time()-t0:5.0f}s] {m}", flush=True)
o = pd.read_parquet(f"{D_DIR}/opps_2026.parquet"); o = o[o["pos_pitcher"] == 0].copy()
fit = json.load(open(f"{D_DIR}/perception_fit_2026.json")); o, _ = add_cells(o, {k: tuple(v) for k, v in fit["lev_q"].items()})
o = o.sort_values(["game_pk", "atBatIndex", "eventIndex"]).reset_index(drop=True)
C = np.load(f"{D_DIR}/dp_C_2026.npy"); pm = load_pm(f"{D_DIR}/perception_pm_2026.npz")
SIG = {"bat": pm["bat"][2], "fld": pm["fld"][2]}
o["team_home"] = o["team_home"].astype(int)
d_idx = (np.clip(np.where(o["team_home"] == 1, o["sd_home"], -o["sd_home"]), -DMAX, DMAX) + DMAX).astype(int); hc = np.minimum(o["h"].values, HMAX)
for t in (1, 2):
    m = C[hc, d_idx, o["outs"].values, t] - C[hc, d_idx, o["outs"].values, t - 1]; o[f"mtv_t{t}"] = m; o[f"pstar_t{t}"] = np.where(o["g"] > 0, m / (o["g"] + m), 1.0)
q1, q2 = o["g"].quantile([1 / 3, 2 / 3]); o["lev_card"] = np.where(o["g"] < q1, "low", np.where(o["g"] < q2, "mid", "high"))
cols = ["inn_band", "lev_card", "cnt"]
med = o.groupby(cols)[["pstar_t1", "pstar_t2"]].median(); key = pd.MultiIndex.from_frame(o[cols])
T1 = med["pstar_t1"].reindex(key).values; T2 = med["pstar_t2"].reindex(key).values
LEVELS = np.array([0.10, 0.25, 0.50, 0.75])
nearest = lambda t: LEVELS[np.abs(t[:, None] - LEVELS[None, :]).argmin(axis=1)]
ceil4 = lambda t: np.minimum(np.ceil(t * 4 - 1e-12) / 4, 1.0).clip(0.25, 1.0)
log(f"{len(o):,} opportunities; card thresholds, two held: {np.unique(np.round(T2, 3)).size} values from {T2.min():.3f} to {T2.max():.3f}")


def simulate(policies, D, seed=7):
    """policies: name -> ('optimal',) or ('card', t1, t2, mode, s). Per team-game means of value, challenges and wins."""
    rng = np.random.default_rng(seed); val = {p: [] for p in policies}; nch = {p: 0.0 for p in policies}; nwin = {p: 0.0 for p in policies}
    x = o["x_margin"].values; g = o["g"].values; truth = o["truth"].values.astype(bool); side = o["side"].values; inn = o["inning"].values; outs = o["outs"].values
    groups = o.groupby(["game_pk", "team_home"], sort=False).indices; ng = len(groups)
    for k, ((gid, th), idx) in enumerate(groups.items()):
        idx = np.asarray(idx); n = len(idx); eps = rng.standard_normal((n, D)); z = rng.standard_normal((n, D))
        for p, spec in policies.items():
            tok = np.full(D, 2, dtype=np.int8); gain = np.zeros(D); last_inn = 0
            for j, i in enumerate(idx):
                if inn[i] >= 10 and inn[i] != last_inn: tok = np.where(tok == 0, 1, tok)
                last_inn = max(last_inn, inn[i]); alive = tok > 0
                if not alive.any(): continue
                sd = side[i]; m = x[i] + SIG[sd] * eps[j]; pp = np.interp(m, pm[sd][0], pm[sd][1])
                if spec[0] == "optimal":
                    mtv = C[hc[i], d_idx[i], outs[i], tok] - C[hc[i], d_idx[i], outs[i], np.maximum(tok - 1, 0)]; go = pp * g[i] > (1 - pp) * mtv
                else:
                    thr = np.where(tok >= 2, spec[2][i], spec[1][i]); mode, s = spec[3], spec[4]
                    if mode == "exact": go = pp > thr
                    elif mode == "add": go = np.clip(pp + s * z[j], 0, 1) > thr
                    elif mode == "logodds":
                        q = np.clip(pp, 1e-9, 1 - 1e-9); go = 1 / (1 + np.exp(-(np.log(q / (1 - q)) + s * z[j]))) > thr
                    elif mode == "bins": go = np.round(pp * s) / s > thr          # s = number of intervals: 4 -> quarters, 2 -> halves
                    elif mode == "plain": go = np.round(pp * 4) / 4 >= thr        # thr already rounded up to a quarter
                go = go & alive; win = go & truth[i]; gain += np.where(win, g[i], 0.0); tok = np.where(go & ~truth[i], tok - 1, tok)
                nch[p] += go.sum(); nwin[p] += win.sum()
            val[p].append(gain.mean())
        if (k + 1) % 1000 == 0: log(f"  {k + 1:,} of {ng:,} team-games")
    return {p: dict(value_pp=float(np.mean(v)) * 100, challenges=nch[p] / D / ng, success=nwin[p] / max(nch[p], 1)) for p, v in val.items()}


ng = o.groupby(["game_pk", "team_home"]).ngroups
obs = (o["g"] * o["challenged"] * o["truth"]).sum() / ng * 100
A = {"24 cells, exact confidence": ("card", T1, T2, "exact", 0)}
for s in (0.05, 0.10, 0.20): A[f"additive noise SD {s:.2f}"] = ("card", T1, T2, "add", s)
A["thresholds rounded to 10/25/50/75"] = ("card", nearest(T1), nearest(T2), "exact", 0)
A["confidence in three bins"] = ("card", T1, T2, "bins", 2)
B = {"24 cells, exact confidence": ("card", T1, T2, "exact", 0)}
for s in (0.25, 0.5, 1.0): B[f"log-odds noise SD {s:.2f}"] = ("card", T1, T2, "logodds", s)
B["confidence in five bins"] = ("card", T1, T2, "bins", 4)
B["plain card: five bins against quarter thresholds"] = ("card", ceil4(T1), ceil4(T2), "plain", 0)
pols = {"benchmark": ("optimal",)}
pols.update({"a": A, "b": B, "all": {**A, **B}}[SUBSET])
res = simulate(pols, DRAWS)
bench = res["benchmark"]["value_pp"]
out = {"observed": float(obs), "benchmark": bench, "draws": DRAWS, "seed": 7, "subset": SUBSET, "policies": {}}
log(f"observed {obs:.3f} pp ({o['challenged'].sum() / ng:.2f} challenges per team-game); benchmark {bench:.3f} pp ({res['benchmark']['challenges']:.2f}, success {res['benchmark']['success']*100:.0f}%), D={DRAWS}")
for name, r in res.items():
    if name == "benchmark": continue
    rec = (r["value_pp"] - obs) / (bench - obs); out["policies"][name] = dict(r, recovery=rec)
    log(f"{name:<50}: {r['value_pp']:.3f} pp; recovers {rec*100:6.1f}% of the gap; {r['challenges']:.2f} challenges per team-game, success {r['success']*100:.0f}%")
json.dump(out, open(f"{D_DIR}/card_confidence_{SUBSET}.json", "w"), indent=1, default=float)
log("done")
