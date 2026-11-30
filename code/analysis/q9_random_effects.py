"""Q9. Robustness row: perception fit with participant and team random intercepts.

Model per side: P(challenge | x, cell, participant, team) = Phi(a x + b_cell + u_participant + v_team),
u ~ N(0, s2_u), v ~ N(0, s2_v). Fitted by penalized maximum likelihood with a Laplace (PQL-type) update of the
variance components: iterate (i) fit a, b, u, v with penalties ||u||^2/(2 s2_u) + ||v||^2/(2 s2_v); (ii) update
s2 = mean(u_i^2 + 1/(I_i + 1/s2)), I_i the observed Fisher information for intercept i. Noise scale sigma = 1/a.
Dispersion of a random effect in inches = sqrt(s2) * sigma (threshold units).

Participants: batting side = batter; fielding side = catcher (fielder_2 from the Statcast file), and two variants:
catcher + pitcher as crossed effects, and the pitcher-catcher pair (battery) as one effect.

Checks: 5-fold cross-validated log-loss grouped by game (unseen participants get u = 0), compared with the pooled
probit and with the published cell + player fixed-effects fit (players with >= 5 challenges, the rest pooled).
Capture is re-run with the random-effects noise scales through robustness_2026.run_variant (DP re-solved).

Usage: python q9_random_effects.py <data_dir> <repo_dir>
"""
import os, sys, time, json, numpy as np, pandas as pd
from scipy.optimize import minimize
from scipy.stats import norm
D_DIR, OURS = sys.argv[1], sys.argv[2]
sys.path.insert(0, os.path.join(OURS, "code", "engine")); sys.path.insert(0, os.path.join(OURS, "code", "analysis"))
from perception_fit_2026 import add_cells, fit_probit, fit_twoway, posterior_pm
from robustness_2026 import run_variant
from tier1_dp_2026 import half_inning_paths
t0 = time.time()
def log(msg): print(f"[{time.time()-t0:6.0f}s] {msg}", flush=True)

o = pd.read_parquet(f"{D_DIR}/opps_2026.parquet"); o = o[o["pos_pitcher"] == 0].copy()
sc = pd.read_parquet(f"{D_DIR}/statcast_2026.parquet", columns=["game_pk", "at_bat_number", "pitch_number", "fielder_2"])
o = o.merge(sc, on=["game_pk", "at_bat_number", "pitch_number"], how="left")
assert o["fielder_2"].notna().all()
fit = json.load(open(f"{D_DIR}/perception_fit_2026.json"))
o, lev_q = add_cells(o, {k: tuple(v) for k, v in fit["lev_q"].items()})
o["team"] = np.where(o["team_home"] == 1, o["home_team"], o["away_team"])
o["battery"] = o["pitcher"].astype(str) + "_" + o["fielder_2"].astype(int).astype(str)
log(f"loaded {len(o):,} eligible opportunities")


def codes(v):
    u, idx = np.unique(v, return_inverse=True); return idx.astype(int), len(u)


def fit_penalized(x, y, ci, nc, groups, s2, theta0=None, maxiter=3000):
    """groups: list of (idx, n). s2: list of variance components (z units). Returns a, b, [u_k], theta, nll(no penalty)."""
    sizes = [n for _, n in groups]; offs = np.cumsum([1 + nc] + sizes)
    lam = [1 / (2 * s) for s in s2]
    def unpack(th):
        a = np.exp(th[0]); b = th[1:1 + nc]; us = [th[offs[k]:offs[k + 1]] for k in range(len(groups))]; return a, b, us
    def z_of(th):
        a, b, us = unpack(th); z = a * x + b[ci]
        for (idx, _), u in zip(groups, us): z = z + u[idx]
        return a, b, us, z
    def nll(th):
        a, b, us, z = z_of(th); P = np.clip(norm.cdf(z), 1e-12, 1 - 1e-12)
        return -(y * np.log(P) + (1 - y) * np.log(1 - P)).sum() + sum(l * (u ** 2).sum() for l, u in zip(lam, us))
    def grad(th):
        a, b, us, z = z_of(th); Phi = norm.cdf(z); phi = norm.pdf(z); P = np.clip(Phi, 1e-12, 1 - 1e-12)
        gz = (y / P - (1 - y) / (1 - P)) * phi
        parts = [[(gz * x).sum() * a], np.bincount(ci, weights=gz, minlength=nc)]
        for (idx, n), u, l in zip(groups, us, lam): parts.append(np.bincount(idx, weights=gz, minlength=n) - 2 * l * u)
        return -np.concatenate(parts)
    th0 = theta0 if theta0 is not None else np.concatenate([[np.log(0.4)], np.full(nc, -1.5), np.zeros(sum(sizes))])
    r = minimize(nll, th0, jac=grad, method="L-BFGS-B", options={"maxiter": maxiter})
    a, b, us, z = z_of(r.x); P = np.clip(norm.cdf(z), 1e-12, 1 - 1e-12)
    pure = -(y * np.log(P) + (1 - y) * np.log(1 - P)).sum()
    phi = norm.pdf(z); w = phi ** 2 / (P * (1 - P))
    info = [np.bincount(idx, weights=w, minlength=n) for idx, n in groups]
    return dict(a=a, b=b, us=us, theta=r.x, nll=float(pure), info=info, ok=bool(r.success), z=z)


def fit_re(x, y, ci, nc, groups, s2_init=None, tol=2e-3, max_it=15):
    s2 = list(s2_init) if s2_init is not None else [0.05] * len(groups)
    th = None; hist = []
    for it in range(max_it):
        f = fit_penalized(x, y, ci, nc, groups, s2, theta0=th); th = f["theta"]
        new = [float(np.mean(u ** 2 + 1 / (I + 1 / s))) for u, I, s in zip(f["us"], f["info"], s2)]
        hist.append((it, [round(v, 5) for v in new], round(1 / f["a"], 4)))
        done = all(abs(n - s) <= tol * max(s, 1e-6) for n, s in zip(new, s2)); s2 = new
        if done: break
    f = fit_penalized(x, y, ci, nc, groups, s2, theta0=th)
    f["s2"] = s2; f["sigma"] = 1 / f["a"]; f["iters"] = len(hist); f["hist"] = hist
    return f


def cv_logloss(x, y, ci, nc, fold, kind, groups=None, s2=None, fe_idx=None, fe_n=None):
    ll = 0.0
    for k in range(5):
        tr = fold != k; te = ~tr
        if kind == "pooled":
            f = fit_probit(x[tr], y[tr], ci[tr], nc); z = (x[te] - f["tau"][ci[te]]) / f["sigma"]
        elif kind == "fe":
            sig, b, d, _, _ = fit_twoway(x[tr], y[tr], ci[tr], nc, fe_idx[tr], fe_n); z = x[te] / sig + b[ci[te]] + d[fe_idx[te]]
        else:
            # random effects at fixed variance components; a group unseen in training keeps u = 0
            f = fit_penalized(x[tr], y[tr], ci[tr], nc, [(g[tr], n) for g, n in groups], s2)
            z = f["a"] * x[te] + f["b"][ci[te]]
            seen = [np.bincount(g[tr], minlength=n) > 0 for g, n in groups]
            for (g, n), u, sn in zip(groups, f["us"], seen): z = z + np.where(sn[g[te]], u[g[te]], 0.0)
        P = np.clip(norm.cdf(z), 1e-12, 1 - 1e-12); ll += -(y[te] * np.log(P) + (1 - y[te]) * np.log(1 - P)).sum()
    return float(ll / len(x))


results = {"models": {}}; sig_main = {}; sig_batt = {}
for side in ("bat", "fld"):
    s = o[(o["side"] == side) & (o["tokens"] >= 1)].copy()
    cells = sorted(s["cell"].unique()); cidx = {c: i for i, c in enumerate(cells)}; nc = len(cells)
    x = s["x_margin"].values.astype(float); y = s["challenged"].values.astype(float); ci = s["cell"].map(cidx).values.astype(int)
    ti, nt = codes(s["team"].values)
    part_col = "batter" if side == "bat" else "fielder_2"
    pi_, npart = codes(s[part_col].values)
    games = s["game_pk"].values; ug = np.unique(games); rng = np.random.default_rng(9); rng.shuffle(ug)
    fmap = {g: i % 5 for i, g in enumerate(ug)}; fold = np.array([fmap[g] for g in games])
    f_pool = fit_probit(x, y, ci, nc)
    # published-style fixed effects: participants with >= 5 challenges, the rest pooled
    nch = pd.Series(y).groupby(s[part_col].values).sum(); keep = set(nch[nch >= 5].index)
    pg = np.array([p if p in keep else -1 for p in s[part_col].values]); fe_idx, fe_n = codes(pg)
    sig_fe, _, d_fe, nll_fe, _ = fit_twoway(x, y, ci, nc, fe_idx, fe_n)

    specs = {"participant+team": [(pi_, npart), (ti, nt)]}
    if side == "fld":
        pit, npit = codes(s["pitcher"].values); bat_i, nbat = codes(s["battery"].values)
        specs["catcher+pitcher+team"] = [(pi_, npart), (pit, npit), (ti, nt)]
        specs["battery+team"] = [(bat_i, nbat), (ti, nt)]
    side_res = dict(n=int(len(x)), cells=nc, participants=int(npart), teams=int(nt), sigma_pooled=float(f_pool["sigma"]), nll_pooled=float(f_pool["nll"]),
                    sigma_fe=float(sig_fe), fe_groups=int(fe_n - 1), sd_fe_in=float(np.std(d_fe[1:]) * sig_fe), nll_fe=float(nll_fe), models={})
    log(f"[{side}] n={len(x):,} cells={nc} participants={npart} teams={nt}; pooled sigma {f_pool['sigma']:.3f}; FE(>=5) sigma {sig_fe:.3f} ({fe_n-1} groups)")
    for name, groups in specs.items():
        f = fit_re(x, y, ci, nc, groups)
        labels = name.split("+")
        comp = {lab: dict(levels=int(n), s2_z=float(s2), sd_in=float(np.sqrt(s2) * f["sigma"]), sd_shrunk_in=float(np.std(u) * f["sigma"]))
                for lab, (idx, n), s2, u in zip(labels, groups, f["s2"], f["us"])}
        side_res["models"][name] = dict(sigma=float(f["sigma"]), nll=f["nll"], iters=f["iters"], converged=f["ok"], components=comp, hist=f["hist"])
        log(f"[{side}] RE {name}: sigma {f['sigma']:.3f} in; " + "; ".join(f"{k}: SD {v['sd_in']:.2f} in ({v['levels']} levels)" for k, v in comp.items()) +
            f"; nll {f['nll']:.1f}; {f['iters']} outer iterations; converged {f['ok']}")
        if name == "participant+team": sig_main[side] = float(f["sigma"]); s2_main = f["s2"]; groups_main = groups
        if name == "battery+team": sig_batt[side] = float(f["sigma"])
    if side == "bat": sig_batt["bat"] = sig_main["bat"]
    # cross-validated log-loss (grouped by game)
    cvp = cv_logloss(x, y, ci, nc, fold, "pooled"); cvf = cv_logloss(x, y, ci, nc, fold, "fe", fe_idx=fe_idx, fe_n=fe_n)
    cvr = cv_logloss(x, y, ci, nc, fold, "re", groups=groups_main, s2=s2_main)
    side_res.update(cv_logloss_pooled=cvp, cv_logloss_fe=cvf, cv_logloss_re=cvr)
    log(f"[{side}] 5-fold CV log-loss per opportunity: pooled {cvp:.5f}, FE(>=5) {cvf:.5f}, RE participant+team {cvr:.5f}")
    results["models"][side] = side_res

# capture with the random-effects noise scales (DP re-solved; same code path as the published robustness rows)
hi = half_inning_paths(f"{D_DIR}/statcast_2026.parquet", set(o["game_pk"]))
rows = []
for label, sig in (("sigma from cell + participant + team random intercepts (batter; catcher)", sig_main),
                   ("sigma from cell + battery + team random intercepts (fielding side: pitcher-catcher pair)", sig_batt)):
    pm = {}
    for side in ("bat", "fld"):
        grid_, p_m = posterior_pm(o.loc[o["side"] == side, "x_margin"].values, sig[side]); pm[side] = (grid_, p_m, sig[side])
    row = run_variant(o, hi, "g", pm, label, seed=100, notes=f"sigma_bat={sig['bat']:.2f}, sigma_fld={sig['fld']:.2f}")
    row = {k: (float(v) if isinstance(v, (int, float, np.floating, np.integer)) else v) for k, v in row.items()}
    log(f"capture row: {row['variant']}: obs {row['obs_pp']:.3f} opt {row['opt_pp']:.3f} capture {row['capture']:.4f} oracle {row['oracle_pp']:.3f}")
    rows.append(row)
results["capture_rows"] = rows
pd.DataFrame(rows).to_csv(f"{D_DIR}/q9_capture_rows.csv", index=False)
json.dump(results, open(f"{D_DIR}/q9_random_effects.json", "w"), indent=1, default=float)
log("done")
