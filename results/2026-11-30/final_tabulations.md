# Tabulations added on Nov 30, 2026: 354,488 eligible pitches, 2,425 games, 4,850 team-games

Observed value 2.1022 and benchmark value 2.5568 points per team-game, as in tier1_results_2026.json; gap 0.4545.

## 1. Benchmark minus observed value by inning band and stakes tercile, points per team-game (terciles cut at 0.48 and 1.26 points)

| Innings | Low stakes | Mid stakes | High stakes | All |
|---|---|---|---|---|
| 1-3 | -0.009 | +0.026 | +0.335 | +0.352 |
| 4-6 | -0.008 | +0.001 | +0.154 | +0.147 |
| 7-8 | -0.006 | -0.003 | +0.020 | +0.011 |
| 9+ | -0.002 | -0.003 | -0.051 | -0.055 |
| All | -0.025 | +0.022 | +0.458 | +0.455 |

Share of the gap, percent:

| Innings | Low stakes | Mid stakes | High stakes | All |
|---|---|---|---|---|
| 1-3 | -1.9 | 5.6 | 73.7 | 77.4 |
| 4-6 | -1.8 | 0.3 | 33.8 | 32.3 |
| 7-8 | -1.4 | -0.6 | 4.4 | 2.3 |
| 9+ | -0.4 | -0.6 | -11.2 | -12.1 |
| All | -5.5 | 4.7 | 100.7 | 100.0 |

High-stakes calls in innings 1-3: 44,073 calls, 2,774 of them wrong; teams challenged 1,514 and the benchmark 3,232.1; 1,918 wrong calls went unchallenged. Observed value 0.562 and benchmark value 0.897 points per team-game; the difference is 73.7% of the gap.

## 2. Challenges in the ninth inning, observed and benchmark

| Innings | Side | Observed challenges | Benchmark challenges | Benchmark over observed |
|---|---|---|---|---|
| Ninth | batting | 655 | 642.3 | 0.98 |
| Ninth | fielding | 710 | 585.5 | 0.82 |
| Ninth and later | batting | 765 | 871.8 | 1.14 |
| Ninth and later | fielding | 810 | 779.8 | 0.96 |

## 3. The excess of low-stakes challenges

Low-stakes challenges: 2,925 observed and 1,552.5 benchmark, an excess of 1,372.5. On called third strikes and ball fours: 371 and 124.9, an excess of 246.1, 17.9% of the low-stakes excess.

## 4. Value per overturned call (tier1_results_2026.json)

- Observed: 2.1022 points and 1.1711 overturned calls per team-game, 1.795 points per overturned call
- Benchmark: 2.5568 points and 1.1627 overturned calls per team-game, 2.199 points per overturned call

## 5. The fitted model of players' decisions replayed as a policy (tier1_results_2026.json, observed_model)

Replayed with its own inventory, the fitted probit makes 2.155 challenges per team-game and overturns 1.173 (teams: 2.174 and 1.171). It earns 1.9572 points per team-game against the teams' 2.1022: 0.145 less, 32% of the gap between teams and the benchmark.

## 6. Negative estimated gains

The estimated gain of a reversal is negative on 7,491 of 354,488 eligible pitches (2.11%). The reward sets these to zero for every policy. Observed value with the reward as used: 2.1022 points per team-game; with signed gains: 2.1002.

## 7. Change in home win probability from the original call, primary model against Statcast's delta_home_win_exp

Unchallenged eligible pitches: 343,943. Correlation 0.838; mean absolute difference 0.215 points; mean absolute Statcast change 0.553 points. Pre-pitch win probability against Statcast's home_win_exp on all 354,488: correlation 0.9981.

## 8. The card of Table 2: full-season fit against the fit through July 31 (percent)

| Innings | Count | Stakes | Challenges held | Full season | Through July 31 |
|---|---|---|---|---|---|
| 1-3 | PA-ending | high | 2 | 22 | 21 |
| 1-3 | PA-ending | low | 2 | 64 | 63 |
| 1-3 | count-changing | mid | 2 | 47 | 46 |
| 7-8 | PA-ending | low | 2 | 40 | 41 |
| 7-8 | count-changing | low | 2 | 52 | 53 |
| 7-8 | PA-ending | mid | 2 | 20 | 21 |
| 9+ | PA-ending | low | 2 | 28 | 30 |
| 9+ | count-changing | mid | 2 | 15 | 14 |
| 1-3 | PA-ending | high | 1 | 34 | 33 |
| 4-6 | PA-ending | mid | 1 | 47 | 46 |
| 7-8 | PA-ending | low | 1 | 57 | 58 |
| 7-8 | count-changing | low | 1 | 68 | 69 |
| 9+ | PA-ending | low | 1 | 50 | 51 |
| 9+ | count-changing | low | 1 | 59 | 60 |
| 9+ | PA-ending | mid | 1 | 19 | 18 |

15 of the 48 thresholds differ after rounding, by at most 2 points. Table 2 prints the full-season fit; the tests on August-September use the fit through July 31.
