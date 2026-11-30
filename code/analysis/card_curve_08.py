"""Referee pre-read objection 4: how much card is needed, how much confidence noise it tolerates, and what the stakes
classes mean in observable terms.

Cards: nested cell definitions, each cell's threshold = median break-even p* = MTV/(g + MTV) over the cell's opportunities
(build_card's method), separately for 2 and 1 challenges held:
  1 cell  : one threshold per challenges-held level (2 numbers)
  4 cells : inning band (8 numbers)
  8 cells : inning band x count class (16 numbers)
  12 cells: inning band x stakes tercile (24 numbers)
  24 cells: inning band x stakes tercile x count class (48 numbers; the published card, pooled g terciles as in build_card)
Evaluation: the paper's card policy (challenge if the posterior exceeds the threshold for the cell and tokens held) on the
2026 streams with the fitted noise, D perception draws, retention and the extra-inning grant; recovery = (card - observed) /
(benchmark - observed) with the benchmark from the same draws. Confidence noise: the simulated player's confidence is the
posterior plus Gaussian error with SD s (clipped to [0,1]) for s in {0, 0.05, 0.10, 0.20}, applied to the 24-cell card.
Observable stakes: the modal tercile by |score margin| bucket x runners on x count class, and the share of opportunities that
rule classifies correctly. Usage: python card_curve_08.py <data_dir> <repo_dir> [draws=60]
"""
import os, sys, json, time, numpy as np, pandas as pd
D_DIR, OURS = sys.argv[1], sys.argv[2]; DRAWS = int(sys.argv[3]) if len(sys.argv) > 3 else 60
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
log(f"card stakes cut points (pooled over sides, all {len(o):,} opportunities): {q1*100:.3f} and {q2*100:.3f} points")
card_defs = {"1 cell": [], "4 cells": ["inn_band"], "8 cells": ["inn_band", "cnt"], "12 cells": ["inn_band", "lev_card"], "24 cells": ["inn_band", "lev_card", "cnt"]}
thr = {}
for name, cols in card_defs.items():
    if cols:
        med = o.groupby(cols)[["pstar_t1", "pstar_t2"]].median(); key = pd.MultiIndex.from_frame(o[cols]) if len(cols) > 1 else o[cols[0]]
        t1 = med["pstar_t1"].reindex(key).values; t2 = med["pstar_t2"].reindex(key).values
    else:
        t1 = np.full(len(o), o["pstar_t1"].median()); t2 = np.full(len(o), o["pstar_t2"].median())
    thr[name] = (t1, t2)
# published card thresholds for reference (release csv; same cells but computed on the tier1 stream)
pub = pd.read_csv(f"{D_DIR}/tier1_card_2026.csv").set_index(["inn_band", "lev", "cnt"])
key = pd.MultiIndex.from_frame(o[["inn_band", "lev_card", "cnt"]].rename(columns={"lev_card": "lev"}))
thr["24 cells, published"] = (pub["pstar_t1"].reindex(key).values, pub["pstar_t2"].reindex(key).values)
log("thresholds built: " + "; ".join(f"{k}: max |diff| vs published {np.nanmax(np.abs(v[1] - thr['24 cells, published'][1])):.3f}" for k, v in thr.items() if k == "24 cells"))


def simulate(policies, noise_sd, D, seed=7):
    """policies: dict name -> ('optimal',) or ('card', t1, t2, s). Returns per team-game gain means per policy."""
    rng = np.random.default_rng(seed); res = {p: [] for p in policies}
    x = o["x_margin"].values; g = o["g"].values; truth = o["truth"].values.astype(bool); side = o["side"].values; inn = o["inning"].values; outs = o["outs"].values
    for (gid, th), idx in o.groupby(["game_pk", "team_home"], sort=False).indices.items():
        idx = np.asarray(idx); n = len(idx); eps = rng.standard_normal((n, D)); conf_noise = rng.standard_normal((n, D))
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
                    t1, t2, s = spec[1][i], spec[2][i], spec[3]
                    conf = np.clip(pp + s * conf_noise[j], 0, 1) if s > 0 else pp
                    go = conf > np.where(tok >= 2, t2, t1)
                go = go & alive; win = go & truth[i]; gain += np.where(win, g[i], 0.0); tok = np.where(go & ~truth[i], tok - 1, tok)
            res[p].append(gain.mean())
    return {p: float(np.mean(v)) * 100 for p, v in res.items()}


obs = (o["g"] * o["challenged"] * o["truth"]).sum() / o.groupby(["game_pk", "team_home"]).ngroups * 100
pols = {"benchmark": ("optimal",)}
for name, (t1, t2) in thr.items(): pols[name] = ("card", t1, t2, 0.0)
for s in (0.05, 0.10, 0.20): pols[f"24 cells, confidence noise SD {s:.2f}"] = ("card", thr["24 cells"][0], thr["24 cells"][1], s)
vals = simulate(pols, None, DRAWS)
bench = vals["benchmark"]; out = {"observed": obs, "benchmark": bench, "cut_points_pp": [float(q1 * 100), float(q2 * 100)], "draws": DRAWS, "cards": {}}
log(f"observed {obs:.3f} pp; benchmark {bench:.3f} pp (D={DRAWS})")
for name, v in vals.items():
    if name == "benchmark": continue
    rec = (v - obs) / (bench - obs); out["cards"][name] = dict(value_pp=v, recovery=rec)
    log(f"{name:<40}: {v:.3f} pp; recovers {rec*100:.1f}% of the gap")
# observable stakes: modal tercile by |margin| bucket x runners on x count class
o["margin_b"] = pd.cut(np.abs(o["sd_home"]), [-1, 1, 3, 99], labels=["0-1", "2-3", "4+"]); o["runners"] = np.where((o["on1"].notna() | o["on2"].notna() | o["on3"].notna()) & (o["bases_idx"] > 0), "on", "empty")
tab = o.groupby(["inn_band", "margin_b", "runners", "cnt"], observed=True)["lev_card"].agg(lambda s: s.value_counts().index[0]).rename("modal")
share = o.groupby(["inn_band", "margin_b", "runners", "cnt"], observed=True)["lev_card"].agg(lambda s: s.value_counts(normalize=True).iloc[0]).rename("share")
rule = pd.concat([tab, share], axis=1); correct = (o.set_index(["inn_band", "margin_b", "runners", "cnt"]).index.map(tab) == o["lev_card"].values).mean()
log(f"observable rule (inning band x |margin| bucket x runners on x count class, {len(rule)} rows) assigns the card tercile correctly for {correct*100:.1f}% of opportunities")
print(rule.reset_index().to_string())
out["observable_rule_accuracy"] = float(correct); out["observable_rule"] = rule.reset_index().astype(str).to_dict(orient="records")
json.dump(out, open(f"{D_DIR}/card_curve.json", "w"), indent=1, default=float)
log("done")
