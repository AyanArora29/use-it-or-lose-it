# Calibration of the fitted challenge-propensity model — 2026

Pooled probit P(challenge | x, cell) = Φ((x − τ_cell)/σ) on eligible called pitches with a challenge in hand (the fitting sample). In-sample uses the production fit in perception_fit_2026.json; out-of-fold refits σ and every cell threshold on the other folds (grouped by game). Baselines: cell mean (no margin), margin-only probit (one threshold). Lower Brier / log-loss is better.

## bat (n = 106,206; challenges 4,759; rate 0.0448)
- In-sample production model: Brier 0.03604, log-loss 0.13080. Cell-mean baseline: Brier 0.04128, log-loss 0.16986. Margin-only probit (σ = 3.24 in): Brier 0.03853, log-loss 0.14376.
- Decile calibration, in sample (predicted vs observed challenge rate):

 dec     n  predicted  observed
   1 10621     0.0000    0.0000
   2 10621     0.0003    0.0002
   3 10620     0.0012    0.0013
   4 10621     0.0032    0.0032
   5 10620     0.0073    0.0052
   6 10621     0.0145    0.0137
   7 10620     0.0268    0.0262
   8 10621     0.0484    0.0481
   9 10620     0.0930    0.0984
  10 10621     0.2525    0.2519

- Implied overturn rate of model-predicted challenges Σ P̂·1[x>0] / Σ P̂ = 0.501; realized overturn rate of actual challenges (zone truth) = 0.489.
- Out-of-fold (5 folds by game): Brier 0.03617, log-loss 0.13139; fold σ = 3.06, 3.04, 3.04, 3.01, 3.05 in.
- Decile calibration, out of fold:

 dec     n  predicted  observed
   1 10621     0.0000    0.0000
   2 10621     0.0003    0.0001
   3 10620     0.0012    0.0015
   4 10621     0.0032    0.0030
   5 10620     0.0073    0.0059
   6 10621     0.0145    0.0143
   7 10620     0.0267    0.0265
   8 10621     0.0484    0.0483
   9 10620     0.0930    0.0977
  10 10621     0.2528    0.2507


## fld (n = 223,621; challenges 5,786; rate 0.0259)
- In-sample production model: Brier 0.01824, log-loss 0.06322. Cell-mean baseline: Brier 0.02511, log-loss 0.11846. Margin-only probit (σ = 2.03 in): Brier 0.01930, log-loss 0.06773.
- Decile calibration, in sample (predicted vs observed challenge rate):

 dec     n  predicted  observed
   1 22363     0.0000    0.0000
   2 22362     0.0000    0.0000
   3 22362     0.0000    0.0000
   4 22362     0.0000    0.0000
   5 22362     0.0000    0.0001
   6 22362     0.0001    0.0001
   7 22362     0.0008    0.0008
   8 22362     0.0055    0.0055
   9 22362     0.0313    0.0284
  10 22362     0.2204    0.2238

- Implied overturn rate of model-predicted challenges Σ P̂·1[x>0] / Σ P̂ = 0.578; realized overturn rate of actual challenges (zone truth) = 0.580.
- Out-of-fold (5 folds by game): Brier 0.01830, log-loss 0.06346; fold σ = 1.87, 1.87, 1.90, 1.87, 1.87 in.
- Decile calibration, out of fold:

 dec     n  predicted  observed
   1 22363     0.0000    0.0000
   2 22362     0.0000    0.0000
   3 22362     0.0000    0.0000
   4 22362     0.0000    0.0000
   5 22362     0.0000    0.0001
   6 22362     0.0001    0.0001
   7 22362     0.0008    0.0008
   8 22362     0.0055    0.0056
   9 22362     0.0313    0.0286
  10 22362     0.2203    0.2235


Interpretation: the decile tables test whether the fitted propensity is honest about how often players challenge at a given margin and state; they do not identify perception separately from thresholds (see CURRENT_METHODS.md). The implied-vs-realized overturn comparison checks that the fitted model reproduces the success rate of the challenges players actually made.
