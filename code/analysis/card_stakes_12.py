"""What the decision card is worth when the player has to read the stakes off the scoreboard.

The paper's card (Table 4) has 24 cells: inning band x count class x stakes tercile, two thresholds per cell. The stakes
tercile is the model's own: the win-probability gain from a correct challenge, cut at the terciles of the fitting sample.
card_curve_08.py and oot_06.py hand the simulated player that label for every pitch. A player in the box does not have
it. This script scores the same card when the label comes from a rule on what the scoreboard shows, and it scores cards
whose cells are scoreboard states to begin with.

  card, model stakes       the card as published: the model's own tercile for every pitch
  card, scoreboard stakes  the tercile most common, in the fitting sample, among pitches in the same scoreboard state:
                           inning band (1-3, 4-6, 7-8, 9+) x run margin (0-1, 2-3, 4+) x runners on or not x count class
                           (three balls or two strikes, or any other count). 48 states. This is the rule behind the
                           "68%" in Section 6.5.
  card, finer stakes       the same idea on 288 states: margin split into tie, 1, 2-3, 4+; bases into empty, first only,
                           scoring position; outs added
  card, state stakes       the tercile most common in the exact game state (inning, margin, bases, outs, count, home or
                           away, who leads). Nobody could memorize it; it shows what a near-perfect read is worth.
                           States that first appear in the scoring window are read as mid stakes.
  grid card                no stakes label: thresholds are the median break-even of each of the 48 (or 288) scoreboard
                           states above
  tree card                no stakes label: a regression tree on inning, run margin, outs, each base, balls, strikes, who
                           leads and who is at bat, fit to the two break-even probabilities, cuts the pitches into 12,
                           24 or 48 leaves; a leaf's two thresholds are the medians of its pitches, as on the published
                           card. "weighted" fits the tree with each pitch weighted by its gain, so that the leaves are
                           cut where the stakes are; the 24-leaf weighted tree is the "scoreboard card" of the paper.

Ways the player reads his own confidence (card_confidence_11.py): exact; five levels (rounded to the nearest of 0, 25,
50, 75, 100%); the posterior plus Gaussian noise on the probability scale (SD 0.05, 0.10); the same on the log-odds scale
(SD 0.25, 0.5: about five and ten points at a 30% call, nothing at an obvious one).

Two windows, each on one shared set of perception draws (seed 7), so every policy sees the same noise:

  oot    everything is fit on games through July 31, 2026 and scored once on August-September. Needs the outputs of
         oot_06.py in <data_dir> (oot_C_train_2026.npy, oot_summary_2026.json). Intervals: 3,000 resamples of whole
         held-out games, fits and draws held fixed.
  full   the full season in sample, with the published continuation values and perception fit. Intervals: 2,000
         resamples of whole games.

The designs were compared on the held-out window after the fact; none was chosen before seeing it. Read the tree rows as
a range, not as one tuned number.

Usage: python card_stakes_12.py <data_dir> <repo_dir> [draws=400] [window=oot|full|both]
Writes card_stakes_<window>.json and scoreboard_card_<window>.csv (the leaves of the 24-leaf weighted tree) to <data_dir>.
"""
import os, sys, json, time, numpy as np, pandas as pd, sklearn
D_DIR, OURS = sys.argv[1], sys.argv[2]
DRAWS = int(sys.argv[3]) if len(sys.argv) > 3 else 400
WINDOW = sys.argv[4] if len(sys.argv) > 4 else "both"
sys.path.insert(0, os.path.join(OURS, "code", "engine")); sys.path.insert(0, os.path.join(OURS, "code", "analysis"))
from perception_fit_2026 import add_cells, posterior_pm
from tier1_dp_2026 import load_pm
from sklearn.tree import DecisionTreeRegressor
HMAX, DMAX = 40, 6
t0 = time.time(); log = lambda m: print(f"[{time.time()-t0:5.0f}s] {m}", flush=True)
TIERS = np.array(["low", "mid", "high"])
log(f"pandas {pd.__version__}, numpy {np.__version__}, scikit-learn {sklearn.__version__}")

o_all = pd.read_parquet(f"{D_DIR}/opps_2026.parquet"); o_all = o_all[o_all["pos_pitcher"] == 0].copy()
o_all["team_home"] = o_all["team_home"].astype(int)


def prepare(o, C):
    """Scoreboard features, value of keeping a challenge and break-even probability for one or two challenges held."""
    o = o.sort_values(["game_pk", "atBatIndex", "eventIndex"]).reset_index(drop=True)
    d = (np.clip(np.where(o["team_home"] == 1, o["sd_home"], -o["sd_home"]), -DMAX, DMAX) + DMAX).astype(int); hc = np.minimum(o["h"].values, HMAX)
    for t in (1, 2):
        m = C[hc, d, o["outs"].values, t] - C[hc, d, o["outs"].values, t - 1]; o[f"mtv_t{t}"] = m; o[f"pstar_t{t}"] = np.where(o["g"] > 0, m / (o["g"] + m), 1.0)
    am = o["sd_home"].abs()
    o["margin3"] = pd.cut(am, [-1, 1, 3, 99], labels=["0-1", "2-3", "4+"]).astype(str)
    o["margin4"] = pd.cut(am, [-1, 0, 1, 3, 99], labels=["tie", "1", "2-3", "4+"]).astype(str)
    o["runners"] = np.where(o["bases_idx"] > 0, "on", "empty")
    o["bases3"] = np.where((o["on2"] > 0) | (o["on3"] > 0), "scoring", np.where(o["on1"] > 0, "first", "empty"))
    o["absm"] = am.clip(upper=6).astype(int); o["inn10"] = o["inning"].clip(upper=10).astype(int)
    o["bat_lead"] = np.sign(np.where(o["bat_home"] == 1, o["sd_home"], -o["sd_home"])).astype(int)
    return o


BOARD48 = ["inn_band", "margin3", "runners", "cnt"]
BOARD288 = ["inn_band", "margin4", "bases3", "outs", "cnt"]
STATE = ["inn10", "absm", "bases_idx", "outs", "balls", "strikes", "bat_home", "bat_lead"]
TREE_X = ["inn10", "absm", "outs", "on1", "on2", "on3", "balls", "strikes", "bat_lead", "bat_home"]
RANGE = {"inn10": (1, 10), "absm": (0, 6), "outs": (0, 2), "on1": (0, 1), "on2": (0, 1), "on3": (0, 1), "balls": (0, 3), "strikes": (0, 2), "bat_lead": (-1, 1), "bat_home": (0, 1)}
EXACT, FIVE = ("exact",), ("five",)


def lookup(table, frame, keys, default):
    v = table.reindex(pd.MultiIndex.from_frame(frame[keys])).to_numpy(dtype=object); v = np.where(pd.isna(v), default, v)
    return v.astype(float) if isinstance(default, float) else v.astype(str)


def span(lo, hi, top):
    """'3', '1-5' or '9+' for an integer range; the largest value `top` stands for 'that many or more'."""
    return f"{lo}+" if hi == top else (f"{lo}" if lo == hi else f"{lo}-{hi}")


def leaf_rules(tree):
    """One plain-language line per leaf: the range each feature is confined to on the way down."""
    t = tree.tree_; out = {}

    def say(f, lo, hi):
        if (lo, hi) == RANGE[f]: return None
        if f == "inn10": return "inning " + span(lo, hi, 10)
        if f == "absm": return "margin " + span(lo, hi, 6)
        if f == "outs": return (f"{lo} out" + ("" if lo == 1 else "s")) if lo == hi else f"{lo}-{hi} outs"
        if f in ("on1", "on2", "on3"):
            base = {"on1": "first", "on2": "second", "on3": "third"}[f]; return f"runner on {base}" if lo == 1 else f"{base} empty"
        if f == "balls": return (f"{lo} ball" + ("" if lo == 1 else "s")) if lo == hi else f"{lo}-{hi} balls"
        if f == "strikes": return (f"{lo} strike" + ("" if lo == 1 else "s")) if lo == hi else f"{lo}-{hi} strikes"
        if f == "bat_lead": return {(-1, -1): "batting team behind", (-1, 0): "batting team tied or behind", (0, 0): "tied", (0, 1): "batting team tied or ahead", (1, 1): "batting team ahead"}[(lo, hi)]
        if f == "bat_home": return "home team batting" if lo == 1 else "visitors batting"

    def walk(node, box):
        if t.children_left[node] == -1:
            out[node] = "; ".join(s for s in (say(f, *box[f]) for f in TREE_X) if s) or "any state"; return
        f = TREE_X[t.feature[node]]; thr = int(np.floor(t.threshold[node])); lo, hi = box[f]
        walk(t.children_left[node], {**box, f: (lo, min(hi, thr))}); walk(t.children_right[node], {**box, f: (max(lo, thr + 1), hi)})

    walk(0, dict(RANGE)); return out


def build_policies(fit, ev, noise, tag):
    """Thresholds for every policy, learned on `fit` and laid out along the pitches of `ev`. Returns (policies, notes)."""
    q1, q2 = fit["g"].quantile([1 / 3, 2 / 3])
    for d in (fit, ev):
        d["tier"] = np.where(d["g"] < q1, "low", np.where(d["g"] < q2, "mid", "high"))
    card = fit.groupby(["inn_band", "tier", "cnt"])[["pstar_t1", "pstar_t2"]].median()

    def card_thresholds(tier):
        k = pd.MultiIndex.from_arrays([ev["inn_band"].to_numpy(dtype=str), np.asarray(tier, dtype=str), ev["cnt"].to_numpy(dtype=str)])
        t1 = card["pstar_t1"].reindex(k).to_numpy(dtype=float); t2 = card["pstar_t2"].reindex(k).to_numpy(dtype=float)
        return np.where(np.isnan(t1), 0.5, t1), np.where(np.isnan(t2), 0.5, t2)

    def modal_tier(keys):
        tab = fit.groupby(keys)["tier"].agg(lambda s: s.value_counts().index[0])
        return lookup(tab, ev, keys, "mid"), len(tab)

    def grid(keys):
        med = fit.groupby(keys)[["pstar_t1", "pstar_t2"]].median()
        return lookup(med["pstar_t1"], ev, keys, 0.5), lookup(med["pstar_t2"], ev, keys, 0.5), len(med)

    def tree_card(leaves, weighted):
        tr = DecisionTreeRegressor(max_leaf_nodes=leaves, random_state=0).fit(fit[TREE_X], fit[["pstar_t1", "pstar_t2"]].values, sample_weight=fit["g"].values if weighted else None)
        lf = tr.apply(fit[TREE_X]); le = tr.apply(ev[TREE_X]); med = fit.groupby(lf)[["pstar_t1", "pstar_t2"]].median()
        return med["pstar_t1"].reindex(le).to_numpy(float), med["pstar_t2"].reindex(le).to_numpy(float), tr, lf

    notes = {"tercile cut points of the gain, points": [round(float(q1) * 100, 3), round(float(q2) * 100, 3)], "card cells": int(len(card))}
    pol = {}; truth = ev["tier"].to_numpy(dtype=str)
    c1, c2 = card_thresholds(truth); pol["card, model stakes"] = (c1, c2, EXACT)
    t48, n48 = modal_tier(BOARD48); notes["scoreboard stakes: states"] = n48; notes["scoreboard stakes: share of scored pitches in the right tercile"] = float((t48 == truth).mean())
    s1, s2 = card_thresholds(t48); pol["card, scoreboard stakes"] = (s1, s2, EXACT); pol["card, scoreboard stakes, five levels"] = (s1, s2, FIVE)
    t288, n288 = modal_tier(BOARD288); notes["finer stakes: states"] = n288; notes["finer stakes: share in the right tercile"] = float((t288 == truth).mean())
    pol["card, finer stakes (288 states)"] = (*card_thresholds(t288), EXACT)
    tst, nst = modal_tier(STATE); notes["state stakes: states"] = nst; notes["state stakes: share in the right tercile"] = float((tst == truth).mean())
    pol["card, state stakes"] = (*card_thresholds(tst), EXACT)
    a, b, n = grid(BOARD48); pol[f"grid card, {n} scoreboard states"] = (a, b, EXACT)
    a, b, n = grid(BOARD288); pol[f"grid card, {n} scoreboard states"] = (a, b, EXACT)
    for leaves in (12, 24, 48):
        a, b, tr, lf = tree_card(leaves, True); pol[f"tree card, {leaves} leaves, weighted"] = (a, b, EXACT)
        if leaves == 24:
            w1, w2 = a, b; rules = leaf_rules(tr); used = sorted({TREE_X[i] for i in tr.tree_.feature if i >= 0}); notes["scoreboard card (24 leaves, weighted): features the tree splits on"] = used
            tab = fit.groupby(lf).agg(pitches=("g", "size"), median_gain_points=("g", lambda s: s.median() * 100), threshold_one_held=("pstar_t1", "median"), threshold_two_held=("pstar_t2", "median"))
            tab.insert(0, "rule", [rules[i] for i in tab.index]); tab.insert(2, "share_of_pitches", tab["pitches"] / len(fit))
            tab.sort_values("threshold_two_held").round(4).to_csv(f"{D_DIR}/scoreboard_card_{tag}.csv", index_label="leaf")
    a, b, _, _ = tree_card(24, False); pol["tree card, 24 leaves, unweighted"] = (a, b, EXACT)
    pol["tree card, 24 leaves, weighted, five levels"] = (w1, w2, FIVE)
    if noise:
        pol["card, model stakes, five levels"] = (c1, c2, FIVE)
        for md, nm in ((("add", 0.05), "noise SD 0.05"), (("add", 0.10), "noise SD 0.10"), (("logodds", 0.25), "log-odds noise SD 0.25"), (("logodds", 0.5), "log-odds noise SD 0.50")):
            pol[f"card, model stakes, {nm}"] = (c1, c2, md); pol[f"tree card, 24 leaves, weighted, {nm}"] = (w1, w2, md)
    notes["scoreboard stakes: confusion (rows model tercile, columns rule; low, mid, high)"] = pd.crosstab(pd.Categorical(truth, TIERS), pd.Categorical(t48, TIERS), dropna=False).values.tolist()
    notes["median break-even with two held, by run margin 0, 1, 2, 3, 4, 5, 6+ (fitting sample)"] = [round(float(v), 3) for v in fit.groupby("absm")["pstar_t2"].median().reindex(range(7)).values]
    return pol, notes


def simulate(ev, pm, sig, policies, D, seed=7):
    """Per team-game value (points), challenges and wins for the benchmark and every threshold policy, on the same draws."""
    names = list(policies); P = len(names)
    T1 = np.stack([policies[k][0] for k in names]); T2 = np.stack([policies[k][1] for k in names])
    modes = []; midx = np.zeros(P, dtype=int)                                   # distinct ways the player reads his own confidence
    for a, k in enumerate(names):
        if policies[k][2] not in modes: modes.append(policies[k][2])
        midx[a] = modes.index(policies[k][2])
    x = ev["x_margin"].values; g = ev["g"].values; truth = ev["truth"].values.astype(bool); side = ev["side"].to_numpy(dtype=object); inn = ev["inning"].values
    m1 = ev["mtv_t1"].values; m2 = ev["mtv_t2"].values
    groups = ev.groupby(["game_pk", "team_home"], sort=False).indices; rng = np.random.default_rng(seed)
    val = np.zeros((len(groups), P + 1)); nch = np.zeros(P + 1); nwin = np.zeros(P + 1); gids = []
    for k, ((gid, th), idx) in enumerate(groups.items()):
        idx = np.asarray(idx); eps = rng.standard_normal((len(idx), D)); z = rng.standard_normal((len(idx), D)); gids.append((gid, th))
        tok = np.full((P + 1, D), 2, dtype=np.int8); gain = np.zeros((P + 1, D)); last_inn = 0
        for j, i in enumerate(idx):
            if inn[i] >= 10 and inn[i] != last_inn: tok = np.where(tok == 0, 1, tok)
            last_inn = max(last_inn, inn[i]); alive = tok > 0
            if not alive.any(): continue
            sd = side[i]; pp = np.interp(x[i] + sig[sd] * eps[j], pm[sd][0], pm[sd][1])
            go = np.empty((P + 1, D), dtype=bool)
            go[0] = pp * g[i] > (1 - pp) * np.where(tok[0] >= 2, m2[i], m1[i])                      # rule (1) with the program's own values
            confs = np.empty((len(modes), D))
            for a, md in enumerate(modes):
                if md[0] == "exact": confs[a] = pp
                elif md[0] == "five": confs[a] = np.round(pp * 4) / 4
                elif md[0] == "add": confs[a] = np.clip(pp + md[1] * z[j], 0, 1)
                else: qq = np.clip(pp, 1e-9, 1 - 1e-9); confs[a] = 1 / (1 + np.exp(-(np.log(qq / (1 - qq)) + md[1] * z[j])))
            go[1:] = confs[midx] > np.where(tok[1:] >= 2, T2[:, i, None], T1[:, i, None])
            go &= alive
            if truth[i]: gain += go * g[i]; nwin += go.sum(1)
            else: tok = tok - go
            nch += go.sum(1)
        val[k] = gain.mean(1) * 100
        if (k + 1) % 1000 == 0: log(f"   {k + 1:,} of {len(groups):,} team-games")
    out = pd.DataFrame(val, columns=["benchmark"] + names, index=pd.MultiIndex.from_tuples(gids, names=["game_pk", "team_home"]))
    return out, nch / D / len(groups), nwin / np.maximum(nch, 1)


def report(label, tag, fit, ev, C, pm, sig, D, boot, noise):
    fit = prepare(fit, C); ev = prepare(ev, C)
    pol, notes = build_policies(fit, ev, noise, tag)
    res, nch, succ = simulate(ev, pm, sig, pol, D)
    ng = len(res); res["observed"] = (ev["g"] * ev["challenged"] * ev["truth"]).groupby([ev["game_pk"], ev["team_home"]]).sum().reindex(res.index).values * 100
    obs = res["observed"].mean(); bench = res["benchmark"].mean(); gap = bench - obs
    log(f"== {label}: {ev['game_pk'].nunique():,} games, {ng:,} team-games, {len(ev):,} pitches, {D} draws ==")
    for k, v in notes.items():
        log(f"   {k}: {v if not isinstance(v, float) else round(v, 4)}")
    log(f"   observed {obs:.3f} points ({ev['challenged'].sum() / ng:.2f} challenges per team-game); benchmark {bench:.3f} ({nch[0]:.2f}, success {succ[0]*100:.0f}%)")
    G = res.groupby(level="game_pk").sum(); out = {"label": label, "draws": D, "seed": 7, "team_games": ng, "observed": float(obs), "benchmark": float(bench), "notes": notes, "policies": {}}
    rng = np.random.default_rng(27); Gv = G.values; cols = list(G.columns)                         # whole games resampled; per team-game means
    tot = np.concatenate([Gv[rng.integers(0, len(G), size=(250, len(G)))].sum(1) for _ in range(boot // 250)]) / ng
    for j, name in enumerate(["benchmark"] + list(pol)):
        v = res[name].mean(); dif = tot[:, cols.index(name)] - tot[:, cols.index("observed")]; lo, hi = np.percentile(dif, [2.5, 97.5])
        rec = dif / (tot[:, cols.index("benchmark")] - tot[:, cols.index("observed")]); rlo, rhi = np.percentile(rec, [2.5, 97.5])
        out["policies"][name] = {"value": float(v), "minus_observed": float(v - obs), "ci_minus_observed": [float(lo), float(hi)], "recovery": float((v - obs) / gap), "ci_recovery": [float(rlo), float(rhi)],
                                 "challenges": float(nch[j]), "success": float(succ[j])}
        log(f"   {name:<52} {v:.3f}  {v - obs:+.3f} vs observed [{lo:+.3f}, {hi:+.3f}]  recovers {(v - obs) / gap * 100:6.1f}% [{rlo*100:4.0f}%, {rhi*100:4.0f}%]  {nch[j]:.2f} challenges, success {succ[j]*100:.0f}%")
    log(f"   scoreboard card written to scoreboard_card_{tag}.csv:\n" + pd.read_csv(f"{D_DIR}/scoreboard_card_{tag}.csv").to_string(index=False))
    return out


results = {}
if WINDOW in ("oot", "both"):
    S = json.load(open(f"{D_DIR}/oot_summary_2026.json")); C_tr = np.load(f"{D_DIR}/oot_C_train_2026.npy")
    tr = o_all[o_all["game_date"] <= "2026-07-31"].copy(); te = o_all[o_all["game_date"] > "2026-07-31"].copy()
    tr, q = add_cells(tr, {k: tuple(v) for k, v in S["lev_q"].items()}); te, _ = add_cells(te, q)
    pm = {s: posterior_pm(tr.loc[tr["side"] == s, "x_margin"].values, S["sigma"][s]) for s in ("bat", "fld")}
    results["oot"] = report("Out of time: fit through July 31, scored on August-September", "oot", tr, te, C_tr, pm, S["sigma"], DRAWS, 3000, True)
if WINDOW in ("full", "both"):
    fit_j = json.load(open(f"{D_DIR}/perception_fit_2026.json")); o, _ = add_cells(o_all, {k: tuple(v) for k, v in fit_j["lev_q"].items()})
    C = np.load(f"{D_DIR}/dp_C_2026.npy"); pmz = load_pm(f"{D_DIR}/perception_pm_2026.npz")
    results["full"] = report("Full season in sample", "full", o.copy(), o.copy(), C, {s: pmz[s][:2] for s in pmz}, {s: pmz[s][2] for s in pmz}, DRAWS, 2000, False)
json.dump(results, open(f"{D_DIR}/card_stakes_{WINDOW}.json", "w"), indent=1, default=float)
log("done")
