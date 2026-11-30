"""Appendix F on the full season (number audit, inconsistency 5): two-cycle diagnostics of the primary policy iteration on the
2,425-game 2026 streams, and a damped iteration as the fix the referee asked about.

Same inputs as the published headline: release opps_2026.parquet (position-player pitches excluded), perception_pm_2026.npz,
statcast_2026.parquet for half-inning score paths; dp_fast.make_arrays / solve_fast / simulate_fast from the public engine.
Reports: residual (max |C_61 - C_60|), number of changed cells, V(2) at the first pitch of a tied game for both phases, the
benchmark value under each phase with identical draws (D = 200, seed 7, the headline's setting), the damped iteration
(C <- (C + T C)/2) residual and value, and the 40-update solve used by the robustness rows.
Since 2026-11-29 it also counts the decisions that flip between the two phases of the cycle and how close to indifference they sit.
Usage: python solver_diag_05.py <data_dir> <repo_dir>
"""
import os, sys, time, json, warnings, numpy as np, pandas as pd
D_DIR, OURS = sys.argv[1], sys.argv[2]
sys.path.insert(0, os.path.join(OURS, "code", "engine")); sys.path.insert(0, os.path.join(OURS, "code", "analysis"))
import dp_fast as F
from perception_fit_2026 import add_cells
from tier1_dp_2026 import half_inning_paths, load_pm
warnings.simplefilter("ignore", RuntimeWarning)
t0 = time.time(); log = lambda m: print(f"[{time.time()-t0:5.0f}s] {m}", flush=True)
o = pd.read_parquet(f"{D_DIR}/opps_2026.parquet"); o = o[o["pos_pitcher"] == 0].copy()
fit = json.load(open(f"{D_DIR}/perception_fit_2026.json")); o, _ = add_cells(o, {k: tuple(v) for k, v in fit["lev_q"].items()})
pm = load_pm(f"{D_DIR}/perception_pm_2026.npz")
hi = half_inning_paths(f"{D_DIR}/statcast_2026.parquet", set(o["game_pk"]))
rng = np.random.default_rng(100)
sig = np.where(o["side"] == "bat", pm["bat"][2], pm["fld"][2]); m = o["x_margin"].values + rng.normal(0, 1, len(o)) * sig
p = np.where(o["side"] == "bat", np.interp(m, pm["bat"][0], pm["bat"][1]), np.interp(m, pm["fld"][0], pm["fld"][1]))
op = pd.DataFrame({"game_id": o["game_pk"].values, "team_home": o["team_home"].values, "h": o["h"].values, "score_diff_home": o["sd_home"].values,
                   "g": o["g"].values, "p": p, "outs": o["outs"].values, "x": o["x_margin"].values, "truth": o["truth"].values, "role": o["side"].values,
                   "inning": o["inning"].values, "balls": o["balls"].values, "strikes": o["strikes"].values, "challenged": o["challenged"].values,
                   "overturned": o["isOverturned"].values, "abi": o["atBatIndex"].values, "evi": o["eventIndex"].values}).sort_values(["game_id", "abi", "evi"]).reset_index(drop=True)
A = F.make_arrays(op, hi); os_ = A["op_sorted"]; n_tg = os_.groupby(["game_id", "team_home"]).ngroups
DMAX = F.DMAX
log(f"arrays built: {len(os_):,} opportunities, {n_tg:,} team-games")


def value(C, D=200, seed=7):
    r, _ = F.simulate_fast(os_, C, pm, "optimal", D=D, seed=seed); return r["gain"].sum() / n_tg * 100


res = {}
diag = {}; V60, C60 = F.solve_fast(A, n_iter=60, tol=1e-7, diagnostics=diag); res["iter60"] = dict(diag=diag)
V61, C61 = F.solve_fast(A, C0=C60, n_iter=1, tol=1e-7)
V62, C62 = F.solve_fast(A, C0=C61, n_iter=1, tol=1e-7)
d61 = np.abs(C61 - C60); d62 = np.abs(C62 - C61); cyc = np.abs(C62 - C60)
res["cycle"] = dict(residual_60_to_61=float(d61.max()), changed_cells_60_to_61=int((d61 > 1e-9).sum()), residual_61_to_62=float(d62.max()),
                    two_step_return=float(cyc.max()), V2_first_pitch_tie_phase60=float(V60[1, DMAX, 2] * 100), V2_phase61=float(V61[1, DMAX, 2] * 100))
log(f"60-update solve: last update {diag['last_update']:.3g}; C61-C60 max {d61.max():.3g} in {int((d61>1e-9).sum())} cells; C62-C60 max {cyc.max():.3g} (two-cycle if ~0); "
    f"V(2) first pitch tie: {V60[1,DMAX,2]*100:.3f} (phase 60) vs {V61[1,DMAX,2]*100:.3f} (phase 61)")
# which decisions flip between the two phases (added 2026-11-29): the solver's rule at every pitch, for one and for two challenges
# held, under the continuation values of phase 60 and of phase 61, and how far from indifference the flipped decisions sit
g_, p_, o_, d_, h_ = A["g"], A["p"], A["outs"], A["d_pitch"], A["h"]
rule = lambda C: np.stack([p_ * (g_ + C[h_, d_, o_, t]) + (1 - p_) * C[h_, d_, o_, t - 1] > C[h_, d_, o_, t] for t in (1, 2)])
edge = np.stack([np.abs(p_ * g_ - (1 - p_) * (C60[h_, d_, o_, t] - C60[h_, d_, o_, t - 1])) for t in (1, 2)]) * 100
r60, r61, r62 = rule(C60), rule(C61), rule(C62); flip = r60 != r61
res["cycle"].update(decisions=int(flip.size), challenges_phase60=int(r60.sum()), flips_60_to_61=int(flip.sum()), flips_60_to_62=int((r60 != r62).sum()),
                    pitches_with_a_flip=int(flip.any(0).sum()), flip_distance_from_indifference_points_median=float(np.median(edge[flip])),
                    flip_distance_from_indifference_points_max=float(edge[flip].max()), all_decisions_distance_from_indifference_points_median=float(np.median(edge)))
log(f"decisions (pitch x challenges held): {flip.size:,}; the rule challenges on {int(r60.sum()):,} in phase 60; {int(flip.sum())} flip between phases 60 and 61 "
    f"(on {int(flip.any(0).sum())} pitches), {int((r60 != r62).sum())} between 60 and 62; flipped decisions sit {np.median(edge[flip]):.5f} points from indifference at the median "
    f"and {edge[flip].max():.5f} at most, against {np.median(edge):.3f} for the median decision")
v60 = value(C60); v61 = value(C61); res["cycle"].update(benchmark_phase60=v60, benchmark_phase61=v61)
log(f"benchmark with identical draws (D=200, seed 7): phase 60 {v60:.4f} pp, phase 61 {v61:.4f} pp, difference {v61-v60:+.4f}")
# 40-update solve (robustness rows) with D=60 and D=200
V40, C40 = F.solve_fast(A, n_iter=40, tol=1e-7); v40_60 = value(C40, D=60); v40_200 = value(C40)
res["iter40"] = dict(V2=float(V40[1, DMAX, 2] * 100), benchmark_D60=v40_60, benchmark_D200=v40_200, max_abs_C_diff_vs_60=float(np.abs(C40 - C60).max()))
log(f"40-update solve: V(2) {V40[1,DMAX,2]*100:.3f}; benchmark D=60 {v40_60:.4f}, D=200 {v40_200:.4f}; max |C40 - C60| {np.abs(C40-C60).max():.3g}")
# damped iteration: C <- (C + T C) / 2 from zero, 120 steps
C = np.zeros_like(C60); hist = []
for k in range(120):
    _, TC = F.solve_fast(A, C0=C, n_iter=1, tol=1e-7); Cn = 0.5 * (C + TC); hist.append(float(np.abs(Cn - C).max())); C = Cn
Vd, Cd = F.solve_fast(A, C0=C, n_iter=1, tol=1e-7)  # one undamped update to read V; also measures the fixed-point residual
resid_d = float(np.abs(Cd - C).max()); vd = value(C)
res["damped"] = dict(steps=120, last_step_change=hist[-1], undamped_residual_at_end=resid_d, V2=float(Vd[1, DMAX, 2] * 100), benchmark=vd,
                     max_abs_C_diff_vs_phase60=float(np.abs(C - C60).max()), max_abs_C_diff_vs_phase61=float(np.abs(C - C61).max()))
log(f"damped iteration (120 half-steps): last change {hist[-1]:.3g}; undamped residual at the end {resid_d:.3g}; V(2) {Vd[1,DMAX,2]*100:.3f}; benchmark {vd:.4f} pp; "
    f"max |C_damped - C60| {np.abs(C-C60).max():.3g}, vs C61 {np.abs(C-C61).max():.3g}")
json.dump(res, open(f"{D_DIR}/solver_diag_fullseason.json", "w"), indent=1, default=float)
log("done")
