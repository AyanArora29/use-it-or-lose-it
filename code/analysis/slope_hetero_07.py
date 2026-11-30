"""Referee pre-read objection 1 (v): does the decision-noise scale differ by inning band or by stakes tercile?
Probit P = Phi(a_g x + b_cell) with a separate slope a_g per group g (inning band, or stakes tercile), cell thresholds as in
the published fit; LR test against the common-scale fit. Scales in inches = 1/a_g. Usage: python slope_hetero_07.py <data_dir> <repo_dir>"""
import os, sys, json, numpy as np, pandas as pd
from scipy.optimize import minimize
from scipy.stats import norm, chi2
D_DIR, OURS = sys.argv[1], sys.argv[2]
sys.path.insert(0, os.path.join(OURS, "code", "engine")); sys.path.insert(0, os.path.join(OURS, "code", "analysis"))
from perception_fit_2026 import add_cells, fit_probit
o = pd.read_parquet(f"{D_DIR}/opps_2026.parquet"); o = o[o["pos_pitcher"] == 0].copy()
fit = json.load(open(f"{D_DIR}/perception_fit_2026.json")); o, _ = add_cells(o, {k: tuple(v) for k, v in fit["lev_q"].items()})

def fit_group_slopes(x, y, ci, nc, gi, ng):
    def unpack(th): return np.exp(th[:ng]), th[ng:]
    def nll(th):
        a, b = unpack(th); z = a[gi] * x + b[ci]; P = np.clip(norm.cdf(z), 1e-12, 1 - 1e-12); return -(y * np.log(P) + (1 - y) * np.log(1 - P)).sum()
    def grad(th):
        a, b = unpack(th); z = a[gi] * x + b[ci]; P = np.clip(norm.cdf(z), 1e-12, 1 - 1e-12); gz = (y / P - (1 - y) / (1 - P)) * norm.pdf(z)
        return -np.concatenate([np.bincount(gi, weights=gz * x, minlength=ng) * a, np.bincount(ci, weights=gz, minlength=nc)])
    th0 = np.concatenate([np.full(ng, np.log(0.4)), np.full(nc, -1.5)])
    r = minimize(nll, th0, jac=grad, method="L-BFGS-B", options={"maxiter": 4000}); a, b = unpack(r.x); return 1 / a, r.fun, r.success

out = {}
for side in ("bat", "fld"):
    s = o[(o["side"] == side) & (o["tokens"] >= 1)]
    cells = sorted(s["cell"].unique()); cidx = {c: i for i, c in enumerate(cells)}
    x = s["x_margin"].values.astype(float); y = s["challenged"].values.astype(float); ci = s["cell"].map(cidx).values.astype(int)
    f0 = fit_probit(x, y, ci, len(cells)); out[side] = {"pooled_sigma": float(f0["sigma"]), "nll0": float(f0["nll"])}
    for grp, col in (("inning band", "inn_band"), ("stakes tercile", "lev"), ("challenges held", "tok"), ("count class", "cnt")):
        labs = sorted(s[col].unique()); gi = s[col].map({l: i for i, l in enumerate(labs)}).values.astype(int)
        sig, nll1, ok = fit_group_slopes(x, y, ci, len(cells), gi, len(labs)); lr = 2 * (f0["nll"] - nll1); p = 1 - chi2.cdf(lr, len(labs) - 1)
        out[side][grp] = dict(labels=labs, sigma=[float(v) for v in sig], lr=float(lr), df=len(labs) - 1, p=float(p))
        print(f"[{side}] scale by {grp}: " + ", ".join(f"{l} {v:.2f}" for l, v in zip(labs, sig)) + f" in (common {f0['sigma']:.2f}); LR {lr:.1f} on {len(labs)-1} df, p = {p:.3g}; converged {ok}")
json.dump(out, open(f"{D_DIR}/slope_heterogeneity.json", "w"), indent=1)
