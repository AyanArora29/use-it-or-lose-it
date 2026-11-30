"""stakes_cells_17.py - how far does the three-way stakes split of the behavior model explain its value shortfall?
(Section 6, Appendix B)

Usage:  python code/analysis/stakes_cells_17.py <data_dir> <repo_dir> [out.md]

The behavior model of Section 3.2 has one threshold per cell, and a cell holds a third of a side's pitches by stakes.
Replayed as a policy with its own inventory, the fitted model challenges and wins as often as teams did and earns less
(Appendix B). This script asks why, in three steps.

1. Within the top stakes third, challenges by teams against challenges expected under the fitted model, by stakes.
2. The model refit with the stakes cut into K side-specific classes, K = 3 (the paper's), 6, 9 and 12. For each K: the noise
   scales, the fitted model replayed as a policy (value, challenges, overturned calls), and the benchmark and capture ratio
   under that K's scales, computed as in Table A1 (program re-solved on one perception stream, 60 perception draws).
3. Value by stakes third for teams, the replayed model of each K and the benchmark.
4. The same replay out of time: classes, thresholds and scales fit on games through July 31, the fitted model replayed
   on August-September with its own inventory.

The K = 3 fit must reproduce the paper's scales, full season and through July, and the script stops if it does not.
"""
import os
import sys

import numpy as np
import pandas as pd

D_DIR, OURS = sys.argv[1], sys.argv[2]
OUT = sys.argv[3] if len(sys.argv) > 3 else None
sys.path.insert(0, os.path.join(OURS, "code", "engine")); sys.path.insert(0, os.path.join(OURS, "code", "analysis"))
import dp_fast as F  # noqa: E402
from perception_fit_2026 import add_cells, posterior_pm  # noqa: E402
from robustness_2026 import fit_side, run_variant  # noqa: E402
from tier1_dp_2026 import half_inning_paths  # noqa: E402

LINES = []
KS = (3, 6, 9, 12)
REPLAY_DRAWS, REPLAY_SEED = 200, 7


def say(s=""):
    print(s, flush=True)
    LINES.append(s)


o = pd.read_parquet(f"{D_DIR}/opps_2026.parquet"); o = o[o["pos_pitcher"] == 0].copy()
hi = half_inning_paths(f"{D_DIR}/statcast_2026.parquet", set(o["game_pk"]))
o, _ = add_cells(o)                                   # side, inning band, count class, stakes third, cell
N_TG = o.groupby(["game_pk", "team_home"]).ngroups
POOLED = tuple(o["g"].quantile([1 / 3, 2 / 3]).values)   # the paper's pooled thirds (0.48 and 1.26 points)
o["third"] = np.where(o["g"] < POOLED[0], "low", np.where(o["g"] < POOLED[1], "mid", "high"))


def cells_k(k):
    """Cell labels with the stakes in k side-specific classes (k = 3 gives the paper's cells with other names)."""
    lev = np.zeros(len(o), dtype=int)
    for s in ("bat", "fld"):
        m = (o["side"] == s).values
        cuts = o.loc[m, "g"].quantile([i / k for i in range(1, k)]).values
        lev[m] = np.searchsorted(cuts, o.loc[m, "g"].values, side="right")
    return o["inn_band"].astype(str) + "|" + o["tok"].astype(str) + "|s" + pd.Series(lev, index=o.index).astype(str) + "|" + o["cnt"].astype(str)


def fit_k(k):
    """Probit by side with k stakes classes; returns the frame with that cell column, the fits and the cell lists."""
    ok = o.copy(); ok["cell"] = cells_k(k).values
    cells = {s: sorted(ok.loc[(ok["side"] == s) & (ok["tokens"] >= 1), "cell"].unique()) for s in ("bat", "fld")}
    fits = {s: fit_side(ok, s, cells[s]) for s in ("bat", "fld")}
    return ok, fits, cells


def posterior(fits):
    pm = {}
    for s in ("bat", "fld"):
        grid, p_m = posterior_pm(o.loc[o["side"] == s, "x_margin"].values, fits[s]["sigma"]); pm[s] = (grid, p_m, fits[s]["sigma"])
    return pm


def sorted_stream(ok, pm, seed=100):
    """The opportunity stream in game order with the arrays the simulator needs (one perception draw for the solver)."""
    rng = np.random.default_rng(seed)
    sig = np.where(ok["side"] == "bat", pm["bat"][2], pm["fld"][2])
    m = ok["x_margin"].values + rng.normal(0, 1, len(ok)) * sig
    p = np.where(ok["side"] == "bat", np.interp(m, pm["bat"][0], pm["bat"][1]), np.interp(m, pm["fld"][0], pm["fld"][1]))
    op = pd.DataFrame({"game_id": ok["game_pk"].values, "team_home": ok["team_home"].values, "h": ok["h"].values,
                       "score_diff_home": ok["sd_home"].values, "g": ok["g"].values, "p": p, "outs": ok["outs"].values,
                       "x": ok["x_margin"].values, "truth": ok["truth"].values, "role": ok["side"].values,
                       "inning": ok["inning"].values, "balls": ok["balls"].values, "strikes": ok["strikes"].values,
                       "challenged": ok["challenged"].values, "overturned": ok["isOverturned"].values,
                       "abi": ok["atBatIndex"].values, "evi": ok["eventIndex"].values, "cell": ok["cell"].values,
                       "third": ok["third"].values, "tokens_obs": ok["tokens"].values})
    op = op.sort_values(["game_id", "abi", "evi"]).reset_index(drop=True)
    A = F.make_arrays(op, hi)
    return A


def replay(ok, fits, cells, pm):
    """The fitted model as a policy with its own inventory: thresholds of the cell at one and at two challenges held."""
    A = sorted_stream(ok, pm)
    V, C = F.solve_fast(A, n_iter=40, tol=1e-7)
    os_ = A["op_sorted"]
    tau = np.full((len(os_), 2), np.nan)
    role = os_["role"].values
    for s in ("bat", "fld"):
        look = dict(zip(cells[s], fits[s]["tau"]))
        m = role == s
        parts = os_.loc[m, "cell"].str.split("|", expand=True)
        for t in (1, 2):
            names = parts[0] + "|" + str(t) + "|" + parts[2] + "|" + parts[3]
            tau[m, t - 1] = names.map(look).astype(float).values
    sig_obs = np.array([fits["bat"]["sigma"], fits["fld"]["sigma"]])
    r, prop = F.simulate_fast(os_, C, pm, "observed_model", D=REPLAY_DRAWS, seed=REPLAY_SEED, tau_opp=tau, sig_obs=sig_obs)
    r_opt, prop_opt = F.simulate_fast(os_, C, pm, "optimal", D=60, seed=7)
    os_ = os_.copy(); os_["prop_model"] = prop; os_["prop_opt"] = prop_opt
    return r, r_opt, os_


say("# Stakes classes in the behavior model and its value shortfall")
say()
say(f"Full 2026 season, {len(o):,} opportunities, {N_TG:,} team-games. Values in win-probability points per team-game.")
say(f"Pooled stakes thirds are cut at {100 * POOLED[0]:.2f} and {100 * POOLED[1]:.2f} points.")

results = {}
for k in KS:
    ok, fits, cells = fit_k(k)
    pm = posterior(fits)
    if k == 3:
        assert abs(fits["bat"]["sigma"] - 3.041) < 0.002 and abs(fits["fld"]["sigma"] - 1.878) < 0.002, (fits["bat"]["sigma"], fits["fld"]["sigma"])
    r, r_opt, os_ = replay(ok, fits, cells, pm)
    row = run_variant(ok, hi, "g", pm, f"K={k}", seed=100)
    results[k] = dict(fits=fits, cells=cells, r=r, r_opt=r_opt, os=os_, row=row)

# ---------------------------------------------------------------------------------------------------------------------
say()
say("## 1. Inside the top stakes third: challenges by teams against the fitted model's (K = 3, pitches with a challenge held)")
say()
os3 = results[3]["os"]
# expected challenges of the K = 3 model at the inventory teams held (no replay): Phi((x - tau_cell) / sigma)
from scipy.stats import norm  # noqa: E402
exp3 = np.zeros(len(os3))
for s in ("bat", "fld"):
    look = dict(zip(results[3]["cells"][s], results[3]["fits"][s]["tau"]))
    m = (os3["role"] == s).values & (os3["tokens_obs"].values >= 1)
    tau_ = os3.loc[m, "cell"].map(look).astype(float).values
    exp3[m] = np.where(np.isfinite(tau_), norm.cdf((os3.loc[m, "x"].values - tau_) / results[3]["fits"][s]["sigma"]), 0.0)
os3 = os3.assign(exp_model=exp3)
held = os3[os3["tokens_obs"] >= 1]
bins = [POOLED[1], 0.02, 0.03, 0.05, 0.10, 9.9]
labels = ["1.26 to 2", "2 to 3", "3 to 5", "5 to 10", "10 or more"]
say("| Stakes, points | Pitches | Team challenges | Model's expected | Ratio | Team value | Model value |")
say("|---|---|---|---|---|---|---|")
for lo, hi_, lab in zip(bins[:-1], bins[1:], labels):
    q = held[(held["g"] >= lo) & (held["g"] < hi_)]
    tv = 100 * (q["challenged"] * q["truth"] * q["g"]).sum() / N_TG; mv = 100 * (q["exp_model"] * q["truth"] * q["g"]).sum() / N_TG
    say(f"| {lab} | {len(q):,} | {int(q['challenged'].sum()):,} | {q['exp_model'].sum():,.1f} | {q['challenged'].sum() / q['exp_model'].sum():.2f} | {tv:.3f} | {mv:.3f} |")
q = held[held["g"] < POOLED[1]]
say(f"| below 1.26 (lower two thirds) | {len(q):,} | {int(q['challenged'].sum()):,} | {q['exp_model'].sum():,.1f} | {q['challenged'].sum() / q['exp_model'].sum():.2f} | "
    f"{100 * (q['challenged'] * q['truth'] * q['g']).sum() / N_TG:.3f} | {100 * (q['exp_model'] * q['truth'] * q['g']).sum() / N_TG:.3f} |")
say()
say("The model's expected challenges use the cell threshold at the inventory the team held, so the two columns are on the same pitches.")

# ---------------------------------------------------------------------------------------------------------------------
say()
say("## 2. The model refit with K stakes classes")
say()
obs_val = 100 * (o["challenged"] * o["truth"] * o["g"]).sum() / N_TG
obs_ch = o["challenged"].sum() / N_TG; obs_ov = (o["challenged"] * o["truth"]).sum() / N_TG
say(f"Teams: value {obs_val:.3f}, challenges {obs_ch:.3f}, overturned calls {obs_ov:.3f} per team-game.")
say()
say("| K | Cells, batters and fielding | Noise, batters | Noise, fielding | Log-likelihood, both sides | Replayed model: value | challenges | overturned | Shortfall against teams | Benchmark | Capture |")
say("|---|---|---|---|---|---|---|---|---|---|---|")
for k in KS:
    R = results[k]; f = R["fits"]; r = R["r"]; row = R["row"]
    val = 100 * r["gain"].sum() / N_TG; used = r["used"].sum() / N_TG; succ = r["succ"].sum() / N_TG
    R["val"] = val
    say(f"| {k} | {len(R['cells']['bat'])} and {len(R['cells']['fld'])} | {f['bat']['sigma']:.3f} | {f['fld']['sigma']:.3f} | {-(f['bat']['nll'] + f['fld']['nll']):,.1f} | "
        f"{val:.3f} | {used:.3f} | {succ:.3f} | {obs_val - val:.3f} | {row['opt_pp']:.3f} | {row['capture']:.3f} |")
say()
gap3 = results[3]["row"]["opt_pp"] - obs_val
say(f"The allocation gap in the K = 3 row is {gap3:.3f}; the K = 3 shortfall is {(obs_val - results[3]['val']) / gap3:.0%} of it.")
say("The benchmark and capture columns follow Table A1: one perception stream for the solver, 60 perception draws for the score. "
    "The K = 3 row is the primary row of the nightly robustness table of Nov 29 (results/2026-11-29/tier1_robustness_2026_nightly_2026-11-29.csv); "
    "Table A1 prints the frozen run of Nov 1 (2.553 and 0.823). The benchmark moves by up to 0.02 between runs of the same code, which is more than it moves across K.")
f3, f12 = results[3]["fits"], results[KS[-1]]["fits"]
say(f"From K = 3 to K = {KS[-1]} the scales change by {100 * (f12['bat']['sigma'] / f3['bat']['sigma'] - 1):+.2f}% (batters) and "
    f"{100 * (f12['fld']['sigma'] / f3['fld']['sigma'] - 1):+.2f}% (fielding side), and the shortfall falls by "
    f"{100 * (1 - (obs_val - results[KS[-1]]['val']) / (obs_val - results[3]['val'])):.0f}%.")
say(f"The replayed model is averaged over {REPLAY_DRAWS} draws of its decisions (seed {REPLAY_SEED}); results/2026-09-28/tier1_results_2026.json has the "
    "K = 3 replay from the season run at 1.957.")

# ---------------------------------------------------------------------------------------------------------------------
say()
say("## 3. Value by pooled stakes third")
say()
say("| Policy | Low | Mid | High | All |")
say("|---|---|---|---|---|")


def by_third(frame, col):
    v = 100 * (frame[col] * frame["truth"] * frame["g"]).groupby(frame["third"]).sum() / N_TG
    return v.reindex(["low", "mid", "high"]).values


t_ = by_third(os3, "challenged"); say(f"| Teams | {t_[0]:.3f} | {t_[1]:.3f} | {t_[2]:.3f} | {t_.sum():.3f} |")
for k in KS:
    m_ = by_third(results[k]["os"], "prop_model"); say(f"| Replayed model, K = {k} | {m_[0]:.3f} | {m_[1]:.3f} | {m_[2]:.3f} | {m_.sum():.3f} |")
b_ = by_third(os3, "prop_opt"); say(f"| Benchmark (K = 3 scales, 60 draws) | {b_[0]:.3f} | {b_[1]:.3f} | {b_[2]:.3f} | {b_.sum():.3f} |")

# ---------------------------------------------------------------------------------------------------------------------
say()
say("## 4. Out of time: fit through July 31, the fitted model replayed on August-September")
say()
tr_m = (o["game_date"] <= "2026-07-31").values
o_tr, o_te = o[tr_m].copy(), o[~tr_m].copy()
n_te = o_te.groupby(["game_pk", "team_home"]).ngroups
n_tr = o_tr.groupby(["game_pk", "team_home"]).ngroups
te_val = 100 * (o_te["challenged"] * o_te["truth"] * o_te["g"]).sum() / n_te
hi_te = hi[hi["game_id"].isin(set(o_te["game_pk"]))]
say(f"{o_tr['game_pk'].nunique():,} games through July 31 and {o_te['game_pk'].nunique():,} after; {n_te:,} team-games and {len(o_te):,} opportunities in the later window. "
    f"Teams there: value {te_val:.3f}, challenges {o_te['challenged'].sum() / n_te:.3f}, overturned calls {(o_te['challenged'] * o_te['truth']).sum() / n_te:.3f} per team-game. "
    f"Through July 31 teams made {o_tr['challenged'].sum() / n_tr:.3f} challenges per team-game ({int(o_tr['challenged'].sum()):,} in {n_tr:,} team-games).")
say()
say("| K | Noise, batters | Noise, fielding | Replayed model: value | challenges | overturned | Shortfall against teams |")
say("|---|---|---|---|---|---|---|")
for k in KS:
    lev = np.zeros(len(o), dtype=int)
    for s in ("bat", "fld"):
        m = (o["side"] == s).values
        cuts = o.loc[m & tr_m, "g"].quantile([i / k for i in range(1, k)]).values           # classes cut on the fitting window
        lev[m] = np.searchsorted(cuts, o.loc[m, "g"].values, side="right")
    cell = (o["inn_band"].astype(str) + "|" + o["tok"].astype(str) + "|s" + pd.Series(lev, index=o.index).astype(str) + "|" + o["cnt"].astype(str)).values
    a_tr, a_te = o_tr.assign(cell=cell[tr_m]), o_te.assign(cell=cell[~tr_m])
    cells = {s: sorted(a_tr.loc[(a_tr["side"] == s) & (a_tr["tokens"] >= 1), "cell"].unique()) for s in ("bat", "fld")}
    fits = {s: fit_side(a_tr, s, cells[s]) for s in ("bat", "fld")}
    if k == 3:
        assert abs(fits["bat"]["sigma"] - 3.061) < 0.002 and abs(fits["fld"]["sigma"] - 1.899) < 0.002, (fits["bat"]["sigma"], fits["fld"]["sigma"])
    pm_ = {}
    for s in ("bat", "fld"):
        grid, p_m = posterior_pm(a_tr.loc[a_tr["side"] == s, "x_margin"].values, fits[s]["sigma"]); pm_[s] = (grid, p_m, fits[s]["sigma"])
    op = pd.DataFrame({"game_id": a_te["game_pk"].values, "team_home": a_te["team_home"].values, "h": a_te["h"].values,
                       "score_diff_home": a_te["sd_home"].values, "g": a_te["g"].values, "p": 0.0, "outs": a_te["outs"].values,
                       "x": a_te["x_margin"].values, "truth": a_te["truth"].values, "role": a_te["side"].values,
                       "inning": a_te["inning"].values, "abi": a_te["atBatIndex"].values, "evi": a_te["eventIndex"].values, "cell": a_te["cell"].values})
    os_ = F.make_arrays(op.sort_values(["game_id", "abi", "evi"]).reset_index(drop=True), hi_te)["op_sorted"]
    tau = np.full((len(os_), 2), np.nan); role = os_["role"].values
    for s in ("bat", "fld"):
        look = dict(zip(cells[s], fits[s]["tau"])); m = role == s
        parts = os_.loc[m, "cell"].str.split("|", expand=True)
        for t in (1, 2):
            tau[m, t - 1] = (parts[0] + "|" + str(t) + "|" + parts[2] + "|" + parts[3]).map(look).astype(float).values
    # the fitted model's own policy does not read the continuation values, so an array of zeros stands in for them
    r, _ = F.simulate_fast(os_, np.zeros((F.HMAX + 2, F.ND, 3, 3)), pm_, "observed_model", D=REPLAY_DRAWS, seed=REPLAY_SEED, tau_opp=tau,
                           sig_obs=np.array([fits["bat"]["sigma"], fits["fld"]["sigma"]]))
    val = 100 * r["gain"].sum() / n_te
    say(f"| {k} | {fits['bat']['sigma']:.3f} | {fits['fld']['sigma']:.3f} | {val:.3f} | {r['used'].sum() / n_te:.3f} | {r['succ'].sum() / n_te:.3f} | {te_val - val:.3f} |")
say()
say("The stakes classes, the thresholds and the scales are those of the fit through July 31; a cell that has no pitch in the fitting window is never challenged.")

if OUT:
    with open(OUT, "w") as fh:
        fh.write("\n".join(LINES) + "\n")
