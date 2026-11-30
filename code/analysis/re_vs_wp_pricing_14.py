"""Run expectancy against win probability as the challenge objective: three further checks on re_vs_wp_04.py.

1. Pricing. re_vs_wp_04.py measures what the run-expectancy policy gives up with the primary win-probability cube. Here the
   same decisions are also valued with the direct count-level cube (g_v1 in opps_2026.parquet), and a third policy, the
   win-probability policy re-solved under the direct cube's gains, is valued both ways.
2. Where the run-expectancy policy's extra challenges are, by run margin and inning.
3. Out of time. Both policies are fit on games through July 31, 2026 and scored once on August-September with the same
   perception draws: the perception fit and the win-probability continuation values are those of oot_06.py, and the
   run-expectancy program is re-solved here on training streams built the same way.

Every policy in a window sees the same perception draws (seed 7). Intervals resample whole games with the fits held fixed.

Needs in <data_dir>: statcast_2026.parquet, perception_pm_2026.npz, dp_C_2026.npy; the outputs of re_vs_wp_04.py
(opps_2026_with_re.parquet, dp_C_RE_2026.npy) and of oot_06.py (oot_C_train_2026.npy, oot_summary_2026.json).
Usage: python re_vs_wp_pricing_14.py <data_dir> <repo_dir> [draws=100]
Writes re_vs_wp_pricing.json to <data_dir>.
"""
import os, sys, json, time, numpy as np, pandas as pd
D_DIR, OURS = sys.argv[1], sys.argv[2]
DRAWS = int(sys.argv[3]) if len(sys.argv) > 3 else 100
sys.path.insert(0, os.path.join(OURS, "code", "engine")); sys.path.insert(0, os.path.join(OURS, "code", "analysis"))
from dp_fast import make_arrays, solve_fast, DMAX, HMAX   # noqa
from tier1_dp_2026 import half_inning_paths               # noqa
from perception_fit_2026 import posterior_pm              # noqa
t0 = time.time(); log = lambda m: print(f"[{time.time()-t0:5.0f}s] {m}", flush=True)
VALS = ["g", "g_v1", "g_re"]                      # primary cube, direct count-level cube, run expectancy
UNIT = {"g": 100.0, "g_v1": 100.0, "g_re": 1.0}   # win-probability gains are reported in points
MARGIN = ["tie", "1 run", "2-3 runs", "4+ runs"]

o = pd.read_parquet(f"{D_DIR}/opps_2026_with_re.parquet")
o = o.sort_values(["game_pk", "atBatIndex", "eventIndex"]).reset_index(drop=True)
hi = half_inning_paths(f"{D_DIR}/statcast_2026.parquet", set(o["game_pk"]))
log(f"{len(o):,} opportunities, {o['game_pk'].nunique():,} games; corr(g, g_v1) = {np.corrcoef(o['g'], o['g_v1'])[0, 1]:.3f}")


def solve(op, gain, pm, sig, games=None):
    """The dynamic program of the paper on two perception streams (seeds 100 and 101), deciding on the column `gain`."""
    ops, his = [], []; hh = hi if games is None else hi[hi["game_id"].isin(games)]
    for r in range(2):
        rng = np.random.default_rng(100 + r)
        s = np.where(op["side"] == "bat", sig["bat"], sig["fld"]); m = op["x_margin"].values + rng.standard_normal(len(op)) * s
        p = np.where(op["side"] == "bat", np.interp(m, *pm["bat"]), np.interp(m, *pm["fld"]))
        ops.append(pd.DataFrame({"game_id": op["game_pk"].values * 10 + r, "team_home": op["team_home"].values, "h": op["h"].values,
                                 "score_diff_home": op["sd_home"].values, "g": op[gain].values, "p": p, "outs": op["outs"].values}))
        his.append(hh.assign(game_id=hh["game_id"] * 10 + r))
    diag = {}; V, C = solve_fast(make_arrays(pd.concat(ops, ignore_index=True), pd.concat(his, ignore_index=True)), n_iter=60, diagnostics=diag)
    return C, diag


def simulate(op, pols, pm, sig, D, seed=7):
    """pols: [(name, continuation values, column of the gain the policy decides on)]. Per team-game means over the draws of the
    gain under each valuation, challenges and wins; and challenges by margin class (rows) and inning 1-8 or 9+ (columns)."""
    rng = np.random.default_rng(seed); rows = []; where = np.zeros((len(pols), 4, 2))
    for (gid, th), grp in op.groupby(["game_pk", "team_home"], sort=False):
        n = len(grp); x = grp["x_margin"].values; truth = grp["truth"].values.astype(bool); side = grp["side"].values; inn = grp["inning"].values
        h = np.minimum(grp["h"].values, HMAX); d = (np.clip(np.where(th == 1, grp["sd_home"].values, -grp["sd_home"].values), -DMAX, DMAX) + DMAX).astype(int)
        outs = grp["outs"].values; val = {k: grp[k].values for k in VALS}
        mcl = np.digitize(np.abs(grp["sd_home"].values), [1, 2, 4]); late = (inn >= 9).astype(int)
        eps = rng.standard_normal((n, D)); rec = [gid, th]
        for a, (name, Cm, col) in enumerate(pols):
            dec = grp[col].values; tok = np.full(D, 2, dtype=np.int8); gain = {k: np.zeros(D) for k in VALS}; used = np.zeros(D); succ = np.zeros(D); last_inn = 0
            for i in range(n):
                if inn[i] >= 10 and inn[i] != last_inn: tok = np.where(tok == 0, 1, tok)
                last_inn = max(last_inn, inn[i]); alive = tok > 0
                if not alive.any(): continue
                p = np.interp(x[i] + sig[side[i]] * eps[i], *pm[side[i]])
                mtv = Cm[h[i], d[i], outs[i], tok] - Cm[h[i], d[i], outs[i], np.maximum(tok - 1, 0)]
                go = (p * dec[i] > (1 - p) * mtv) & alive; k = go.sum()
                if not k: continue
                used += go; where[a, mcl[i], late[i]] += k / D
                if truth[i]:
                    succ += go
                    for v in VALS: gain[v] += go * val[v][i]
                else:
                    tok = np.where(go, tok - 1, tok)
            rec += [gain[v].mean() for v in VALS] + [used.mean(), succ.mean()]
        rows.append(rec)
    cols = ["game_pk", "team_home"] + [f"{name}|{c}" for name, _, _ in pols for c in VALS + ["used", "succ"]]
    return pd.DataFrame(rows, columns=cols), where


def report(label, op, pols, pm, sig, D, boot, pairs):
    r, where = simulate(op, pols, pm, sig, D); ntg = len(r); names = [p[0] for p in pols]
    ch = op[op["challenged"] == 1]; obs = {v: float((ch[v] * ch["truth"]).sum() / ntg * UNIT[v]) for v in VALS}
    out = {"label": label, "draws": D, "team_games": ntg, "games": int(op["game_pk"].nunique()), "observed": obs, "policies": {}, "differences": {}}
    log(f"== {label}: {out['games']:,} games, {ntg:,} team-games, {D} draws ==")
    log(f"   {'observed challenges':<46} primary {obs['g']:.3f} | direct {obs['g_v1']:.3f} | runs {obs['g_re']:.4f}")
    for nm in names:
        v = {c: float(r[f"{nm}|{c}"].mean() * UNIT[c]) for c in VALS}; used = float(r[f"{nm}|used"].mean()); succ = float(r[f"{nm}|succ"].sum() / r[f"{nm}|used"].sum())
        out["policies"][nm] = {"primary": v["g"], "direct": v["g_v1"], "runs": v["g_re"], "challenges": used, "success": succ}
        log(f"   {nm:<46} primary {v['g']:.3f} | direct {v['g_v1']:.3f} | runs {v['g_re']:.4f} | {used:.2f} challenges, success {succ*100:.0f}%")
    G = r.groupby("game_pk").sum(numeric_only=True); rng = np.random.default_rng(5); idx = rng.integers(0, len(G), size=(boot, len(G)))
    for a, b in pairs:
        for c, tag in (("g", "primary"), ("g_v1", "direct")):
            dcol = (G[f"{a}|{c}"] - G[f"{b}|{c}"]).values; pt = dcol.sum() / ntg * 100; bs = dcol[idx].sum(1) / ntg * 100; lo, hi_ = np.percentile(bs, [2.5, 97.5])
            share = pt / (out["policies"][names[0]]["primary" if c == "g" else "direct"] - obs[c]) * 100
            out["differences"][f"{a} minus {b}, {tag} valuation"] = {"points": float(pt), "ci": [float(lo), float(hi_)], "share_of_the_gap_between_the_first_policy_and_observed_percent": float(share)}
            log(f"   {a} minus {b}, {tag} valuation: {pt:+.3f} points [{lo:+.3f}, {hi_:+.3f}]; {share:.1f}% of the gap between {names[0]} and observed at that valuation")
    return out, where, names


res = {}
# ---------- full season, in sample -------------------------------------------------------------------------------------------
pmz = np.load(f"{D_DIR}/perception_pm_2026.npz"); SIG = {"bat": float(pmz["sigma_bat"]), "fld": float(pmz["sigma_fld"])}
PM = {s: (pmz[f"grid_{s}"], pmz[f"p_{s}"]) for s in ("bat", "fld")}
C_WP = np.load(f"{D_DIR}/dp_C_2026.npy"); C_RE = np.load(f"{D_DIR}/dp_C_RE_2026.npy")
C_V1, diag = solve(o, "g_v1", PM, SIG); log(f"win-probability program re-solved with the direct count-level gains: {diag}")
pols = [("win policy, primary cube", C_WP, "g"), ("run-expectancy policy", C_RE, "g_re"), ("win policy, direct cube", C_V1, "g_v1")]
res["full"], where, names = report("Full season, in sample", o, pols, PM, SIG, DRAWS, 2000,
                                   [("win policy, primary cube", "run-expectancy policy"), ("win policy, direct cube", "run-expectancy policy")])
wp, re_ = where[0], where[1]; extra = re_.sum() - wp.sum(); ntg = res["full"]["team_games"]
log(f"   challenges per team-game: win policy {wp.sum()/ntg:.3f}, run-expectancy policy {re_.sum()/ntg:.3f}, net extra {extra/ntg:.3f}")
w = {"net_extra_per_team_game": float(extra / ntg), "by_margin": {}, "ninth_or_later_margin_4_plus_share_of_net_extra": float((re_[3, 1] - wp[3, 1]) / extra)}
for k, nm in enumerate(MARGIN):
    w["by_margin"][nm] = {"win_policy": float(wp[k].sum() / ntg), "run_policy": float(re_[k].sum() / ntg), "share_of_net_extra": float((re_[k].sum() - wp[k].sum()) / extra)}
    log(f"   margin {nm:<9}: win policy {wp[k].sum()/ntg:.3f}, run-expectancy policy {re_[k].sum()/ntg:.3f} per team-game; {(re_[k].sum()-wp[k].sum())/extra*100:6.1f}% of the net extra challenges")
log(f"   ninth inning or later with a margin of four or more: {w['ninth_or_later_margin_4_plus_share_of_net_extra']*100:.1f}% of the net extra challenges")
res["full"]["where_the_extra_run_expectancy_challenges_are"] = w

# ---------- out of time: fit through July 31, scored on August-September ----------------------------------------------------
S = json.load(open(f"{D_DIR}/oot_summary_2026.json")); C_tr = np.load(f"{D_DIR}/oot_C_train_2026.npy")
tr = o[o["game_date"] <= "2026-07-31"]; te = o[o["game_date"] > "2026-07-31"]
pm_tr = {s: posterior_pm(tr.loc[tr["side"] == s, "x_margin"].values, S["sigma"][s]) for s in ("bat", "fld")}
C_RE_tr, diag = solve(tr, "g_re", pm_tr, S["sigma"], games=set(tr["game_pk"])); log(f"run-expectancy program solved on {tr['game_pk'].nunique():,} training games: {diag}")
pols = [("win policy, primary cube", C_tr, "g"), ("run-expectancy policy", C_RE_tr, "g_re")]
res["oot"], _, _ = report("Out of time: fit through July 31, scored on August-September", te, pols, pm_tr, S["sigma"], DRAWS, 3000,
                          [("win policy, primary cube", "run-expectancy policy")])
json.dump(res, open(f"{D_DIR}/re_vs_wp_pricing.json", "w"), indent=1)
log("done")
