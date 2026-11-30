"""Umpire-aware challenging, pilot step 2: price the value of knowing the umpire.

Same decision rule, data, continuation values (dp_C_2026.npy from the public release) and perception noise as the paper's
information-constrained optimum. The only change: the prior over the true margin x that turns a perceived margin m into an
overturn probability p is umpire-specific instead of league-pooled.

Policies evaluated on the actual 2026 streams with ABS truth, identical epsilon draws across policies (paired):
  pooled      : p(m) from the league-pooled prior (reproduces the paper's benchmark)
  umpire_logo : p(m) from the umpire's own margin distribution, leave-one-game-out, shrunk toward pooled with weight K
  umpire_pre  : out-of-time flavor -- umpire priors from games before Aug 1 applied to Aug-Sep games (pooled prior also pre-Aug)
  oracle      : challenge every correctable call (perfect information)
Also: realized observed value, decision-flip share, paired game bootstrap on the lift.
"""
import sys, json, time, numpy as np, pandas as pd
from scipy.stats import norm

D_DIR = sys.argv[1]
K = float(sys.argv[2]) if len(sys.argv) > 2 else 300.0      # shrinkage weight in pitches
DRAWS = int(sys.argv[3]) if len(sys.argv) > 3 else 100
HMAX, DMAX = 40, 6
GRID = np.linspace(-12, 12, 481)
EDGES = np.arange(-30, 30.05, 0.1); CENT = 0.5 * (EDGES[:-1] + EDGES[1:])

t0 = time.time()
o = pd.read_parquet(f"{D_DIR}/opps_2026.parquet")
o = o[(o["pos_pitcher"] == 0) & o["call_original"].isin(["B", "C"])].copy()
o["side"] = np.where(o["call_original"] == "C", "bat", "fld")
assert (o["truth"] == (o["x_margin"] > 0).astype(int)).all()
o["team_home"] = o["team_home"].astype(int)
o = o.sort_values(["game_pk", "atBatIndex", "eventIndex"]).reset_index(drop=True)
C = np.load(f"{D_DIR}/dp_C_2026.npy")
pmz = np.load(f"{D_DIR}/perception_pm_2026.npz")
SIG = {"bat": float(pmz["sigma_bat"]), "fld": float(pmz["sigma_fld"])}
print(f"opps {len(o):,} games {o.game_pk.nunique():,} umpires {o.hp_umpire.nunique()} sigma {SIG}")

# ---------- priors -> posterior tables -------------------------------------------------------------------------------
def post_from_hist(f, sigma):
    """f: (n, bins) histogram weights (rows need not sum to 1). Returns (n, grid) posterior P(x>0 | m)."""
    like = norm.pdf((GRID[:, None] - CENT[None, :]) / sigma)                    # (grid, bins)
    num = f @ (like * (CENT > 0)[None, :]).T                                     # (n, grid)
    den = f @ like.T
    return num / np.maximum(den, 1e-300)

def hist_rows(x, keys):
    """histogram of x per key -> DataFrame indexed by key with bin columns"""
    b = np.clip(np.digitize(np.clip(x, -29.99, 29.99), EDGES) - 1, 0, len(CENT) - 1)
    df = pd.DataFrame({"k": keys, "b": b})
    ct = pd.crosstab(df["k"], df["b"])
    full = pd.DataFrame(0, index=ct.index, columns=range(len(CENT)))
    full.loc[:, ct.columns] = ct.values
    return full

post_tables = {}   # (policy, side) -> dict game_pk -> row index into table ; plus table array
for side in ("bat", "fld"):
    s = o[o.side == side]
    pooled_h = hist_rows(s["x_margin"].values, np.zeros(len(s), dtype=int)).values[0].astype(float)
    pooled_f = pooled_h / pooled_h.sum()
    p_pooled = post_from_hist(pooled_f[None, :], SIG[side])[0]
    # sanity vs the published table
    chk = np.abs(p_pooled - pmz[f"p_{side}"]).max()
    print(f"[{side}] pooled posterior reproduces release table: max |diff| = {chk:.4f}")

    # per-umpire season histogram and per-game histogram -> LOGO per game
    H_u = hist_rows(s["x_margin"].values, s["hp_umpire"].values)              # umpire x bins
    H_g = hist_rows(s["x_margin"].values, s["game_pk"].values)               # game x bins
    g2u = s.drop_duplicates("game_pk").set_index("game_pk")["hp_umpire"]
    games = H_g.index.values
    logo = H_u.loc[g2u.loc[games].values].values.astype(float) - H_g.values.astype(float)
    n_logo = logo.sum(1, keepdims=True)
    f_logo = (logo + K * pooled_f[None, :]) / (n_logo + K)
    P_logo = post_from_hist(f_logo, SIG[side])                                # (games, grid)
    # out-of-time: priors from games before Aug 1 (umpire and pooled), applied to Aug-Sep games
    pre = s[s["game_date"] < "2026-08-01"]; post_ = s[s["game_date"] >= "2026-08-01"]
    pooled_pre = hist_rows(pre["x_margin"].values, np.zeros(len(pre), dtype=int)).values[0].astype(float); pooled_pre_f = pooled_pre / pooled_pre.sum()
    p_pooled_pre = post_from_hist(pooled_pre_f[None, :], SIG[side])[0]
    H_u_pre = hist_rows(pre["x_margin"].values, pre["hp_umpire"].values)
    post_games = post_.drop_duplicates("game_pk").set_index("game_pk")["hp_umpire"]
    rows = []
    for gpk, u in post_games.items():
        hu = H_u_pre.loc[u].values.astype(float) if u in H_u_pre.index else np.zeros(len(CENT))
        rows.append((hu + K * pooled_pre_f) / (hu.sum() + K))
    P_pre = post_from_hist(np.array(rows), SIG[side]) if rows else np.zeros((0, len(GRID)))
    post_tables[side] = dict(p_pooled=p_pooled, P_logo=P_logo, logo_idx={g: i for i, g in enumerate(games)},
                             p_pooled_pre=p_pooled_pre, P_pre=P_pre, pre_idx={g: i for i, g in enumerate(post_games.index)},
                             n_logo=n_logo[:, 0])
    print(f"[{side}] LOGO umpire priors: median umpire pitches {np.median(n_logo):.0f}; posterior at m=+1: pooled {np.interp(1, GRID, p_pooled):.3f}, "
          f"umpire 5/95 pct {np.percentile(np.interp(1, GRID, P_logo.T) if False else [np.interp(1, GRID, r) for r in P_logo], [5, 95]).round(3)}")

# ---------- simulation (paired draws) ------------------------------------------------------------------------------
def simulate(op, policies, D, seed=7, window=None):
    """op sorted; returns per team-game gains per policy + decision-flip counts. window: None or (date_lo) for out-of-time."""
    rng = np.random.default_rng(seed)
    res = {p: [] for p in policies}; flips = 0; n_opp_alive = 0
    for (gid, th), grp in op.groupby(["game_pk", "team_home"], sort=False):
        n = len(grp)
        x = grp["x_margin"].values; g = grp["g"].values; truth = grp["truth"].values.astype(bool)
        side = grp["side"].values; inn = grp["inning"].values; h = np.minimum(grp["h"].values, HMAX)
        d = (np.clip(np.where(th == 1, grp["sd_home"].values, -grp["sd_home"].values), -DMAX, DMAX) + DMAX).astype(int)
        outs = grp["outs"].values
        eps = rng.standard_normal((n, D))
        tabs = {}
        for pol in policies:
            tok = np.full(D, 2, dtype=np.int8); gain = np.zeros(D); used = np.zeros(D); succ = np.zeros(D); last_inn = 0
            go_prev = None
            for i in range(n):
                if inn[i] >= 10 and inn[i] != last_inn:
                    tok = np.where(tok == 0, 1, tok)
                last_inn = max(last_inn, inn[i])
                alive = tok > 0
                if not alive.any():
                    continue
                sd = side[i]
                if pol == "oracle":
                    go = np.full(D, truth[i])
                else:
                    m = x[i] + SIG[sd] * eps[i]
                    T = post_tables[sd]
                    if pol == "pooled":
                        p = np.interp(m, GRID, T["p_pooled"])
                    elif pol == "umpire_logo":
                        p = np.interp(m, GRID, T["P_logo"][T["logo_idx"][gid]])
                    elif pol == "pooled_pre":
                        p = np.interp(m, GRID, T["p_pooled_pre"])
                    elif pol == "umpire_pre":
                        p = np.interp(m, GRID, T["P_pre"][T["pre_idx"][gid]])
                    mtv_t = C[h[i], d[i], outs[i], tok] - C[h[i], d[i], outs[i], np.maximum(tok - 1, 0)]
                    go = p * g[i] > (1 - p) * mtv_t
                go = go & alive
                used += go; win = go & truth[i]; gain += np.where(win, g[i], 0.0); succ += win
                tok = np.where(go & ~truth[i], tok - 1, tok)
            res[pol].append((gid, th, gain.mean(), used.mean(), succ.mean()))
    return {p: pd.DataFrame(v, columns=["game_pk", "team_home", "gain", "used", "succ"]) for p, v in res.items()}

def realized(op):
    ch = op[op["challenged"] == 1]
    r = ch.groupby(["game_pk", "team_home"]).apply(lambda d: pd.Series({"gain": (d["g"] * d["truth"]).sum(), "used": len(d), "succ": d["truth"].sum()}), include_groups=False)
    allg = op.groupby(["game_pk", "team_home"]).size().rename("n").reset_index()[["game_pk", "team_home"]]
    return allg.merge(r.reset_index(), on=["game_pk", "team_home"], how="left").fillna(0.0)

def report(label, sims, obs):
    n = len(obs)
    print(f"\n== {label}: {n:,} team-games; shrinkage K={K:.0f}; draws={DRAWS} ==")
    print(f"  observed realized : {obs['gain'].mean()*100:.3f} pp  (used {obs['used'].mean():.3f}, succ rate {obs['succ'].sum()/max(obs['used'].sum(),1):.3f})")
    for pol, r in sims.items():
        print(f"  {pol:<18}: {r['gain'].mean()*100:.3f} pp  (used {r['used'].mean():.3f}, succ rate {r['succ'].sum()/max(r['used'].sum(),1e-9):.3f}, capture obs/pol {obs['gain'].mean()/r['gain'].mean():.3f})")
    return

def paired_boot(a, b, B=2000, seed=11):
    """game-clustered paired bootstrap of mean(b) - mean(a), per team-game units summed by game"""
    m = a.merge(b, on=["game_pk", "team_home"], suffixes=("_a", "_b"))
    G = m.groupby("game_pk")[["gain_a", "gain_b"]].sum()
    rng = np.random.default_rng(seed); diffs = []
    ntg = len(m)
    for _ in range(B):
        smp = G.sample(len(G), replace=True, random_state=int(rng.integers(1e9)))
        diffs.append((smp["gain_b"].sum() - smp["gain_a"].sum()) / ntg)
    return np.percentile(diffs, [2.5, 97.5]) * 100, (m["gain_b"].mean() - m["gain_a"].mean()) * 100

# full season, LOGO
sims = simulate(o, ["pooled", "umpire_logo", "oracle"], D=DRAWS)
obs = realized(o)
report("Full season 2026 (leave-one-game-out umpire priors)", sims, obs)
ci, pt = paired_boot(sims["pooled"], sims["umpire_logo"])
print(f"  lift umpire_logo - pooled = {pt:+.3f} pp per team-game (95% paired game bootstrap {ci[0]:+.3f} to {ci[1]:+.3f}); "
      f"= {pt/ (sims['pooled']['gain'].mean()*100)*100:+.1f}% of the benchmark; closes {pt/((sims['pooled']['gain'].mean()-obs['gain'].mean())*100)*100:+.1f}% of the observed gap")

# out of time: Aug-Sep games, priors from before Aug 1
o2 = o[o["game_date"] >= "2026-08-01"]
sims2 = simulate(o2, ["pooled_pre", "umpire_pre", "oracle"], D=DRAWS)
obs2 = realized(o2)
report("Aug-Sep 2026 with priors fitted before Aug 1", sims2, obs2)
ci2, pt2 = paired_boot(sims2["pooled_pre"], sims2["umpire_pre"])
print(f"  lift umpire_pre - pooled_pre = {pt2:+.3f} pp per team-game (95% {ci2[0]:+.3f} to {ci2[1]:+.3f}); = {pt2/(sims2['pooled_pre']['gain'].mean()*100)*100:+.1f}% of benchmark")

# where does the lift come from? by side and by umpire tercile of generosity
m = sims["pooled"].merge(sims["umpire_logo"], on=["game_pk", "team_home"], suffixes=("_p", "_u"))
m["lift"] = (m["gain_u"] - m["gain_p"]) * 100
ump = o.drop_duplicates("game_pk").set_index("game_pk")["hp_umpire"]
m["ump"] = m["game_pk"].map(ump)
bu = m.groupby("ump")["lift"].agg(["mean", "size"]).sort_values("mean")
print(f"\nLift by umpire (pp per team-game): 10th pct {bu['mean'].quantile(.1):+.3f}, median {bu['mean'].median():+.3f}, 90th pct {bu['mean'].quantile(.9):+.3f}; "
      f"share of umpires with positive mean lift {(bu['mean']>0).mean():.2f}")
print(f"Runtime {time.time()-t0:.0f}s")
