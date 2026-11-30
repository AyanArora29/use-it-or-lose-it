# The scoreboard card on the held-out games: where its gain comes from

Fit through July 31, scored on August-September: 775 games, 1,550 team-games, 113,378 eligible pitches, 400 perception draws (seed 7).
Values in win-probability points per team-game. Stakes thirds are the fitting window's, cut at 0.48 and 1.26 points.
Observed 2.2102, card 2.3734, benchmark 2.5924; the card with thresholds rounded to whole percents 2.3745.
The card's and the benchmark's totals equal those of results/2026-11-29/card_stakes_oot.json.

## 1. High-stakes calls in the first three innings against all other calls

| Group | Pitches | Observed | Card | Card minus observed | Benchmark | Benchmark minus observed |
|---|---|---|---|---|---|---|
| Innings 1-3, high stakes | 14,420 | 0.650 | 0.826 | +0.175 | 0.928 | +0.277 |
| All other pitches | 98,958 | 1.560 | 1.548 | -0.012 | 1.665 | +0.105 |
| All eligible pitches | 113,378 | 2.210 | 2.373 | +0.163 | 2.592 | +0.382 |

The card's gain on high-stakes calls in innings 1-3 is +0.1751 of its +0.1631 in all (107%); on all other pitches it is -0.0120.
Game-clustered 95% intervals (3,000 resamples of whole games; fits, card and draws held fixed): all pitches +0.043 to +0.286; innings 1-3, high stakes +0.114 to +0.241; all other pitches -0.117 to +0.088.

Wrong calls among the 14,420 high-stakes calls of innings 1-3: 922. Teams challenged 325 of them, the card 396.4 and the benchmark 444.1, in expectation over the draws.

## 2. The 24-leaf tree fit without the weights

Value 2.3337, +0.1235 against observed. On high-stakes calls in innings 1-3 it gains +0.1292 (105% of its gain) and on all other pitches -0.0057.
Game-clustered 95% intervals: all pitches +0.003 to +0.246; innings 1-3, high stakes +0.066 to +0.195; all other pitches -0.110 to +0.094.

## 3. Card minus observed value by inning band and stakes third

| Innings | Low stakes | Mid stakes | High stakes | All |
|---|---|---|---|---|
| 1-3 | -0.000 | +0.015 | +0.175 | +0.190 |
| 4-6 | -0.007 | -0.015 | -0.010 | -0.032 |
| 7-8 | -0.007 | -0.005 | +0.018 | +0.006 |
| 9+ | -0.001 | +0.002 | -0.002 | -0.001 |
| All | -0.015 | -0.002 | +0.181 | +0.163 |

## 4. Challenges per team-game by inning band: teams, the card and the benchmark

| Innings | Teams | Card | Benchmark |
|---|---|---|---|
| 1-3 | 0.682 | 0.996 | 0.987 |
| 4-6 | 0.763 | 0.772 | 0.853 |
| 7-8 | 0.512 | 0.500 | 0.536 |
| 9+ | 0.351 | 0.416 | 0.357 |
| All | 2.308 | 2.683 | 2.733 |
