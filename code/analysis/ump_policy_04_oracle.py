"""Umpire-aware challenging, step 4 (referee pre-read, objection 3): an upper bound and the mechanism.

Policies on the 2026 streams with identical perception draws (paired), same continuation values and noise as the paper:
  pooled        : league-pooled prior (the paper's benchmark)
  umpire_logo   : umpire's own margin distribution, leave-one-game-out, shrunk toward pooled with weight K (Section 6.4)
  umpire_full   : umpire's full-season distribution INCLUDING the current game, shrunk with weight K. In-sample, so it is an
                  upper bound on what knowing the umpire's season tendency can be worth.
  umpire_full_k30: the same with weak shrinkage (K = 30), closer to the raw umpire histogram.
  edge_pooled   : prior conditional on the edge the pitch missed (top, bottom, side), pooled across umpires (RESULTS.md row).
Mechanism: share of live decisions the umpire prior flips relative to pooled, the mean absolute posterior shift at a
perceived one-inch miss, and how far from indifference the flipped decisions were (|p g - (1-p) MTV| under the pooled prior,
in points) against the same quantity for unflipped decisions.
Usage: python ump_policy_04_oracle.py <data_dir> [K=300] [draws=100]
"""
import sys, time, numpy as np, pandas as pd
from scipy.stats import norm

D_DIR = sys.argv[1]
K = float(sys.argv[2]) if len(sys.argv) > 2 else 300.0
DRAWS = int(sys.argv[3]) if len(sys.argv) > 3 else 100
HMAX, DMAX = 40, 6
GRID = np.linspace(-12, 12, 481)
EDGES = np.arange(-30, 30.05, 0.1); CENT = 0.5 * (EDGES[:-1] + EDGES[1:])
t0 = time.time()
o = pd.read_parquet(f"{D_DIR}/opps_2026.parquet")
o = o[(o["pos_pitcher"] == 0) & o["call_original"].isin(["B", "C"])].copy()
o["side"] = np.where(o["call_original"] == "C", "bat", "fld")
o["team_home"] = o["team_home"].astype(int)
o = o.sort_values(["game_pk", "atBatIndex", "eventIndex"]).reset_index(drop=True)
C = np.load(f"{D_DIR}/dp_C_2026.npy")
pmz = np.load(f"{D_DIR}/perception_pm_2026.npz")
SIG = {"bat": float(pmz["sigma_bat"]), "fld": float(pmz["sigma_fld"])}
print(f"opps {len(o):,} games {o.game_pk.nunique():,} umpires {o.hp_umpire.nunique()}")


def post_from_hist(f, sigma):
    like = norm.pdf((GRID[:, None] - CENT[None, :]) / sigma)
    num = f @ (like * (CENT > 0)[None, :]).T; den = f @ like.T
    return num / np.maximum(den, 1e-300)


def hist_rows(x, keys):
    b = np.clip(np.digitize(np.clip(x, -29.99, 29.99), EDGES) - 1, 0, len(CENT) - 1)
    ct = pd.crosstab(pd.Series(keys, name="k"), pd.Series(b, name="b"))
    full = pd.DataFrame(0, index=ct.index, columns=range(len(CENT))); full.loc[:, ct.columns] = ct.values
    return full


T = {}
for side in ("bat", "fld"):
    s = o[o.side == side]
    pooled_h = hist_rows(s["x_margin"].values, np.zeros(len(s), dtype=int)).values[0].astype(float); pooled_f = pooled_h / pooled_h.sum()
    p_pooled = post_from_hist(pooled_f[None, :], SIG[side])[0]
    H_u = hist_rows(s["x_margin"].values, s["hp_umpire"].values); H_g = hist_rows(s["x_margin"].values, s["game_pk"].values)
    g2u = s.drop_duplicates("game_pk").set_index("game_pk")["hp_umpire"]; games = H_g.index.values
    full_rows = H_u.loc[g2u.loc[games].values].values.astype(float)
    logo = full_rows - H_g.values.astype(float)
    P_logo = post_from_hist((logo + K * pooled_f[None, :]) / (logo.sum(1, keepdims=True) + K), SIG[side])
    P_full = post_from_hist((full_rows + K * pooled_f[None, :]) / (full_rows.sum(1, keepdims=True) + K), SIG[side])
    P_full30 = post_from_hist((full_rows + 30.0 * pooled_f[None, :]) / (full_rows.sum(1, keepdims=True) + 30.0), SIG[side])
    H_e = hist_rows(s["x_margin"].values, s["edge"].values); edges_ = list(H_e.index)
    P_edge = post_from_hist(H_e.values.astype(float) / H_e.values.sum(1, keepdims=True), SIG[side])
    T[side] = dict(p_pooled=p_pooled, P_logo=P_logo, P_full=P_full, P_full30=P_full30, gidx={g: i for i, g in enumerate(games)},
                   P_edge=P_edge, eidx={e: i for i, e in enumerate(edges_)})
    at1 = lambda P: np.array([np.interp(1.0, GRID, r) for r in P])
    print(f"[{side}] posterior at m=+1 in: pooled {np.interp(1, GRID, p_pooled):.3f}; umpire LOGO 5/50/95 pct {np.percentile(at1(P_logo), [5, 50, 95]).round(3)}; "
          f"umpire full {np.percentile(at1(P_full), [5, 50, 95]).round(3)}; by edge {dict(zip(edges_, at1(P_edge).round(3)))}")

POL = ["pooled", "umpire_logo", "umpire_full", "umpire_full_k30", "edge_pooled", "oracle"]


def simulate(op, D, seed=7):
    rng = np.random.default_rng(seed)
    res = {p: [] for p in POL}
    flip = {p: 0.0 for p in POL}; alive_n = 0.0; stake_flip = {p: [] for p in POL}; stake_all = []; dpost = {p: [] for p in POL}
    for (gid, th), grp in op.groupby(["game_pk", "team_home"], sort=False):
        n = len(grp); x = grp["x_margin"].values; g = grp["g"].values; truth = grp["truth"].values.astype(bool)
        side = grp["side"].values; inn = grp["inning"].values; h = np.minimum(grp["h"].values, HMAX)
        d = (np.clip(np.where(th == 1, grp["sd_home"].values, -grp["sd_home"].values), -DMAX, DMAX) + DMAX).astype(int)
        outs = grp["outs"].values; edge = grp["edge"].values
        eps = rng.standard_normal((n, D))
        state = {p: dict(tok=np.full(D, 2, dtype=np.int8), gain=np.zeros(D), used=np.zeros(D), succ=np.zeros(D)) for p in POL}
        last_inn = 0
        for i in range(n):
            if inn[i] >= 10 and inn[i] != last_inn:
                for p in POL: state[p]["tok"] = np.where(state[p]["tok"] == 0, 1, state[p]["tok"])
            last_inn = max(last_inn, inn[i])
            sd = side[i]; Ts = T[sd]; m = x[i] + SIG[sd] * eps[i]
            p_pool = np.interp(m, GRID, Ts["p_pooled"])
            pvals = {"pooled": p_pool, "umpire_logo": np.interp(m, GRID, Ts["P_logo"][Ts["gidx"][gid]]),
                     "umpire_full": np.interp(m, GRID, Ts["P_full"][Ts["gidx"][gid]]), "umpire_full_k30": np.interp(m, GRID, Ts["P_full30"][Ts["gidx"][gid]]),
                     "edge_pooled": np.interp(m, GRID, Ts["P_edge"][Ts["eidx"][edge[i]]])}
            # decisions under the pooled inventory (for the flip statistics) use the pooled policy's token path
            tok0 = state["pooled"]["tok"]; alive0 = tok0 > 0
            if alive0.any():
                mtv0 = C[h[i], d[i], outs[i], tok0] - C[h[i], d[i], outs[i], np.maximum(tok0 - 1, 0)]
                go0 = (p_pool * g[i] > (1 - p_pool) * mtv0) & alive0
                st = np.abs(p_pool * g[i] - (1 - p_pool) * mtv0) * 100
                alive_n += alive0.sum(); stake_all.append(st[alive0])
                for p in POL[1:-1]:
                    go_p = (pvals[p] * g[i] > (1 - pvals[p]) * mtv0) & alive0
                    f = go_p != go0; flip[p] += f.sum()
                    if f.any(): stake_flip[p].append(st[f])
                    dpost[p].append(np.abs(pvals[p] - p_pool)[alive0])
            for p in POL:
                S = state[p]; alive = S["tok"] > 0
                if not alive.any(): continue
                if p == "oracle":
                    go = np.full(D, truth[i])
                else:
                    pp = pvals[p]; mtv = C[h[i], d[i], outs[i], S["tok"]] - C[h[i], d[i], outs[i], np.maximum(S["tok"] - 1, 0)]
                    go = pp * g[i] > (1 - pp) * mtv
                go = go & alive
                S["used"] += go; win = go & truth[i]; S["gain"] += np.where(win, g[i], 0.0); S["succ"] += win
                S["tok"] = np.where(go & ~truth[i], S["tok"] - 1, S["tok"])
        for p in POL:
            S = state[p]; res[p].append((gid, th, S["gain"].mean(), S["used"].mean(), S["succ"].mean()))
    out = {p: pd.DataFrame(v, columns=["game_pk", "team_home", "gain", "used", "succ"]) for p, v in res.items()}
    stats = {p: dict(flip_share=flip[p] / alive_n, stake_flipped=float(np.concatenate(stake_flip[p]).mean()) if stake_flip[p] else float("nan"),
                     dpost_mean=float(np.concatenate(dpost[p]).mean())) for p in POL[1:-1]}
    stats["stake_all"] = float(np.concatenate(stake_all).mean()); stats["stake_all_median"] = float(np.median(np.concatenate(stake_all)))
    return out, stats


def realized(op):
    ch = op[op["challenged"] == 1]
    r = ch.groupby(["game_pk", "team_home"]).apply(lambda dd: pd.Series({"gain": (dd["g"] * dd["truth"]).sum(), "used": len(dd), "succ": dd["truth"].sum()}), include_groups=False)
    allg = op.groupby(["game_pk", "team_home"]).size().rename("n").reset_index()[["game_pk", "team_home"]]
    return allg.merge(r.reset_index(), on=["game_pk", "team_home"], how="left").fillna(0.0)


def paired_boot(a, b, B=2000, seed=11):
    mm = a.merge(b, on=["game_pk", "team_home"], suffixes=("_a", "_b")); G = mm.groupby("game_pk")[["gain_a", "gain_b"]].sum()
    rng = np.random.default_rng(seed); diffs = []
    for _ in range(B):
        smp = G.sample(len(G), replace=True, random_state=int(rng.integers(1e9))); diffs.append((smp["gain_b"].sum() - smp["gain_a"].sum()) / len(mm))
    return np.percentile(diffs, [2.5, 97.5]) * 100, (mm["gain_b"].mean() - mm["gain_a"].mean()) * 100


sims, stats = simulate(o, DRAWS)
obs = realized(o)
print(f"\n== Full season 2026: {len(obs):,} team-games; K={K:.0f}; draws={DRAWS} ==")
print(f"  observed realized : {obs['gain'].mean()*100:.3f} pp")
for p in POL:
    r = sims[p]; print(f"  {p:<16}: {r['gain'].mean()*100:.3f} pp (used {r['used'].mean():.3f}, succ {r['succ'].sum()/max(r['used'].sum(),1e-9):.3f})")
for p in POL[1:-1]:
    ci, pt = paired_boot(sims["pooled"], sims[p])
    print(f"  lift {p:<16} vs pooled: {pt:+.4f} pp per team-game (95% paired game bootstrap {ci[0]:+.4f} to {ci[1]:+.4f}); "
          f"flips {stats[p]['flip_share']*100:.2f}% of live decisions; mean |posterior shift| {stats[p]['dpost_mean']:.4f}; "
          f"distance from indifference at flipped decisions {stats[p]['stake_flipped']:.4f} points vs {stats['stake_all']:.4f} mean ({stats['stake_all_median']:.4f} median) over all live decisions")
print(f"Runtime {time.time()-t0:.0f}s")
