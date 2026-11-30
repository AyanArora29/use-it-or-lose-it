# Held-out games: fit through July 31, scored on August-September (775 games, 1,550 team-games, 113,378 pitches, 100 draws)

Observed value 2.210 and benchmark value 2.598 points per team-game; gap 0.387. Stakes terciles cut at 0.48 and 1.26 points (training window).

## Benchmark minus observed value, points per team-game

| Innings | Low stakes | Mid stakes | High stakes | All |
|---|---|---|---|---|
| 1-3 | -0.009 | +0.008 | +0.276 | +0.276 |
| 4-6 | -0.011 | -0.010 | +0.126 | +0.105 |
| 7-8 | -0.010 | -0.005 | +0.058 | +0.043 |
| 9+ | -0.003 | -0.002 | -0.032 | -0.037 |
| All | -0.033 | -0.009 | +0.429 | +0.387 |

## Share of the gap, percent

| Innings | Low stakes | Mid stakes | High stakes | All |
|---|---|---|---|---|
| 1-3 | -2.3 | 2.1 | 71.4 | 71.1 |
| 4-6 | -2.8 | -2.5 | 32.5 | 27.2 |
| 7-8 | -2.6 | -1.2 | 14.9 | 11.1 |
| 9+ | -0.7 | -0.6 | -8.2 | -9.4 |
| All | -8.4 | -2.2 | 110.7 | 100.0 |

The first three innings hold 71.1% of the gap (oot_06.py: 71.1%); high-stakes calls in those innings hold 71.4%.
Game-clustered 95% interval for that share, fits and draws held fixed: 55% to 97%.
