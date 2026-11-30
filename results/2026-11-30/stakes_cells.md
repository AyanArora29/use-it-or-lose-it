# Stakes classes in the behavior model and its value shortfall

Full 2026 season, 354,488 opportunities, 4,850 team-games. Values in win-probability points per team-game.
Pooled stakes thirds are cut at 0.48 and 1.26 points.

## 1. Inside the top stakes third: challenges by teams against the fitted model's (K = 3, pitches with a challenge held)

| Stakes, points | Pitches | Team challenges | Model's expected | Ratio | Team value | Model value |
|---|---|---|---|---|---|---|
| 1.26 to 2 | 48,028 | 1,558 | 1,690.6 | 0.92 | 0.297 | 0.301 |
| 2 to 3 | 30,133 | 1,193 | 1,254.6 | 0.95 | 0.315 | 0.330 |
| 3 to 5 | 20,187 | 1,037 | 978.3 | 1.06 | 0.396 | 0.363 |
| 5 to 10 | 9,686 | 722 | 596.8 | 1.21 | 0.458 | 0.403 |
| 10 or more | 2,250 | 264 | 169.0 | 1.56 | 0.284 | 0.205 |
| below 1.26 (lower two thirds) | 219,543 | 5,771 | 5,832.4 | 0.99 | 0.353 | 0.360 |

The model's expected challenges use the cell threshold at the inventory the team held, so the two columns are on the same pitches.

## 2. The model refit with K stakes classes

Teams: value 2.102, challenges 2.174, overturned calls 1.171 per team-game.

| K | Cells, batters and fielding | Noise, batters | Noise, fielding | Log-likelihood, both sides | Replayed model: value | challenges | overturned | Shortfall against teams | Benchmark | Capture |
|---|---|---|---|---|---|---|---|---|---|---|
| 3 | 48 and 48 | 3.041 | 1.878 | -28,029.2 | 1.955 | 2.156 | 1.174 | 0.147 | 2.566 | 0.819 |
| 6 | 96 and 96 | 3.035 | 1.873 | -27,947.7 | 1.983 | 2.155 | 1.174 | 0.119 | 2.555 | 0.823 |
| 9 | 144 and 144 | 3.028 | 1.867 | -27,871.7 | 2.011 | 2.156 | 1.175 | 0.091 | 2.570 | 0.818 |
| 12 | 192 and 192 | 3.019 | 1.866 | -27,816.2 | 2.018 | 2.157 | 1.175 | 0.084 | 2.566 | 0.819 |

The allocation gap in the K = 3 row is 0.464; the K = 3 shortfall is 32% of it.
The benchmark and capture columns follow Table A1: one perception stream for the solver, 60 perception draws for the score. The K = 3 row is the primary row of the nightly robustness table of Nov 29 (results/2026-11-29/tier1_robustness_2026_nightly_2026-11-29.csv); Table A1 prints the frozen run of Nov 1 (2.553 and 0.823). The benchmark moves by up to 0.02 between runs of the same code, which is more than it moves across K.
From K = 3 to K = 12 the scales change by -0.74% (batters) and -0.63% (fielding side), and the shortfall falls by 43%.
The replayed model is averaged over 200 draws of its decisions (seed 7); results/2026-09-28/tier1_results_2026.json has the K = 3 replay from the season run at 1.957.

## 3. Value by pooled stakes third

| Policy | Low | Mid | High | All |
|---|---|---|---|---|
| Teams | 0.064 | 0.289 | 1.749 | 2.102 |
| Replayed model, K = 3 | 0.065 | 0.292 | 1.599 | 1.955 |
| Replayed model, K = 6 | 0.065 | 0.292 | 1.626 | 1.983 |
| Replayed model, K = 9 | 0.065 | 0.292 | 1.654 | 2.011 |
| Replayed model, K = 12 | 0.065 | 0.292 | 1.661 | 2.018 |
| Benchmark (K = 3 scales, 60 draws) | 0.040 | 0.311 | 2.216 | 2.566 |

## 4. Out of time: fit through July 31, the fitted model replayed on August-September

1,650 games through July 31 and 775 after; 1,550 team-games and 113,378 opportunities in the later window. Teams there: value 2.210, challenges 2.308, overturned calls 1.265 per team-game. Through July 31 teams made 2.112 challenges per team-game (6,968 in 3,300 team-games).

| K | Noise, batters | Noise, fielding | Replayed model: value | challenges | overturned | Shortfall against teams |
|---|---|---|---|---|---|---|
| 3 | 3.061 | 1.899 | 1.927 | 2.114 | 1.157 | 0.284 |
| 6 | 3.054 | 1.893 | 1.952 | 2.113 | 1.158 | 0.258 |
| 9 | 3.044 | 1.886 | 1.973 | 2.109 | 1.158 | 0.238 |
| 12 | 3.038 | 1.887 | 1.979 | 2.108 | 1.155 | 0.231 |

The stakes classes, the thresholds and the scales are those of the fit through July 31; a cell that has no pitch in the fitting window is never challenged.
