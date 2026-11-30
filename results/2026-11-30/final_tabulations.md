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

Of the 2,774 that were wrong, teams challenged 856 and the benchmark, in expectation over its perception draws, 1,334.8. Of the 1,918 wrong calls teams did not challenge, the benchmark challenges 848.2 in expectation, and 20 came when the team had no challenge left.

## 2. Challenges in the ninth inning: observed, the benchmark with its own inventory, and its rule given the challenges teams held

| Innings | Side | Observed challenges | Benchmark, own inventory | over observed | Benchmark started in the ninth on the challenges the team then held | over observed | Benchmark's rule at the challenges the team held on every pitch | over observed |
|---|---|---|---|---|---|---|---|---|
| Ninth | batting | 655 | 642.3 | 0.98 | 1,362.9 | 2.08 | 1,619.9 | 2.47 |
| Ninth | fielding | 710 | 585.5 | 0.82 | 1,058.3 | 1.49 | 1,241.8 | 1.75 |
| Ninth and later | batting | 765 | 871.8 | 1.14 |  |  | 1,950.8 | 2.55 |
| Ninth and later | fielding | 810 | 779.8 | 0.96 |  |  | 1,515.7 | 1.87 |
| All | batting | 4,759 | 6,096.6 | 1.28 |  |  | 9,253.3 | 1.94 |
| All | fielding | 5,786 | 7,068.3 | 1.22 |  |  | 9,516.6 | 1.64 |

The ninth inning has 29,407 opportunities. A team's count of challenges at the start of the ninth is the count recorded on its first opportunity of that inning; from there the rule keeps its own count.

Check of the exact replay against the 200-draw replay of tier1_dp_2026.py, own inventory from the first pitch: 13,168.9 challenges against 13,164.8 over the season; in the ninth inning 1,231.7 against 1,227.8. On each team-game's first opportunity, where every policy holds two challenges: 153.9 challenges in the 200-draw replay and 155.3 by the formula.

Through eight innings teams made 1.849 challenges per team-game and lost 0.811; the benchmark makes 2.374 and loses 1.314. Challenges held entering the ninth inning, of the two a team starts with: teams 1.189, benchmark 0.686.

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

## 9. The gap at the second win-probability model's prices, with every decision held fixed

The challenges teams made and the challenges of the benchmark solved at primary prices, both valued with the second model's gain. Observed 2.361 and benchmark 2.774 points per team-game, gap 0.412. Stakes thirds of the second model's gain are cut at 0.60 and 1.56 points.

| Innings | Low stakes | Mid stakes | High stakes | All |
|---|---|---|---|---|
| 1-3 | -0.3 | 5.5 | 78.3 | 83.5 |
| 4-6 | -1.8 | -0.8 | 33.7 | 31.1 |
| 7-8 | -1.2 | -1.3 | -0.1 | -2.6 |
| 9+ | -0.4 | -0.3 | -11.3 | -12.1 |

Entries are percent of the gap. The benchmark is not re-solved at the second model's prices here; Table A1 has that row.
