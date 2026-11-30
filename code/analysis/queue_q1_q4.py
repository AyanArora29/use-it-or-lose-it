"""Queue items Q1-Q4 in one pass (Nov 1, 2026).
Q1 Brier of our pre-pitch WP vs Statcast home_win_exp on realized outcomes.
Q2 Value of challenges by role (pitchers-barred bound).
Q3 Full-season decomposition benchmark vs observed by side and inning band (benchmark propensities from a fresh
   optimal-policy run with the published C, 100 draws).
Q4 The paired opening example: a successful low-value challenge vs Quero.
"""
import sys, os, json, numpy as np, pandas as pd
D_DIR, OURS = sys.argv[1], sys.argv[2]
sys.path.insert(0, os.path.join(OURS, "code", "engine")); sys.path.insert(0, os.path.join(OURS, "code", "analysis"))
from dp_fast import DMAX, HMAX
from dp import add_breakeven, build_card, card_lookup

o = pd.read_parquet(f"{D_DIR}/opps_2026.parquet"); o = o[o["pos_pitcher"] == 0].copy()
o["side"] = np.where(o["call_original"] == "C", "bat", "fld")
C = np.load(f"{D_DIR}/dp_C_2026.npy"); pmz = np.load(f"{D_DIR}/perception_pm_2026.npz")
SIG = {"bat": float(pmz["sigma_bat"]), "fld": float(pmz["sigma_fld"])}; PM = {s: (pmz[f"grid_{s}"], pmz[f"p_{s}"]) for s in ("bat", "fld")}
n_tg = o.groupby(["game_pk", "team_home"]).ngroups
out = []

# ---------------- Q1: Brier of pre-pitch WP vs Statcast --------------------------------------------------------------
sc = pd.read_parquet(f"{D_DIR}/statcast_2026.parquet", columns=["game_pk", "game_type", "at_bat_number", "pitch_number", "post_home_score", "post_away_score"])
sc = sc[sc["game_type"] == "R"].sort_values(["game_pk", "at_bat_number", "pitch_number"])
last = sc.groupby("game_pk").tail(1); res = pd.Series((last["post_home_score"] > last["post_away_score"]).astype(float).values, index=last["game_pk"].values)
o["home_win"] = o["game_pk"].map(res)
m = o.dropna(subset=["home_win", "home_win_exp"])
def brier(p, y): return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))
b_ours = brier(m["wp_home_pre_v2"], m["home_win"]); b_v1 = brier(m["wp_home_pre"], m["home_win"]); b_sav = brier(m["home_win_exp"], m["home_win"])
# calibration in 20 equal-mass bins
def calib(p, y, bins=20):
    q = pd.qcut(pd.Series(p).rank(method="first"), bins, labels=False)
    t = pd.DataFrame({"p": p, "y": y, "b": q}).groupby("b").agg(n=("y", "size"), predicted=("p", "mean"), observed=("y", "mean"))
    return t
cal_ours = calib(m["wp_home_pre_v2"].values, m["home_win"].values); cal_sav = calib(m["home_win_exp"].astype(float).values, m["home_win"].values)
ece_ours = float((cal_ours["n"] * (cal_ours["predicted"] - cal_ours["observed"]).abs()).sum() / cal_ours["n"].sum())
ece_sav = float((cal_sav["n"] * (cal_sav["predicted"] - cal_sav["observed"]).abs()).sum() / cal_sav["n"].sum())
games_scored = m["game_pk"].nunique()
out.append(f"## Q1. Pre-pitch win probability against realized outcomes\n\nOn {len(m):,} eligible called pitches in {games_scored:,} games with a recorded final score, the Brier score of our primary count-composed win probability (wp_home_pre_v2) is {b_ours:.4f}; the direct count-level model (wp_home_pre) {b_v1:.4f}; Statcast's published home_win_exp {b_sav:.4f}. Expected calibration error over 20 equal-mass bins: ours {ece_ours:.4f}, Statcast {ece_sav:.4f}. Pitch-level observations within a game are not independent, so these are descriptive comparisons on the same pitches, not tests.\n\nCalibration, ours (20 bins):\n\n{cal_ours.round(4).to_string()}\n\nCalibration, Statcast:\n\n{cal_sav.round(4).to_string()}\n")
sent_q1 = f"Against realized game outcomes on the same {len(m):,} pitches, the Brier score is {b_ours:.4f} for our primary win probability and {b_sav:.4f} for Statcast's published value (expected calibration error {ece_ours:.3f} vs {ece_sav:.3f})."

# ---------------- Q2: value of challenges by role ----------------------------------------------------------------------
ch = o[o["challenged"] == 1]
rows = []
for r, d in ch.groupby("role"):
    rows.append(dict(role=r, n=len(d), overturn=round(d["truth"].mean(), 3), value_pp_per_team_game=round((d["g"] * d["truth"]).sum() * 100 / n_tg, 3)))
q2 = pd.DataFrame(rows)
tot = (ch["g"] * ch["truth"]).sum() * 100 / n_tg
out.append(f"## Q2. Value of observed challenges by role, full season\n\n{q2.to_string(index=False)}\n\nTotal {tot:.3f} pp per team-game ({n_tg:,} team-games). Pitchers made {int(q2.loc[q2.role=='pitcher','n'].iloc[0])} of {len(ch):,} challenges ({q2.loc[q2.role=='pitcher','n'].iloc[0]/len(ch)*100:.1f}%) worth {q2.loc[q2.role=='pitcher','value_pp_per_team_game'].iloc[0]:.3f} pp per team-game, so barring pitchers from challenging (the Reds' internal rule) costs at most {q2.loc[q2.role=='pitcher','value_pp_per_team_game'].iloc[0]/tot*100:.1f}% of realized value if no catcher picks up the call, and less if catchers do.\n")
pv = float(q2.loc[q2.role == "pitcher", "value_pp_per_team_game"].iloc[0]); pn = int(q2.loc[q2.role == "pitcher", "n"].iloc[0]); po = float(q2.loc[q2.role == "pitcher", "overturn"].iloc[0])
sent_q2 = f"Barring pitchers from challenging, the Reds' internal rule, is close to free: pitchers made {pn} challenges in 2026 ({pn/len(ch)*100:.1f}% of all challenges) at a {po*100:.0f}% overturn rate, worth {pv:.2f} points per team-game, {pv/tot*100:.1f}% of realized value, and a catcher can make the same challenge."

# ---------------- Q3: full-season decomposition (fresh optimal run, 100 draws) ----------------------------------------
o = o.sort_values(["game_pk", "atBatIndex", "eventIndex"]).reset_index(drop=True)
rng = np.random.default_rng(7); D = 100; prop = np.zeros(len(o))
for (gid, th), grp in o.groupby(["game_pk", "team_home"], sort=False):
    idx = grp.index.values; n = len(grp)
    x = grp["x_margin"].values; g = grp["g"].values; truth = grp["truth"].values.astype(bool); side = grp["side"].values
    inn = grp["inning"].values; h = np.minimum(grp["h"].values, HMAX); outs = grp["outs"].values
    d = (np.clip(np.where(th == 1, grp["sd_home"].values, -grp["sd_home"].values), -DMAX, DMAX) + DMAX).astype(int)
    tok = np.full(D, 2, dtype=np.int8); last_inn = 0
    for i in range(n):
        if inn[i] >= 10 and inn[i] != last_inn: tok = np.where(tok == 0, 1, tok)
        last_inn = max(last_inn, inn[i]); alive = tok > 0
        if not alive.any(): continue
        mm = x[i] + SIG[side[i]] * rng.standard_normal(D); p = np.interp(mm, *PM[side[i]])
        mtv = C[h[i], d[i], outs[i], tok] - C[h[i], d[i], outs[i], np.maximum(tok - 1, 0)]
        go = (p * g[i] > (1 - p) * mtv) & alive
        prop[idx[i]] = go.mean(); tok = np.where(go & ~truth[i], tok - 1, tok)
o["val_opt"] = prop * o["g"] * o["truth"]; o["val_obs"] = o["challenged"] * o["g"] * o["truth"]
o["inn_band"] = pd.cut(o["inning"], [0, 3, 6, 8, 99], labels=["1-3", "4-6", "7-8", "9+"])
dec = o.groupby("inn_band", observed=True)[["val_opt", "val_obs"]].sum() * 100 / n_tg; dec["missed"] = dec["val_opt"] - dec["val_obs"]; dec["share"] = dec["missed"] / dec["missed"].sum()
sd = o.groupby("side")[["val_opt", "val_obs"]].sum() * 100 / n_tg; sd["missed"] = sd["val_opt"] - sd["val_obs"]; sd["share"] = sd["missed"] / sd["missed"].sum()
cross = o.groupby(["side", "inn_band"], observed=True)[["val_opt", "val_obs"]].sum() * 100 / n_tg; cross["missed"] = cross["val_opt"] - cross["val_obs"]
out.append(f"## Q3. Full-season decomposition, benchmark vs observed (pp per team-game; benchmark from a 100-draw run of the published policy: total {o['val_opt'].sum()*100/n_tg:.3f} vs observed {o['val_obs'].sum()*100/n_tg:.3f})\n\nBy inning band:\n\n{dec.round(3).to_string()}\n\nBy side:\n\n{sd.round(3).to_string()}\n\nSide x inning band:\n\n{cross.round(3).to_string()}\n")
sent_q3 = (f"Over the full season the first three innings hold {dec.loc['1-3','share']*100:.0f}% of the gap and innings four through six another {dec.loc['4-6','share']*100:.0f}%; "
           f"batters account for {sd.loc['bat','share']*100:.0f}% of the gap and the fielding side {sd.loc['fld','share']*100:.0f}%.")

# ---------------- Q4: the paired opening example ----------------------------------------------------------------------
ob = add_breakeven(o.rename(columns={"sd_home": "score_diff_home"}), C)
succ = ob[(ob["challenged"] == 1) & (ob["truth"] == 1)].copy()
succ["absd"] = np.abs(np.where(succ["team_home"] == 1, succ["score_diff_home"], -succ["score_diff_home"]))
cand = succ[(succ["inning"] <= 4) & (succ["absd"] >= 4) & (succ["on1"] + succ["on2"] + succ["on3"] == 0) & (succ["balls"] + succ["strikes"] <= 1)].sort_values("g").head(5)
quero = ob[(ob["game_pk"] == 824614) & (ob["challenged"] == 1) & (ob["truth"] == 1)].sort_values("g", ascending=False).head(1)
cols = ["game_date", "home_team", "away_team", "inning", "bat_home", "team_home", "score_diff_home", "balls", "strikes", "outs", "role", "challenger_name", "g", "pstar_t2", "pstar_t1", "tokens"]
out.append(f"## Q4. Opening pair candidates\n\nQuero (game 824614):\n\n{quero[cols].round(4).to_string(index=False)}\n\nLow-value successful challenges, innings 1-4, margin 4+ runs, bases empty, 0-0 or 0-1 count (smallest g first):\n\n{cand[cols].round(4).to_string(index=False)}\n")
open(f"{D_DIR}/queue_q1_q4.md", "w").write("\n".join(out)); print("\n".join(out)); print("\nSENTENCES\n" + sent_q1 + "\n" + sent_q2 + "\n" + sent_q3)
json.dump({"q1": sent_q1, "q2": sent_q2, "q3": sent_q3}, open(f"{D_DIR}/queue_q1_q4_sentences.json", "w"), indent=1)
