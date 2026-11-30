"""The scoreboard card, leaf by leaf, and what its tree splits on.

card_stakes_12.py scores a card whose cells are scoreboard states: a regression tree with 24 leaves, fit on games through
July 31, 2026 to the two break-even probabilities (one and two challenges held), with each pitch weighted by its gain. This
script refits that tree and the unweighted one with the same inputs and settings and reports

  - the inputs each tree splits on, and the top three levels of the weighted tree;
  - every threshold the unweighted tree puts on the size of the run margin;
  - the 24 leaves of the weighted tree in plain words, each with its share of called pitches (through July 31 and in
    August-September), its median gain, and its two thresholds.

A leaf is described from the batting team's side: innings, count, runners, outs, and whether the batting team is tied, behind
or ahead. A part that is not named does not matter in that leaf. Both sides read the same leaf: the batter on a called strike,
the fielding side on a called ball. Thresholds are medians of the leaf's break-even probabilities, rounded half up to a
whole percent from the unrounded medians.

If scoreboard_card_oot.csv (written by card_stakes_12.py) is in <data_dir>, the refit leaves are checked against it.

Usage: python scoreboard_card_table_13.py <data_dir> <repo_dir>
Needs opps_2026.parquet and the outputs of oot_06.py (oot_C_train_2026.npy, oot_summary_2026.json) in <data_dir>.
Writes scoreboard_card_table.csv and scoreboard_card_table.md to <data_dir>.
"""
import os, sys, json, numpy as np, pandas as pd, sklearn
D_DIR, OURS = sys.argv[1], sys.argv[2]
sys.path.insert(0, os.path.join(OURS, "code", "engine")); sys.path.insert(0, os.path.join(OURS, "code", "analysis"))
from perception_fit_2026 import add_cells
from sklearn.tree import DecisionTreeRegressor, export_text
HMAX, DMAX, LEAVES = 40, 6, 24
TREE_X = ["inn10", "absm", "outs", "on1", "on2", "on3", "balls", "strikes", "bat_lead", "bat_home"]
RANGE = {"inn10": (1, 10), "absm": (0, 6), "outs": (0, 2), "on1": (0, 1), "on2": (0, 1), "on3": (0, 1), "balls": (0, 3), "strikes": (0, 2), "bat_lead": (-1, 1), "bat_home": (0, 1)}
PLAIN = {"inn10": "inning", "absm": "size of the run margin", "outs": "outs", "on1": "first base", "on2": "second base", "on3": "third base", "balls": "balls",
         "strikes": "strikes", "bat_lead": "which side leads", "bat_home": "which side bats"}
WORD = {0: "no", 1: "one", 2: "two", 3: "three"}
print(f"pandas {pd.__version__}, numpy {np.__version__}, scikit-learn {sklearn.__version__}")


def prepare(o, C):
    """As in card_stakes_12.py: the tree's inputs and the break-even probability for one or two challenges held."""
    o = o.sort_values(["game_pk", "atBatIndex", "eventIndex"]).reset_index(drop=True)
    d = (np.clip(np.where(o["team_home"] == 1, o["sd_home"], -o["sd_home"]), -DMAX, DMAX) + DMAX).astype(int); hc = np.minimum(o["h"].values, HMAX)
    for t in (1, 2):
        m = C[hc, d, o["outs"].values, t] - C[hc, d, o["outs"].values, t - 1]; o[f"pstar_t{t}"] = np.where(o["g"] > 0, m / (o["g"] + m), 1.0)
    o["absm"] = o["sd_home"].abs().clip(upper=6).astype(int); o["inn10"] = o["inning"].clip(upper=10).astype(int)
    o["bat_lead"] = np.sign(np.where(o["bat_home"] == 1, o["sd_home"], -o["sd_home"])).astype(int)
    return o


def span(lo, hi, top):
    return f"{lo}+" if hi == top else (f"{lo}" if lo == hi else f"{lo}-{hi}")


def boxes(tree):
    """leaf id -> the range each input is confined to on the way down"""
    t = tree.tree_; out = {}

    def walk(node, box):
        if t.children_left[node] == -1:
            out[node] = box; return
        f = TREE_X[t.feature[node]]; thr = int(np.floor(t.threshold[node])); lo, hi = box[f]
        walk(t.children_left[node], {**box, f: (lo, min(hi, thr))}); walk(t.children_right[node], {**box, f: (max(lo, thr + 1), hi)})

    walk(0, dict(RANGE)); return out


def describe(box):
    """innings, count, runners, outs, score: the parts the leaf depends on, in that order"""
    parts = ["any inning" if box["inn10"] == RANGE["inn10"] else span(*box["inn10"], 10)]
    for f, one, many in (("balls", "ball", "balls"), ("strikes", "strike", "strikes")):
        lo, hi = box[f]
        if (lo, hi) != RANGE[f]:
            parts.append(f"{WORD[lo]} {one if lo == 1 else many}" if lo == hi else f"{lo}-{hi} {many}")
    on = [b for f, b in (("on1", "first"), ("on2", "second"), ("on3", "third")) if box[f] == (1, 1)]
    off = [b for f, b in (("on1", "first"), ("on2", "second"), ("on3", "third")) if box[f] == (0, 0)]
    if on: parts.append(("runner on " if len(on) == 1 else "runners on ") + " and ".join(on))
    if off: parts.append(" and ".join(off) + " empty")
    lo, hi = box["outs"]
    if (lo, hi) != RANGE["outs"]:
        parts.append(f"{WORD[lo]} out" + ("" if lo == 1 else "s") if lo == hi else f"{lo}-{hi} outs")
    if box["absm"] != RANGE["absm"]: parts.append("margin " + span(*box["absm"], 6))
    lead = {(-1, -1): "behind", (-1, 0): "tied or behind", (0, 0): "tied", (0, 1): "tied or ahead", (1, 1): "ahead"}.get(box["bat_lead"])
    if lead: parts.append(lead)
    if box["bat_home"] != RANGE["bat_home"]: parts.append("home team batting" if box["bat_home"] == (1, 1) else "visitors batting")
    return ", ".join(parts)


o = pd.read_parquet(f"{D_DIR}/opps_2026.parquet"); o = o[o["pos_pitcher"] == 0].copy(); o["team_home"] = o["team_home"].astype(int)
S = json.load(open(f"{D_DIR}/oot_summary_2026.json")); C = np.load(f"{D_DIR}/oot_C_train_2026.npy")
tr = o[o["game_date"] <= "2026-07-31"].copy(); te = o[o["game_date"] > "2026-07-31"].copy()
tr, q = add_cells(tr, {k: tuple(v) for k, v in S["lev_q"].items()}); te, _ = add_cells(te, q)
fit = prepare(tr, C); ev = prepare(te, C)
print(f"fit on {len(fit):,} called pitches through July 31; {len(ev):,} in August-September")

trees = {}
for name, w in (("weighted by gain", fit["g"].values), ("unweighted", None)):
    t = DecisionTreeRegressor(max_leaf_nodes=LEAVES, random_state=0).fit(fit[TREE_X], fit[["pstar_t1", "pstar_t2"]].values, sample_weight=w); trees[name] = t
    used = [f for f in TREE_X if f in {TREE_X[i] for i in t.tree_.feature if i >= 0}]
    print(f"\n{name}: {t.get_n_leaves()} leaves, depth {t.get_depth()}")
    print("   splits on:      " + ", ".join(PLAIN[f] for f in used))
    print("   never splits on: " + (", ".join(PLAIN[f] for f in TREE_X if f not in used) or "nothing"))
    cuts = sorted({int(np.floor(t.tree_.threshold[n])) + 1 for n in range(t.tree_.node_count) if t.tree_.feature[n] == TREE_X.index("absm")})
    print("   cuts on the size of the run margin, at this many runs or more: " + (", ".join(map(str, cuts)) or "none"))
tw = trees["weighted by gain"]
print("\ntop three levels of the weighted tree (the two values at a node are the mean break-even with one and with two challenges held):")
print(export_text(tw, feature_names=TREE_X, max_depth=2, decimals=2))

lf = tw.apply(fit[TREE_X]); le = tw.apply(ev[TREE_X]); bx = boxes(tw)
tab = fit.groupby(lf).agg(pitches_through_july=("g", "size"), median_gain_points=("g", lambda s: s.median() * 100),
                          threshold_two_held=("pstar_t2", "median"), threshold_one_held=("pstar_t1", "median"))
tab.insert(0, "state", [describe(bx[i]) for i in tab.index])
tab.insert(2, "share_through_july", tab["pitches_through_july"] / len(fit))
tab.insert(3, "share_august_september", pd.Series(le).value_counts().reindex(tab.index).fillna(0).values / len(ev))
for c in ("two", "one"):
    tab[f"{c}_held_percent"] = np.floor(tab[f"threshold_{c}_held"] * 100 + 0.5).astype(int)
tab = tab.sort_values(["threshold_two_held", "threshold_one_held"]); tab.index.name = "leaf"
assert len(tab) == LEAVES and abs(tab["share_through_july"].sum() - 1) < 1e-9 and tab["state"].is_unique

ref_path = f"{D_DIR}/scoreboard_card_oot.csv"
if os.path.exists(ref_path):
    ref = pd.read_csv(ref_path).set_index("leaf").reindex(tab.index)
    same = (ref["pitches"].values == tab["pitches_through_july"].values).all() and np.abs(ref["threshold_two_held"].values - tab["threshold_two_held"].values).max() < 5.1e-5 \
        and np.abs(ref["threshold_one_held"].values - tab["threshold_one_held"].values).max() < 5.1e-5
    print("check against scoreboard_card_oot.csv (same leaves, pitch counts and thresholds):", "PASS" if same else "FAIL")
    assert same

pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 80)
print(tab.round(4).to_string())
print(f"\nlongest description: {tab['state'].str.len().max()} characters; thresholds with two held run from {tab['two_held_percent'].min()}% to {tab['two_held_percent'].max()}%")
tab.round(6).to_csv(f"{D_DIR}/scoreboard_card_table.csv")
with open(f"{D_DIR}/scoreboard_card_table.md", "w") as f:
    f.write("# The scoreboard card: 24 leaves, fit on games through July 31, 2026\n\n")
    f.write("Written by code/analysis/scoreboard_card_table_13.py. Challenge when at least this sure the call was wrong (percent). A leaf is described from the "
            "batting team's side; a part that is not named does not matter in that leaf. Share is the leaf's share of eligible called pitches through July 31.\n\n")
    f.write("| Innings, count, runners, outs, score | Share of calls | Two held | One held |\n|---|---|---|---|\n")
    for _, r in tab.iterrows():
        f.write(f"| {r['state']} | {r['share_through_july'] * 100:.1f}% | {r['two_held_percent']} | {r['one_held_percent']} |\n")
print("wrote scoreboard_card_table.csv and scoreboard_card_table.md")
