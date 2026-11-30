"""Referee pre-read objection 5 (iv): capture by month, observed and benchmark value per team-game, full season, published
continuation values (dp_C_2026.npy), fitted noise, 200 perception draws, seed 7. Also the side split of the gap by month.
Usage: python by_month_09.py <data_dir> <repo_dir>"""
import os, sys, json, numpy as np, pandas as pd, warnings
D_DIR, OURS = sys.argv[1], sys.argv[2]
sys.path.insert(0, os.path.join(OURS, "code", "engine")); sys.path.insert(0, os.path.join(OURS, "code", "analysis"))
import dp_fast as F
from perception_fit_2026 import add_cells
from tier1_dp_2026 import half_inning_paths, load_pm
warnings.simplefilter("ignore", RuntimeWarning)
o = pd.read_parquet(f"{D_DIR}/opps_2026.parquet"); o = o[o["pos_pitcher"] == 0].copy()
fit = json.load(open(f"{D_DIR}/perception_fit_2026.json")); o, _ = add_cells(o, {k: tuple(v) for k, v in fit["lev_q"].items()})
pm = load_pm(f"{D_DIR}/perception_pm_2026.npz"); C = np.load(f"{D_DIR}/dp_C_2026.npy")
hi = half_inning_paths(f"{D_DIR}/statcast_2026.parquet", set(o["game_pk"]))
rng = np.random.default_rng(100); sig = np.where(o["side"] == "bat", pm["bat"][2], pm["fld"][2]); m = o["x_margin"].values + rng.normal(0, 1, len(o)) * sig
p = np.where(o["side"] == "bat", np.interp(m, pm["bat"][0], pm["bat"][1]), np.interp(m, pm["fld"][0], pm["fld"][1]))
op = pd.DataFrame({"game_id": o["game_pk"].values, "team_home": o["team_home"].values, "h": o["h"].values, "score_diff_home": o["sd_home"].values, "g": o["g"].values, "p": p,
                   "outs": o["outs"].values, "x": o["x_margin"].values, "truth": o["truth"].values, "role": o["side"].values, "inning": o["inning"].values,
                   "balls": o["balls"].values, "strikes": o["strikes"].values, "challenged": o["challenged"].values, "overturned": o["isOverturned"].values,
                   "abi": o["atBatIndex"].values, "evi": o["eventIndex"].values, "game_date": o["game_date"].values}).sort_values(["game_id", "abi", "evi"]).reset_index(drop=True)
A = F.make_arrays(op, hi); os_ = A["op_sorted"]
r_opt, prop = F.simulate_fast(os_, C, pm, "optimal", D=200, seed=7)
tg = os_.groupby(["game_id", "team_home"]).agg(obs=("g", lambda s: 0)).reset_index()  # placeholder frame for keys
obs_tg = os_.assign(v=os_["g"] * os_["challenged"] * os_["truth"]).groupby(["game_id", "team_home"]).agg(obs=("v", "sum"), date=("game_date", "first")).reset_index()
r = r_opt.merge(obs_tg, on=["game_id", "team_home"]); r["month"] = pd.to_datetime(r["date"]).dt.month
by = r.groupby("month").agg(team_games=("gain", "size"), observed=("obs", "mean"), benchmark=("gain", "mean"))
by["observed"] *= 100; by["benchmark"] *= 100; by["capture"] = by["observed"] / by["benchmark"]; by["gap"] = by["benchmark"] - by["observed"]
# side split of the gap by month: expected benchmark value by side from prop * g * truth
os_["exp_gain_opt"] = prop * os_["g"] * os_["truth"]; os_["obs_gain"] = os_["g"] * os_["challenged"] * os_["truth"]; os_["month"] = pd.to_datetime(os_["game_date"]).dt.month
side = os_.groupby(["month", "role"]).agg(opt=("exp_gain_opt", "sum"), obs=("obs_gain", "sum")).reset_index()
ntg = r.groupby("month").size(); side["gap_pp"] = (side["opt"] - side["obs"]) / side["month"].map(ntg) * 100
piv = side.pivot(index="month", columns="role", values="gap_pp"); piv["bat_share"] = piv["bat"] / (piv["bat"] + piv["fld"])
print(by.round(3).to_string()); print(piv.round(3).to_string())
tot_obs = r["obs"].mean() * 100; tot_opt = r["gain"].mean() * 100; print(f"season: observed {tot_obs:.3f}, benchmark {tot_opt:.3f}, capture {tot_obs/tot_opt:.3f}")
by.join(piv).to_csv(f"{D_DIR}/capture_by_month.csv")
