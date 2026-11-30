"""Umpire signal pilot, step 1: is there enough between-umpire variation in correctable-call rates to move the
challenge posterior? Descriptive only; no engine changes. Reads the public opportunity table from the nightly release."""
import sys, numpy as np, pandas as pd
from scipy.stats import norm

path = sys.argv[1]
o = pd.read_parquet(path)
o = o[o["call_original"].isin(["B", "C"])].copy()
o["side"] = np.where(o["call_original"] == "C", "bat", "fld")      # called strike -> batter may challenge; called ball -> fielders
o["wrong"] = (o["x_margin"] > 0).astype(int)                          # x_margin > 0 means ABS would overturn
print(f"rows {len(o):,}  games {o.game_pk.nunique():,}  umpires {o.hp_umpire.nunique()}  mean wrong {o.wrong.mean():.4f}")
print("truth col agrees with x_margin>0:", (o["truth"] == o["wrong"]).mean().round(5))

# ---------- 1. per-umpire correctable rates, raw and shrunk ------------------------------------------------------------
def shrink(df, by, col="wrong"):
    g = df.groupby(by)[col].agg(["sum", "size"]).rename(columns={"sum": "k", "size": "n"})
    g["raw"] = g["k"] / g["n"]
    m = df[col].mean()
    # method of moments between-umpire variance
    var_raw = g["raw"].var(ddof=1)
    noise = (m * (1 - m) / g["n"]).mean()
    tau2 = max(var_raw - noise, 1e-9)
    g["shrunk"] = m + (g["raw"] - m) * (tau2 / (tau2 + m * (1 - m) / g["n"]))
    g["rel"] = tau2 / (tau2 + m * (1 - m) / g["n"])
    return g, m, np.sqrt(tau2), np.sqrt(noise)

for side in ("bat", "fld"):
    s = o[(o.side == side)]
    g, m, sd_true, sd_noise = shrink(s[s.groupby("hp_umpire")["wrong"].transform("size") >= (800 if side=="bat" else 1500)], "hp_umpire")
    q = g["shrunk"].quantile([0.05, 0.25, 0.5, 0.75, 0.95]).round(4).to_dict()
    print(f"\n[{side}] prior P(call correctable | call) pooled = {m:.4f}; umpires with >=1500 calls: {len(g)}; "
          f"between-umpire SD (true) = {sd_true:.4f}, sampling SD = {sd_noise:.4f}, mean reliability = {g['rel'].mean():.2f}")
    print(f"      shrunk rate quantiles 5/25/50/75/95: {q}")
    print("      top 5:", g.sort_values("shrunk", ascending=False).head(5)[["n", "raw", "shrunk"]].round(4).to_string().replace("\n", "\n            "))
    print("      bottom 5:", g.sort_values("shrunk").head(5)[["n", "raw", "shrunk"]].round(4).to_string().replace("\n", "\n            "))

# ---------- 2. the posterior shift: P(x>0 | m, umpire) vs pooled, at sigma_bat=3.04 / sigma_fld=1.88 ---------------
def post(xs, sigma, m):
    # posterior that the call is wrong given perceived margin m, empirical prior over true margins xs
    w = norm.pdf((m - xs) / sigma)
    return float((w * (xs > 0)).sum() / w.sum())

sig = {"bat": 3.04, "fld": 1.88}
print("\nPosterior P(correctable | perceived m) with pooled prior vs per-umpire prior (umpires with >= 800 called strikes / 2000 called balls):")
for side in ("bat", "fld"):
    s = o[o.side == side]
    xs_all = s["x_margin"].values
    counts = s.groupby("hp_umpire").size()
    umps = counts[counts >= (800 if side=="bat" else 2000)].index
    for m in (0.0, 1.0, 2.0):
        pooled = post(xs_all, sig[side], m)
        qs = np.array([post(s.loc[s.hp_umpire == u, "x_margin"].values, sig[side], m) for u in umps])
        print(f"  [{side}] m={m:+.0f} in: pooled q={pooled:.3f}; umpire q 5/50/95 pct = {np.percentile(qs,5):.3f}/{np.percentile(qs,50):.3f}/{np.percentile(qs,95):.3f}; "
              f"range {qs.min():.3f}-{qs.max():.3f} ({len(umps)} umpires)")

# ---------- 3. within-game predictability: early-game miss rate -> late-game miss rate, umpire FE ------------------
og = o.copy(); og["early"] = og["inning"] <= 4; og["late"] = og["inning"] >= 6
gm = og.groupby(["game_pk", "hp_umpire"]).apply(lambda d: pd.Series({
    "early_rate": d.loc[d.early, "wrong"].mean(), "n_early": d.early.sum(),
    "late_rate": d.loc[d.late, "wrong"].mean(), "n_late": d.late.sum()}), include_groups=False).reset_index()
gm = gm.dropna()
gm = gm[(gm.n_early >= 40) & (gm.n_late >= 40)]
# umpire season means (leave-one-game-out not needed for the first read; use FE demeaning)
gm["early_dm"] = gm["early_rate"] - gm.groupby("hp_umpire")["early_rate"].transform("mean")
gm["late_dm"] = gm["late_rate"] - gm.groupby("hp_umpire")["late_rate"].transform("mean")
r_raw = np.corrcoef(gm.early_rate, gm.late_rate)[0, 1]
r_dm = np.corrcoef(gm.early_dm, gm.late_dm)[0, 1]
b = np.polyfit(gm.early_dm, gm.late_dm, 1)[0]
# noise floor: expected correlation from sampling alone is ~0 after demeaning; compare with a permutation
rng = np.random.default_rng(0)
perm = [np.corrcoef(gm.early_dm, rng.permutation(gm.late_dm.values))[0, 1] for _ in range(200)]
print(f"\nWithin-game: {len(gm):,} umpire-games with >=40 calls early and late. corr(early, late) raw = {r_raw:.3f}; "
      f"after removing umpire season means = {r_dm:.3f} (slope {b:.3f}); permutation 95% band = ±{np.percentile(np.abs(perm),95):.3f}")
# how much does the umpire's season mean alone predict a game's late rate? (between-umpire signal in game units)
um = gm.groupby("hp_umpire").agg(mean_late=("late_rate", "mean"), n=("late_rate", "size"))
print(f"Between-umpire: SD of umpire mean late-game miss rate = {um.mean_late.std():.4f} over {len(um)} umpires (season mean {gm.late_rate.mean():.4f})")

# ---------- 4. edge-specific umpire tendencies (where the misses are) ---------------------------------------------
e = o[o.side == "bat"].groupby(["hp_umpire", "edge"])["wrong"].agg(["mean", "size"]).reset_index()
e = e[e["size"] >= 300]
piv = e.pivot(index="hp_umpire", columns="edge", values="mean")
print("\nBatter-side correctable rate by edge, across umpires (SD of umpire rates): " + ", ".join(f"{c}: mean {piv[c].mean():.3f} SD {piv[c].std():.3f}" for c in piv.columns))
print("corr of umpire top-edge vs bottom-edge correctable rates:", round(piv[["top", "bottom"]].dropna().corr().iloc[0, 1], 3) if "top" in piv and "bottom" in piv else "n/a")
