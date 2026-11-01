"""
calibration_2026.py — calibration of the fitted challenge-propensity model (CURRENT_METHODS.md, "Pricing and challenge behavior").

For each side (batting / fielding) the production model is a pooled probit P(challenge | x, cell) = Φ((x − τ_cell) / σ) on
eligible called pitches with a challenge in hand, where x is the signed true margin (inches, > 0 = ABS would overturn) and the
cell is inning band × tokens × gain tercile × count class. This script reports, in sample and out of fold (5-fold grouped by
game, refitting σ and all cell thresholds on the other folds):
  * a decile calibration table (mean predicted vs observed challenge rate, n, with the margin-only and cell-only baselines),
  * Brier score and log-loss against the cell-mean baseline,
  * calibration of the implied overturn rate among predicted challenges: the model's expected success rate of the challenges
    it predicts, Σ P̂·1[x>0] / Σ P̂, against the realized success rate of actual challenges.
Inputs : data/derived/opps_2026.parquet, data/derived/perception_fit_2026.json
Outputs: data/derived/calibration_2026.md, calibration_2026.csv
Usage  : python code/analysis/calibration_2026.py [--folds 5] [--no-oof]
"""
from __future__ import annotations

import argparse
import json
import os
import sys

import numpy as np
import pandas as pd
from scipy.stats import norm

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
DERIVED = os.path.join(ROOT, "data", "derived")
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(ROOT, "code", "engine"))
from perception_fit_2026 import add_cells, fit_probit  # noqa: E402


def decile_table(p, y, label):
    q = pd.qcut(pd.Series(p).rank(method="first"), 10, labels=False)
    t = pd.DataFrame({"p": p, "y": y, "dec": q}).groupby("dec").agg(n=("y", "size"), predicted=("p", "mean"), observed=("y", "mean")).reset_index()
    t["dec"] = t["dec"] + 1; t.insert(0, "model", label)
    return t


def scores(p, y):
    p = np.clip(p, 1e-9, 1 - 1e-9)
    return float(np.mean((p - y) ** 2)), float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--folds", type=int, default=5)
    ap.add_argument("--no-oof", action="store_true")
    ap.add_argument("--opps", default=os.path.join(DERIVED, "opps_2026.parquet"))
    ap.add_argument("--fit", default=os.path.join(DERIVED, "perception_fit_2026.json"))
    ap.add_argument("--out", default=DERIVED)
    args = ap.parse_args()

    o = pd.read_parquet(args.opps)
    o = o[o["pos_pitcher"] == 0].copy()
    fit = json.load(open(args.fit))
    o, _ = add_cells(o, {k: tuple(v) for k, v in fit["lev_q"].items()})
    rep = ["# Calibration of the fitted challenge-propensity model — 2026", "",
           "Pooled probit P(challenge | x, cell) = Φ((x − τ_cell)/σ) on eligible called pitches with a challenge in hand (the fitting sample). "
           "In-sample uses the production fit in perception_fit_2026.json; out-of-fold refits σ and every cell threshold on the other folds (grouped by game). "
           "Baselines: cell mean (no margin), margin-only probit (one threshold). Lower Brier / log-loss is better.", ""]
    rows = []
    for side in ("bat", "fld"):
        s = o[(o["side"] == side) & (o["tokens"] >= 1)].copy()
        x = s["x_margin"].values.astype(float); y = s["challenged"].values.astype(float)
        f = fit["sides"][side]["pooled"]
        tau = s["cell"].map(f["tau"]).values.astype(float)
        p_in = norm.cdf((x - tau) / f["sigma"])
        p_cell = s.groupby("cell")["challenged"].transform("mean").values
        f1 = fit_probit(x, y, np.zeros(len(x), dtype=int), 1)
        p_marg = norm.cdf((x - f1["tau"][0]) / f1["sigma"])
        b_in, l_in = scores(p_in, y); b_c, l_c = scores(p_cell, y); b_m, l_m = scores(p_marg, y)
        rep.append(f"## {side} (n = {len(s):,}; challenges {int(y.sum()):,}; rate {y.mean():.4f})")
        rep.append(f"- In-sample production model: Brier {b_in:.5f}, log-loss {l_in:.5f}. Cell-mean baseline: Brier {b_c:.5f}, log-loss {l_c:.5f}. "
                   f"Margin-only probit (σ = {f1['sigma']:.2f} in): Brier {b_m:.5f}, log-loss {l_m:.5f}.")
        t = decile_table(p_in, y, f"{side} in-sample")
        rep.append("- Decile calibration, in sample (predicted vs observed challenge rate):\n\n" + t.drop(columns=["model"]).round(4).to_string(index=False) + "\n")
        rows.append(t)
        # implied success among predicted challenges vs realized among actual challenges
        imp = float((p_in * (x > 0)).sum() / p_in.sum()); real = float(s.loc[s["challenged"] == 1, "truth"].mean())
        rep.append(f"- Implied overturn rate of model-predicted challenges Σ P̂·1[x>0] / Σ P̂ = {imp:.3f}; realized overturn rate of actual challenges (zone truth) = {real:.3f}.")
        if not args.no_oof:
            games = s["game_pk"].values; ug = np.unique(games); rng = np.random.default_rng(2026); rng.shuffle(ug)
            fold_of_game = {g: i % args.folds for i, g in enumerate(ug)}
            fold = np.array([fold_of_game[g] for g in games])
            p_oof = np.full(len(s), np.nan)
            cells = sorted(s["cell"].unique()); cidx = {c: i for i, c in enumerate(cells)}; ci = s["cell"].map(cidx).values.astype(int)
            sig_f = []
            for k in range(args.folds):
                tr = fold != k; te = ~tr
                fk = fit_probit(x[tr], y[tr], ci[tr], len(cells))
                p_oof[te] = norm.cdf((x[te] - fk["tau"][ci[te]]) / fk["sigma"]); sig_f.append(fk["sigma"])
            b_o, l_o = scores(p_oof, y)
            rep.append(f"- Out-of-fold ({args.folds} folds by game): Brier {b_o:.5f}, log-loss {l_o:.5f}; fold σ = {', '.join(f'{v:.2f}' for v in sig_f)} in.")
            t2 = decile_table(p_oof, y, f"{side} out-of-fold")
            rep.append("- Decile calibration, out of fold:\n\n" + t2.drop(columns=["model"]).round(4).to_string(index=False) + "\n")
            rows.append(t2)
        rep.append("")
    rep.append("Interpretation: the decile tables test whether the fitted propensity is honest about how often players challenge at a given margin and state; "
               "they do not identify perception separately from thresholds (see CURRENT_METHODS.md). The implied-vs-realized overturn comparison checks that the fitted "
               "model reproduces the success rate of the challenges players actually made.")
    os.makedirs(args.out, exist_ok=True)
    pd.concat(rows, ignore_index=True).to_csv(os.path.join(args.out, "calibration_2026.csv"), index=False)
    with open(os.path.join(args.out, "calibration_2026.md"), "w") as fh:
        fh.write("\n".join(rep) + "\n")
    print("\n".join(rep))


if __name__ == "__main__":
    main()
