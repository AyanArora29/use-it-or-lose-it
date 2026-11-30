"""Checks for the RE-vs-WP result: (1) solver cycling under the RE objective (even/odd phase, damped iteration);
(2) Wharton-window reproduction: RE-units observed vs RE-policy per game (both teams) on games from Jul 16, 2026."""
import os, sys, time, numpy as np, pandas as pd
D_DIR, OURS = sys.argv[1], sys.argv[2]
DRAWS = int(sys.argv[3]) if len(sys.argv) > 3 else 60
sys.path.insert(0, os.path.join(OURS, "code", "engine")); sys.path.insert(0, os.path.join(OURS, "code", "analysis"))
from dp_fast import make_arrays, solve_fast, DMAX, HMAX
from tier1_dp_2026 import half_inning_paths

o = pd.read_parquet(f"{D_DIR}/opps_2026_with_re.parquet")
pmz = np.load(f"{D_DIR}/perception_pm_2026.npz"); SIG = {"bat": float(pmz["sigma_bat"]), "fld": float(pmz["sigma_fld"])}
PM = {s: (pmz[f"grid_{s}"], pmz[f"p_{s}"]) for s in ("bat", "fld")}
C_WP = np.load(f"{D_DIR}/dp_C_2026.npy")
hi = half_inning_paths(f"{D_DIR}/statcast_2026.parquet", set(o["game_pk"]))

def streams(gcol, seed):
    rng = np.random.default_rng(seed)
    sig = np.where(o["side"] == "bat", SIG["bat"], SIG["fld"])
    m = o["x_margin"].values + rng.standard_normal(len(o)) * sig
    p = np.where(o["side"] == "bat", np.interp(m, *PM["bat"]), np.interp(m, *PM["fld"]))
    return pd.DataFrame({"game_id": o["game_pk"].values, "team_home": o["team_home"].values, "h": o["h"].values,
                         "score_diff_home": o["sd_home"].values, "g": o[gcol].values, "p": p, "outs": o["outs"].values})
ops = []; his = []
for r in range(2):
    op_r = streams("g_re", 100 + r); op_r["game_id"] = op_r["game_id"] * 10 + r; ops.append(op_r); his.append(hi.assign(game_id=hi["game_id"] * 10 + r))
A = make_arrays(pd.concat(ops, ignore_index=True), pd.concat(his, ignore_index=True))

# (1) cycling: phases and damping
d60 = {}; V60, C60 = solve_fast(A, n_iter=60, diagnostics=d60)
d61 = {}; V61, C61 = solve_fast(A, n_iter=61, diagnostics=d61)
print(f"RE solve: 60 iters residual {d60['last_update']:.4g}; 61 iters residual {d61['last_update']:.4g}; V(2) tie first pitch: {V60[1,DMAX,2]:.4f} vs {V61[1,DMAX,2]:.4f}; max|C60-C61| = {np.abs(C60-C61).max():.4f} runs")
# damped: average successive iterates
C = np.zeros_like(C60); res_hist = []
for k in range(120):
    dd = {}; Vn, Cn = solve_fast(A, C0=C, n_iter=1, diagnostics=dd)
    Cm = 0.5 * C + 0.5 * Cn; res_hist.append(float(np.abs(Cm - C).max())); C = Cm
Vd, Cd = solve_fast(A, C0=C, n_iter=1)   # one more to get V consistent with C
print(f"damped iteration: final step {res_hist[-1]:.3g} runs after 120 half-steps (min {min(res_hist):.3g}); V(2) = {Vd[1,DMAX,2]:.4f}; max|C_damped - C60| = {np.abs(C-C60).max():.4f}, vs C61 {np.abs(C-C61).max():.4f}")
np.save(f"{D_DIR}/dp_C_RE_2026_damped.npy", C)

# (2) evaluation with the three RE C's + Wharton window
def simulate(op, Cs, D, seed=7):
    rng = np.random.default_rng(seed); rows = []
    for (gid, th), grp in op.groupby(["game_pk", "team_home"], sort=False):
        n = len(grp); x = grp["x_margin"].values; gw = grp["g"].values; gr = grp["g_re"].values; truth = grp["truth"].values.astype(bool)
        side = grp["side"].values; inn = grp["inning"].values; h = np.minimum(grp["h"].values, HMAX)
        d = (np.clip(np.where(th == 1, grp["sd_home"].values, -grp["sd_home"].values), -DMAX, DMAX) + DMAX).astype(int); outs = grp["outs"].values
        eps = rng.standard_normal((n, D)); out = [gid, th]
        for name, Cm, gg in Cs:
            tok = np.full(D, 2, dtype=np.int8); gain_w = np.zeros(D); gain_r = np.zeros(D); used = np.zeros(D); last_inn = 0
            for i in range(n):
                if inn[i] >= 10 and inn[i] != last_inn: tok = np.where(tok == 0, 1, tok)
                last_inn = max(last_inn, inn[i]); alive = tok > 0
                if not alive.any(): continue
                m = x[i] + SIG[side[i]] * eps[i]; p = np.interp(m, *PM[side[i]])
                mtv = Cm[h[i], d[i], outs[i], tok] - Cm[h[i], d[i], outs[i], np.maximum(tok - 1, 0)]
                go = (p * gg[i] > (1 - p) * mtv) & alive; win = go & truth[i]
                gain_w += np.where(win, gw[i], 0.0); gain_r += np.where(win, gr[i], 0.0); used += go
                tok = np.where(go & ~truth[i], tok - 1, tok)
            out += [gain_w.mean(), gain_r.mean(), used.mean()]
        rows.append(out)
    cols = ["game_pk", "team_home"] + [f"{n}_{k}" for n, _, _ in Cs for k in ("gw", "gr", "used")]
    return pd.DataFrame(rows, columns=cols)

Cs = [("wp", C_WP, o["g"].values), ("re60", C60, o["g_re"].values), ("re61", C61, o["g_re"].values), ("redamp", C, o["g_re"].values)]
# the g arrays above are placeholders; simulate pulls g per group from columns, so pass labels only
Cs = [("wp", C_WP, None), ("re60", C60, None), ("re61", C61, None), ("redamp", C, None)]
def sim_all(op, D):
    rng = np.random.default_rng(7); rows = []
    for (gid, th), grp in op.groupby(["game_pk", "team_home"], sort=False):
        n = len(grp); x = grp["x_margin"].values; gw = grp["g"].values; gr = grp["g_re"].values; truth = grp["truth"].values.astype(bool)
        side = grp["side"].values; inn = grp["inning"].values; h = np.minimum(grp["h"].values, HMAX)
        d = (np.clip(np.where(th == 1, grp["sd_home"].values, -grp["sd_home"].values), -DMAX, DMAX) + DMAX).astype(int); outs = grp["outs"].values
        eps = rng.standard_normal((n, D)); out = [gid, th]
        for name, Cm, _ in Cs:
            gg = gw if name == "wp" else gr
            tok = np.full(D, 2, dtype=np.int8); gain_w = np.zeros(D); gain_r = np.zeros(D); used = np.zeros(D); last_inn = 0
            for i in range(n):
                if inn[i] >= 10 and inn[i] != last_inn: tok = np.where(tok == 0, 1, tok)
                last_inn = max(last_inn, inn[i]); alive = tok > 0
                if not alive.any(): continue
                m = x[i] + SIG[side[i]] * eps[i]; p = np.interp(m, *PM[side[i]])
                mtv = Cm[h[i], d[i], outs[i], tok] - Cm[h[i], d[i], outs[i], np.maximum(tok - 1, 0)]
                go = (p * gg[i] > (1 - p) * mtv) & alive; win = go & truth[i]
                gain_w += np.where(win, gw[i], 0.0); gain_r += np.where(win, gr[i], 0.0); used += go
                tok = np.where(go & ~truth[i], tok - 1, tok)
            out += [gain_w.mean(), gain_r.mean(), used.mean()]
        rows.append(out)
    cols = ["game_pk", "team_home"] + [f"{n}_{k}" for n, _, _ in Cs for k in ("gw", "gr", "used")]
    return pd.DataFrame(rows, columns=cols)

r = sim_all(o, DRAWS)
print(f"\nFull season ({len(r):,} team-games, {DRAWS} draws):")
for n_ in ("wp", "re60", "re61", "redamp"):
    print(f"  {n_:<7} WP {r[f'{n_}_gw'].mean()*100:.3f} pp | RE {r[f'{n_}_gr'].mean():.4f} runs | used {r[f'{n_}_used'].mean():.3f}")
print(f"  WP lost by RE policy: C60 {(r.wp_gw.mean()-r.re60_gw.mean())*100:+.3f}, C61 {(r.wp_gw.mean()-r.re61_gw.mean())*100:+.3f}, damped {(r.wp_gw.mean()-r.redamp_gw.mean())*100:+.3f} pp")

# Wharton window: games on/after Jul 16 (their 983 evaluation games), RE units, both teams per game
w = o[o["game_date"] >= "2026-07-16"]
rw = sim_all(w, DRAWS)
ch = w[w["challenged"] == 1]; ng = w["game_pk"].nunique()
obs_r = (ch["g_re"] * ch["truth"]).sum() / ng
print(f"\nWharton window (games from Jul 16: {ng:,} games): observed {obs_r:.3f} runs per game (both teams); RE policy (damped C) {rw.redamp_gr.sum()/ng:.3f}; "
      f"ratio {obs_r/(rw.redamp_gr.sum()/ng):.3f}; Wharton reports 0.452 vs 0.536 (0.843) on 983 post-break games; "
      f"challenges per game: observed {len(ch)/ng:.2f}, RE policy {rw.redamp_used.sum()/ng:.2f} (Wharton 4.59 vs 6.14)")
