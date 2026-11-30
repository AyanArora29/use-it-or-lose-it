"""Q10. Do the opponent's remaining challenges matter? (a) In the engine: by construction, no (state = half-inning, score
bucket, outs, own challenges; separate pools; recorded paths). (b) Behaviorally: probit with the 48 cell thresholds plus an
intercept shift by the opponent's inventory (0, 1, 2), per side; LR test and the shift in inches; plus challenge rates by
opponent inventory within margin bands."""
import os, sys, json, numpy as np, pandas as pd
from scipy.stats import norm, chi2
D_DIR, OURS = sys.argv[1], sys.argv[2]
sys.path.insert(0, os.path.join(OURS, "code", "engine")); sys.path.insert(0, os.path.join(OURS, "code", "analysis"))
from perception_fit_2026 import add_cells, fit_probit, fit_twoway
o = pd.read_parquet(f"{D_DIR}/opps_2026.parquet"); o = o[o["pos_pitcher"] == 0].copy()
fit = json.load(open(f"{D_DIR}/perception_fit_2026.json"))
o, _ = add_cells(o, {k: tuple(v) for k, v in fit["lev_q"].items()})
out = {}
for side in ("bat", "fld"):
    s = o[(o["side"] == side) & (o["tokens"] >= 1)].copy()
    cells = sorted(s["cell"].unique()); cidx = {c: i for i, c in enumerate(cells)}
    x = s["x_margin"].values.astype(float); y = s["challenged"].values.astype(float); ci = s["cell"].map(cidx).values.astype(int)
    to = np.clip(s["tokens_opp"].values.astype(int), 0, 2)
    f0 = fit_probit(x, y, ci, len(cells))
    sig1, b1, d1, nll1, ok = fit_twoway(x, y, ci, len(cells), to, 3)
    lr = 2 * (f0["nll"] - nll1); p = 1 - chi2.cdf(lr, 2)
    shift_in = (d1 - d1[2]) * sig1 * -1  # threshold shift in inches relative to opponent holding 2 (positive = higher threshold = less willing)
    share = pd.Series(to).value_counts(normalize=True).sort_index()
    rates = s.assign(band=pd.cut(s["x_margin"], [-30, -1, 0, 1, 2, 4, 30])).groupby(["band", "tokens_opp"], observed=True)["challenged"].agg(["mean", "size"]).unstack("tokens_opp")
    out[side] = dict(n=int(len(x)), share_opp_tokens={int(k): float(v) for k, v in share.items()}, sigma_pooled=float(f0["sigma"]), sigma_with_opp=float(sig1),
                     threshold_shift_in_vs_opp2={"opp0": float(shift_in[0]), "opp1": float(shift_in[1])}, lr=float(lr), df=2, p=float(p), nll_pooled=float(f0["nll"]), nll_opp=float(nll1))
    print(f"[{side}] n={len(x):,}; opponent inventory shares 0/1/2: {share.round(3).to_dict()}; sigma {f0['sigma']:.3f} -> {sig1:.3f}; "
          f"threshold shift vs opponent holding 2: opp0 {shift_in[0]:+.3f} in, opp1 {shift_in[1]:+.3f} in; LR {lr:.2f} on 2 df, p = {p:.3f}")
    print(rates.round(4).to_string())
json.dump(out, open(f"{D_DIR}/q10_opponent_tokens.json", "w"), indent=1)
