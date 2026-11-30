"""Run expectancy vs win probability as the challenge objective, on the same 2026 pitches.

Step A: RE288 table from Statcast 2023-2025 regular season (runs to the end of the half-inning from each base-out-count state,
        shrunk toward the base-out mean with weight LAMBDA, as in Pipping-Gamon et al. 2026). Bottom halves of innings 9+ are
        excluded (walk-off truncation).
Step B: RE gain of correcting each 2026 call: [R(ball) + RE(after ball)] - [R(strike) + RE(after strike)] (same for either side).
Step C: solve the paper's dynamic program with g = RE gain (same streams, same perception model) -> C_RE.
Step D: evaluate WP-policy (published C, g = WP) and RE-policy (C_RE, g = RE) on the actual streams with identical epsilon draws;
        report both in WP units and RE units, decision disagreement and where it sits, paired game bootstrap.

Corrected 2026-11-29: the disagreement rates divide disagreements by decisions with a challenge in hand under both policies.
Earlier runs (results/2026-11-01/run_re_vs_wp.log, results/2026-11-29/rerun_re_vs_wp_04.log) weighted an already-weighted
share by availability a second time and understated the rates: 1.80% overall where the right figure is 2.31%, and 5.16%
in the ninth inning or later with a margin of four or more where it is 10.87%. Values, intervals and Table 3 are unchanged.
"""
import os, sys, time, json, numpy as np, pandas as pd
from scipy.stats import norm

D_DIR, OURS = sys.argv[1], sys.argv[2]
DRAWS = int(sys.argv[3]) if len(sys.argv) > 3 else 100
LAMBDA = 100.0
sys.path.insert(0, os.path.join(OURS, "code", "engine")); sys.path.insert(0, os.path.join(OURS, "code", "analysis"))
from dp_fast import make_arrays, solve_fast, DMAX, HMAX   # noqa
from tier1_dp_2026 import half_inning_paths               # noqa
t0 = time.time()

# ---------- A. RE288 --------------------------------------------------------------------------------------------------
cols = ["game_pk", "game_type", "inning", "inning_topbot", "at_bat_number", "pitch_number", "balls", "strikes", "outs_when_up",
        "on_1b", "on_2b", "on_3b", "bat_score", "post_bat_score"]
frames = []
for y in (2023, 2024, 2025):
    s = pd.read_parquet(f"{D_DIR}/statcast_{y}.parquet", columns=cols)
    s = s[s["game_type"] == "R"]
    s = s[~((s["inning"] >= 9) & (s["inning_topbot"] == "Bot"))]           # walk-off truncation
    s = s.dropna(subset=["balls", "strikes", "outs_when_up", "bat_score", "post_bat_score"])
    s = s[(s["balls"] <= 3) & (s["strikes"] <= 2) & (s["outs_when_up"] <= 2)]
    key = ["game_pk", "inning", "inning_topbot"]
    fin = s.groupby(key)["post_bat_score"].max().rename("final_bat")
    s = s.merge(fin, left_on=key, right_index=True)
    s["Y"] = s["final_bat"] - s["bat_score"]
    s["b"] = s["on_1b"].notna().astype(int) + 2 * s["on_2b"].notna().astype(int) + 4 * s["on_3b"].notna().astype(int)
    frames.append(s[["b", "outs_when_up", "balls", "strikes", "Y"]].astype(int))
H = pd.concat(frames, ignore_index=True)
print(f"RE sample: {len(H):,} pitches 2023-25; mean runs remaining {H.Y.mean():.3f}")
bo = H.groupby(["b", "outs_when_up"])["Y"].mean()
cell = H.groupby(["b", "outs_when_up", "balls", "strikes"])["Y"].agg(["sum", "size"])
RE = np.zeros((8, 3, 4, 3))
for (b, o, ba, st), r in cell.iterrows():
    RE[b, o, ba, st] = (r["sum"] + LAMBDA * bo.loc[(b, o)]) / (r["size"] + LAMBDA)
# fill any empty cells with the base-out mean
for b in range(8):
    for o in range(3):
        for ba in range(4):
            for st in range(3):
                if RE[b, o, ba, st] == 0 and (b, o, ba, st) not in cell.index:
                    RE[b, o, ba, st] = bo.loc[(b, o)]
print("RE(0-0, empty, 0 out) =", round(RE[0, 0, 0, 0], 3), "; RE(3-2, loaded, 2 out) =", round(RE[7, 2, 3, 2], 3))

def re_gain(b, o, ba, st):
    """runs gained by the batting team if the call is a ball rather than a strike, from pre-pitch state"""
    # strike ruling
    if st == 2:
        o2 = o + 1
        v_strike = 0.0 if o2 >= 3 else RE[b, o2, 0, 0]
    else:
        v_strike = RE[b, o, ba, st + 1]
    # ball ruling
    if ba == 3:
        on1, on2, on3 = b & 1, (b >> 1) & 1, (b >> 2) & 1
        run = 1.0 if (on1 and on2 and on3) else 0.0
        n1 = 1; n2 = 1 if (on1 or on2) else 0; n3 = 1 if ((on1 and on2) or on3) else 0
        b2 = n1 + 2 * n2 + 4 * n3
        v_ball = run + RE[b2, o, 0, 0]
    else:
        v_ball = RE[b, o, ba + 1, st]
    return max(v_ball - v_strike, 0.0)

# ---------- B. opportunities with both gains ---------------------------------------------------------------------------
o = pd.read_parquet(f"{D_DIR}/opps_2026.parquet")
o = o[(o["pos_pitcher"] == 0) & o["call_original"].isin(["B", "C"])].copy()
o["side"] = np.where(o["call_original"] == "C", "bat", "fld")
o["b"] = o["on1"].astype(int) + 2 * o["on2"].astype(int) + 4 * o["on3"].astype(int)
gre = {}
o["g_re"] = [gre.setdefault((b, oo, ba, st), re_gain(b, oo, ba, st)) for b, oo, ba, st in zip(o["b"], o["outs"], o["balls"], o["strikes"])]
print(f"opps {len(o):,}; mean WP gain {o.g.mean()*100:.3f} pp, mean RE gain {o.g_re.mean():.4f} runs; corr(g_wp, g_re) = {np.corrcoef(o.g, o.g_re)[0,1]:.3f}")
o = o.sort_values(["game_pk", "atBatIndex", "eventIndex"]).reset_index(drop=True)
pmz = np.load(f"{D_DIR}/perception_pm_2026.npz"); SIG = {"bat": float(pmz["sigma_bat"]), "fld": float(pmz["sigma_fld"])}
PM = {s: (pmz[f"grid_{s}"], pmz[f"p_{s}"]) for s in ("bat", "fld")}
C_WP = np.load(f"{D_DIR}/dp_C_2026.npy")

# ---------- C. solve the DP under the RE objective --------------------------------------------------------------------
hi = half_inning_paths(f"{D_DIR}/statcast_2026.parquet", set(o["game_pk"]))
def streams(seed):
    rng = np.random.default_rng(seed)
    sig = np.where(o["side"] == "bat", SIG["bat"], SIG["fld"])
    m = o["x_margin"].values + rng.standard_normal(len(o)) * sig
    p = np.where(o["side"] == "bat", np.interp(m, *PM["bat"]), np.interp(m, *PM["fld"]))
    return pd.DataFrame({"game_id": o["game_pk"].values, "team_home": o["team_home"].values, "h": o["h"].values,
                         "score_diff_home": o["sd_home"].values, "g": o["g_re"].values, "p": p, "outs": o["outs"].values})
ops = []; his = []
for r in range(2):
    op_r = streams(100 + r); op_r["game_id"] = op_r["game_id"] * 10 + r; ops.append(op_r)
    his.append(hi.assign(game_id=hi["game_id"] * 10 + r))
diag = {}
t1 = time.time()
V_RE, C_RE = solve_fast(make_arrays(pd.concat(ops, ignore_index=True), pd.concat(his, ignore_index=True)), n_iter=60, diagnostics=diag)
print(f"RE DP solved in {time.time()-t1:.0f}s: {diag}; value of two tokens at first pitch, tie: {V_RE[1, DMAX, 2]:.4f} runs "
      f"(WP DP: {np.load(f'{D_DIR}/dp_V_2026.npy')[1, DMAX, 2]*100:.3f} pp)")
np.save(f"{D_DIR}/dp_C_RE_2026.npy", C_RE)

# ---------- D. paired evaluation ---------------------------------------------------------------------------------------
def simulate(op, D, seed=7):
    rng = np.random.default_rng(seed)
    rows = []; dis = []   # disagreement records
    for (gid, th), grp in op.groupby(["game_pk", "team_home"], sort=False):
        n = len(grp)
        x = grp["x_margin"].values; gw = grp["g"].values; gr = grp["g_re"].values; truth = grp["truth"].values.astype(bool)
        side = grp["side"].values; inn = grp["inning"].values; h = np.minimum(grp["h"].values, HMAX)
        d = (np.clip(np.where(th == 1, grp["sd_home"].values, -grp["sd_home"].values), -DMAX, DMAX) + DMAX).astype(int)
        outs = grp["outs"].values; pae = grp["pa_ending"].values
        eps = rng.standard_normal((n, D))
        res = {}
        gos = {}
        for pol, Cm, gg in (("wp", C_WP, gw), ("re", C_RE, gr)):
            tok = np.full(D, 2, dtype=np.int8); gain_w = np.zeros(D); gain_r = np.zeros(D); used = np.zeros(D); succ = np.zeros(D); last_inn = 0
            go_rec = np.zeros((n, D), dtype=bool); alive_rec = np.zeros((n, D), dtype=bool)
            for i in range(n):
                if inn[i] >= 10 and inn[i] != last_inn:
                    tok = np.where(tok == 0, 1, tok)
                last_inn = max(last_inn, inn[i])
                alive = tok > 0
                if not alive.any():
                    continue
                m = x[i] + SIG[side[i]] * eps[i]
                p = np.interp(m, *PM[side[i]])
                mtv = Cm[h[i], d[i], outs[i], tok] - Cm[h[i], d[i], outs[i], np.maximum(tok - 1, 0)]
                go = (p * gg[i] > (1 - p) * mtv) & alive
                go_rec[i] = go; alive_rec[i] = alive
                used += go; win = go & truth[i]
                gain_w += np.where(win, gw[i], 0.0); gain_r += np.where(win, gr[i], 0.0); succ += win
                tok = np.where(go & ~truth[i], tok - 1, tok)
            res[pol] = (gain_w.mean(), gain_r.mean(), used.mean(), succ.mean())
            gos[pol] = (go_rec, alive_rec)
        both_alive = gos["wp"][1] & gos["re"][1]
        diff = (gos["wp"][0] != gos["re"][0]) & both_alive
        # per-opportunity disagreement rate and direction
        dis.append(pd.DataFrame({"inning": inn, "absd": np.abs(d - DMAX), "pa_ending": pae, "g_wp": gw, "g_re": gr,
                                 "alive": both_alive.mean(1), "disagree": diff.mean(1),
                                 "wp_only": (gos["wp"][0] & ~gos["re"][0] & both_alive).mean(1),
                                 "re_only": (gos["re"][0] & ~gos["wp"][0] & both_alive).mean(1)}))
        rows.append((gid, th, *res["wp"], *res["re"]))
    r = pd.DataFrame(rows, columns=["game_pk", "team_home", "wp_gw", "wp_gr", "wp_used", "wp_succ", "re_gw", "re_gr", "re_used", "re_succ"])
    return r, pd.concat(dis, ignore_index=True)

r, dis = simulate(o, DRAWS)
ch = o[o["challenged"] == 1]
obs_w = (ch["g"] * ch["truth"]).sum() / len(r); obs_r = (ch["g_re"] * ch["truth"]).sum() / len(r)
print(f"\n== {len(r):,} team-games, {DRAWS} paired draws ==")
print(f"  observed realized      : {obs_w*100:.3f} WP pp | {obs_r:.4f} runs  per team-game")
print(f"  WP-objective policy    : {r.wp_gw.mean()*100:.3f} WP pp | {r.wp_gr.mean():.4f} runs | used {r.wp_used.mean():.3f}, succ {r.wp_succ.sum()/r.wp_used.sum():.3f}")
print(f"  RE-objective policy    : {r.re_gw.mean()*100:.3f} WP pp | {r.re_gr.mean():.4f} runs | used {r.re_used.mean():.3f}, succ {r.re_succ.sum()/r.re_used.sum():.3f}")
print(f"  capture, WP units: observed/WP-policy = {obs_w/r.wp_gw.mean():.3f}; RE units: observed/RE-policy = {obs_r/r.re_gr.mean():.3f}")
print(f"  WP value lost by using the RE policy : {(r.wp_gw.mean()-r.re_gw.mean())*100:+.3f} pp per team-game ({(r.wp_gw.mean()-r.re_gw.mean())/r.wp_gw.mean()*100:+.1f}% of the WP benchmark; "
      f"{(r.wp_gw.mean()-r.re_gw.mean())/(r.wp_gw.mean()-obs_w)*100:+.1f}% of the observed gap)")
print(f"  RE value lost by using the WP policy : {(r.re_gr.mean()-r.wp_gr.mean()):+.4f} runs per team-game ({(r.re_gr.mean()-r.wp_gr.mean())/r.re_gr.mean()*100:+.1f}% of the RE benchmark)")
# paired bootstrap on WP lost
G = r.groupby("game_pk")[["wp_gw", "re_gw"]].sum(); rng = np.random.default_rng(5); bs = []
for _ in range(2000):
    smp = G.sample(len(G), replace=True, random_state=int(rng.integers(1e9))); bs.append((smp.wp_gw.sum() - smp.re_gw.sum()) / len(r) * 100)
print(f"  95% paired game bootstrap of WP lost: {np.percentile(bs, 2.5):+.3f} to {np.percentile(bs, 97.5):+.3f} pp")
# disagreement. "alive", "disagree", "wp_only" and "re_only" are each a share of the D draws for one pitch, and the last three
# already require both policies to hold a challenge. The rate among decisions with a challenge in hand is therefore
# sum(disagree) / sum(alive). (Through 2026-11-29 this block took an average of "disagree" weighted by "alive", which counts
# availability twice and understates the rate wherever a challenge is often gone, most of all late in games.)
a = dis[dis["alive"] > 0].copy()
tot = a["alive"].sum()
print(f"\n  decision disagreement on decisions with a challenge in hand: {a['disagree'].sum()/tot*100:.2f}% "
      f"(WP challenges, RE passes: {a['wp_only'].sum()/tot*100:.2f}%; RE challenges, WP passes: {a['re_only'].sum()/tot*100:.2f}%); "
      f"decisions with a challenge in hand under both policies: {tot:,.0f} per draw of {len(dis):,} pitches")
a["inn_band"] = pd.cut(a["inning"], [0, 3, 6, 8, 99], labels=["1-3", "4-6", "7-8", "9+"])
a["margin"] = pd.cut(a["absd"], [-1, 0, 1, 3, 99], labels=["tie", "1 run", "2-3", "4+"])
t = a.groupby(["inn_band", "margin"], observed=True)[["disagree", "wp_only", "re_only", "alive"]].sum()
t = pd.DataFrame({"disagree_%": t["disagree"] / t["alive"] * 100, "wp_only_%": t["wp_only"] / t["alive"] * 100,
                  "re_only_%": t["re_only"] / t["alive"] * 100, "n_in_hand": t["alive"]})
print("\n  disagreement by inning band x score margin (% of decisions with a challenge in hand):\n" + t.round(2).to_string())
# share of disagreement cases that are PA-ending (three balls or two strikes) or high WP stakes
hi_g = a["g_wp"] > a["g_wp"].quantile(2/3)
print(f"\n  among disagreements: three-balls-or-two-strikes share {np.average(a['pa_ending'], weights=a['disagree']):.2f}; high-WP-stakes share {np.average(hi_g, weights=a['disagree']):.2f} "
      f"(base rates among decisions in hand {np.average(a['pa_ending'], weights=a['alive']):.2f}, {np.average(hi_g, weights=a['alive']):.2f})")
o.to_parquet(f"{D_DIR}/opps_2026_with_re.parquet", index=False)
json.dump({"RE_table_shape": list(RE.shape)}, open(f"{D_DIR}/re288_meta.json", "w")); np.save(f"{D_DIR}/re288_2023_2025.npy", RE)
print(f"\nRuntime {time.time()-t0:.0f}s")
