"""Q9 check: run the variance-component iteration to a tighter tolerance (max 80 outer iterations) for the main models.

Usage: python code/analysis/q9b_converge.py <data_dir> <repo_dir>   (same arguments as q9_random_effects.py; writes <data_dir>/q9b_converged.json)
"""
import os, sys, re, json, numpy as np, pandas as pd
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "q9_random_effects.py")).read()
# reuse the function definitions and the data loading block, not the model loop
head = src.split("results = {\"models\": {}}")[0]
exec(head)
out = {}
for side, part_col in (("bat", "batter"), ("fld", "fielder_2")):
    s = o[(o["side"] == side) & (o["tokens"] >= 1)].copy()
    cells = sorted(s["cell"].unique()); cidx = {c: i for i, c in enumerate(cells)}; nc = len(cells)
    x = s["x_margin"].values.astype(float); y = s["challenged"].values.astype(float); ci = s["cell"].map(cidx).values.astype(int)
    ti, nt = codes(s["team"].values); pi_, npart = codes(s[part_col].values)
    specs = {"participant+team": [(pi_, npart), (ti, nt)]}
    if side == "fld":
        bat_i, nbat = codes(s["battery"].values); specs["battery+team"] = [(bat_i, nbat), (ti, nt)]
    for name, groups in specs.items():
        f = fit_re(x, y, ci, nc, groups, tol=2e-4, max_it=80)
        comp = [(int(n), float(np.sqrt(s2) * f["sigma"])) for (idx, n), s2 in zip(groups, f["s2"])]
        out[f"{side}:{name}"] = dict(sigma=float(f["sigma"]), iters=f["iters"], s2=[float(v) for v in f["s2"]], sd_in=comp, nll=f["nll"])
        log(f"[{side}] {name}: sigma {f['sigma']:.4f}; s2 {[round(v,5) for v in f['s2']]}; SD in {[round(c[1],3) for c in comp]}; {f['iters']} iterations; nll {f['nll']:.1f}")
json.dump(out, open(os.path.join(sys.argv[1], "q9b_converged.json"), "w"), indent=1)
