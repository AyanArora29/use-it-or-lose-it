"""Referee pre-read objection 2: are the count-level win-probability deltas on the right scale?

For every eligible 2026 called pitch (position-player pitches excluded) we take the cube's home win probability at the
pitch's state with the actual count, W_c (wp_home_pre_v2 for the primary composed cube, wp_home_pre for the direct cube),
and the same cube's value at 0-0 in the same base-out-score state, W_00 (looked up in the cube file). We regress the home
team's realized win on W_00 and the count adjustment (W_c - W_00):
    win = a + b1 W_00 + b2 (W_c - W_00) + e
A coefficient b2 near one says the count deltas are on the scale of realized outcomes; b1 near one says the levels are.
Standard errors are clustered by game. We also report the same regression for the direct cube, the level-only fit, and
the Brier scores. Usage: python wp_delta_06.py <data_dir> <repo_dir>
"""
import os, sys, numpy as np, pandas as pd
D_DIR, OURS = sys.argv[1], sys.argv[2]
INN_CAP, SD_CLIP = 10, 10
o = pd.read_parquet(f"{D_DIR}/opps_2026.parquet", columns=["game_pk", "inning", "bat_home", "outs", "bases_idx", "sd_home", "balls", "strikes",
                                                            "wp_home_pre", "wp_home_pre_v2", "home_win_exp", "pos_pitcher", "team_home"])
o = o[o["pos_pitcher"] == 0].copy()
sc = pd.read_parquet(f"{D_DIR}/statcast_2026.parquet", columns=["game_pk", "game_type", "at_bat_number", "pitch_number", "post_home_score", "post_away_score"])
sc = sc[(sc["game_type"] == "R") & sc["game_pk"].isin(set(o["game_pk"]))].sort_values(["game_pk", "at_bat_number", "pitch_number"])
last = sc.groupby("game_pk").tail(1); win = pd.Series((last["post_home_score"] > last["post_away_score"]).astype(int).values, index=last["game_pk"].values)
o["win"] = o["game_pk"].map(win); assert o["win"].notna().all()
cube2 = np.load(os.path.join(OURS, "data", "derived", "wp_count_cube.npz"))["cube"]; cube1 = np.load(os.path.join(OURS, "data", "derived", "wp_cube.npz"))["cube"]
inn = np.minimum(o["inning"].values, INN_CAP); sdc = np.clip(o["sd_home"].values, -SD_CLIP, SD_CLIP) + SD_CLIP
bh = o["bat_home"].values.astype(int); outs = o["outs"].values.astype(int); bi = o["bases_idx"].values.astype(int); b = o["balls"].values.astype(int); s = o["strikes"].values.astype(int)
o["w00_v2"] = cube2[inn, bh, outs, bi, sdc, 0, 0]; o["wc_v2_cube"] = cube2[inn, bh, outs, bi, sdc, b, s]
o["w00_v1"] = cube1[inn, bh, outs, bi, sdc, 0, 0]; o["wc_v1_cube"] = cube1[inn, bh, outs, bi, sdc, b, s]
print("cube lookup reproduces the stored pre-pitch WP: max |diff| v2 %.2e, v1 %.2e" % (np.abs(o["wc_v2_cube"] - o["wp_home_pre_v2"]).max(), np.abs(o["wc_v1_cube"] - o["wp_home_pre"]).max()))


def ols_cluster(y, X, cl):
    X = np.column_stack([np.ones(len(y)), X]); XtX_inv = np.linalg.inv(X.T @ X); beta = XtX_inv @ X.T @ y; e = y - X @ beta
    # cluster-robust (CR1) by game
    df = pd.DataFrame(X * e[:, None]); df["cl"] = cl; S = df.groupby("cl").sum().values; meat = S.T @ S
    G = len(np.unique(cl)); n, k = X.shape; adj = G / (G - 1) * (n - 1) / (n - k)
    V = adj * XtX_inv @ meat @ XtX_inv; return beta, np.sqrt(np.diag(V))


y = o["win"].values.astype(float); cl = o["game_pk"].values
rows = []
for name, w00, wc in (("composed (primary, v2)", "w00_v2", "wp_home_pre_v2"), ("direct count-level (v1)", "w00_v1", "wp_home_pre")):
    d = (o[wc] - o[w00]).values
    beta, se = ols_cluster(y, np.column_stack([o[w00].values, d]), cl)
    beta_l, se_l = ols_cluster(y, o[wc].values[:, None], cl)
    brier = float(np.mean((o[wc].values - y) ** 2))
    rows.append(dict(cube=name, b_level=beta[1], se_level=se[1], b_delta=beta[2], se_delta=se[2], b_actual_count_only=beta_l[1], se_actual=se_l[1], brier=brier,
                     mean_abs_delta_pp=float(np.abs(d).mean() * 100), sd_delta_pp=float(d.std() * 100)))
    print(f"{name}: win = a + {beta[1]:.3f} (se {se[1]:.3f}) W00 + {beta[2]:.3f} (se {se[2]:.3f}) (Wc - W00); level-only slope {beta_l[1]:.3f} (se {se_l[1]:.3f}); "
          f"Brier {brier:.4f}; mean |count adjustment| {np.abs(d).mean()*100:.2f} pp, SD {d.std()*100:.2f} pp")
# Statcast published value for reference (level only)
beta_s, se_s = ols_cluster(y, o["home_win_exp"].values[:, None], cl)
print(f"Statcast home_win_exp: level slope {beta_s[1]:.3f} (se {se_s[1]:.3f}); Brier {np.mean((o['home_win_exp'].values - y) ** 2):.4f}")
# by count-adjustment size: does the realized outcome move with the adjustment within W00 deciles?
o["dec00"] = pd.qcut(o["w00_v2"], 10, labels=False, duplicates="drop"); o["d_v2"] = o["wp_home_pre_v2"] - o["w00_v2"]
o["dq"] = pd.qcut(o["d_v2"], 5, labels=False, duplicates="drop")
tab = o.groupby("dq").agg(adj_pp=("d_v2", lambda v: v.mean() * 100), win=("win", "mean"), w00=("w00_v2", "mean"), wc=("wp_home_pre_v2", "mean"), n=("win", "size"))
tab["win_minus_w00_pp"] = (tab["win"] - tab["w00"]) * 100
print("\nBy quintile of the count adjustment (composed cube): mean adjustment, realized win rate minus W00, n")
print(tab.round(4).to_string())
pd.DataFrame(rows).to_csv(f"{D_DIR}/wp_delta_calibration.csv", index=False)
