# Nov 1, 2026 analyses: the umpire pilot and the runs-vs-wins comparison

Inputs: the public rolling release of AyanArora29/use-it-or-lose-it as of the Nov 1 nightly run (15:54-16:35 UTC): opps_2026.parquet (sha256 9ad1aa3d...fa75a), perception_pm_2026.npz, perception_fit_2026.json, dp_C_2026.npy, statcast_2023-2026.parquet. Scripts in this folder; they import the repo's engine (code/engine, code/analysis) for the DP solver and half-inning paths. Policy evaluation re-implements tier1_dp_2026.simulate (same rule, same inventory logic) with identical epsilon draws across policies so differences are paired. The pooled run reproduces the release benchmark (2.563 vs published 2.557; the difference is draw noise).

## 1. Umpire-aware challenging: null

Question: does conditioning the overturn probability on the home-plate umpire (his season tendency to miss, by side and by edge) add value over the league-pooled prior the paper uses?

Signal (ump_signal_01.py): the share of called strikes ABS would overturn ranges 8.4%-15.2% across umpires after shrinkage (league 12.2%); called balls 3.9%-5.3% (league 4.6%). At a perceived 1-inch miss the batter's posterior overturn probability is 0.24 pooled and 0.17-0.33 by umpire; fielders 0.33 pooled, 0.26-0.40. Early-game miss rate does not predict late-game miss rate within a game once the umpire's season mean is removed (r = 0.011, permutation band 0.041). Top-edge and bottom-edge generosity are negatively correlated across umpires (-0.43): zones are shifted, not uniformly large or small.

Value (ump_policy_02.py, ump_policy_03_edge.py; 100 paired draws, 4,850 team-games, umpire priors from the umpire's other games, shrinkage K = 300 or 100 pitches toward the pooled prior):

| Policy | WP points per team-game | Lift vs pooled (95% paired game bootstrap) |
|---|---|---|
| Observed realized | 2.102 | |
| Pooled prior (paper benchmark) | 2.563 | |
| Umpire prior, leave-one-game-out | 2.556 | -0.007 (-0.014 to +0.001) |
| Edge prior (top/bottom/side), pooled across umpires | 2.569 | +0.006 (+0.002 to +0.010) |
| Umpire x edge prior, leave-one-game-out | 2.556 | -0.007 (-0.016 to +0.002) |
| Out of time: priors fitted before Aug 1, Aug-Sep games (1,550 team-games) | pooled 2.618, umpire 2.595 | -0.024 (-0.037 to -0.011) |

Reading: the umpire's tendency moves the odds on a given pitch by a few points; the only decisions that change are the ones already at break-even, where either choice has about the same expected value. The value in the problem is in perceiving the pitch (oracle 6.36), not in knowing who is calling it. Within-game form carries no information. Report as a one-paragraph negative result; it contradicts the practitioner tools that build umpire tendencies into challenge advice (TapToChallenge umpire pages, Hamm's Challenge Leverage Score).

## 2. Run expectancy vs win probability as the objective

Question: does the objective change which calls to challenge, and what does using runs cost in wins? Wharton (Pipping-Gamon et al. 2026) values a correction in run expectancy; Pathak and this paper use win probability.

Method (re_vs_wp_04.py, re_vs_wp_05_checks.py): RE288 from Statcast 2023-25 regular season, runs to the end of the half-inning by base-out-count, shrunk toward the base-out mean with weight 100 (Wharton's recipe), bottom halves of innings 9+ excluded (walk-off truncation); 2,068,722 pitches. RE gain of a correction = [R(ball) + RE(after ball)] - [R(strike) + RE(after strike)], side-symmetric. The paper's dynamic program re-solved with g = RE gain on the same streams (2 replications, 60 iterations; cycles by at most 0.009 runs in a few cells; a damped iteration and the odd phase give the same policy values). Paired evaluation of the WP policy (published C, g = WP) and the RE policy (C_RE, g = RE) with identical draws.

| | WP points per team-game | Runs per team-game | Challenges per team-game | Success rate |
|---|---|---|---|---|
| Observed realized | 2.102 | 0.2152 | 2.174 | 0.539 |
| WP-objective policy | 2.563 | 0.2357 | 2.717 | 0.429 |
| RE-objective policy | 2.484 | 0.2644 | 3.025 | 0.428 |

- WP value lost by using the RE policy: +0.079 pp per team-game (95% paired game bootstrap +0.064 to +0.094); 3.1% of the WP benchmark; 17% of the observed gap (2.563 - 2.102).
- RE value lost by using the WP policy: +0.029 runs per team-game, 10.9% of the RE benchmark.
- Capture in each currency: observed/WP-policy 0.820 (WP units); observed/RE-policy 0.814 (RE units).
- Corrected Nov 29, 2026: decisions disagree on 2.31% of decisions with a challenge in hand under both policies (WP challenges where RE passes: 0.90%; RE challenges where WP passes: 1.40%). By inning band and score margin, disagreement rises from 1.3% (innings 1-3, tied; five in six WP-only) to 10.9% (ninth or later, 4+ runs; nine in ten RE-only). The figures first written here (1.80%, 0.75%, 1.05%, 5.2%) weighted an already-weighted share by availability a second time; `re_vs_wp_04.py` is fixed and its new log is `results/2026-11-29/run_re_vs_wp_04_corrected.log`. Values, intervals and the table above are unchanged. Among disagreements, calls with three balls or two strikes are 31% (base 26%) and high-WP-stakes calls 36% (base 34%); these were 32% and 38% under the old weighting.

Wharton-window reproduction (games from Jul 16, 2026; 983 games; both teams per game; run units): observed 0.462 runs and 4.59 challenges per game; our RE policy 0.534 runs and 6.07 challenges per game; ratio 0.865. Wharton reports 0.452 vs 0.536 (0.843) and 4.59 vs 6.14 on the same window with their own pipeline.

Reading: run expectancy is the right currency for a season-long leaderboard and the wrong one for a decision in the ninth inning of a close game. The RE policy spends its extra challenges in lopsided games where a correction is worth nothing in win probability, and holds back in tied games where it is worth most. The paper's section is "the objective matters", with the Wharton reproduction as the replication sentence.

## Files
- ump_signal_01.py, run log in ump_signal_01.log
- ump_policy_02.py (umpire LOGO + out-of-time), run_k300.log
- ump_policy_03_edge.py (edge and umpire x edge), run_edge_k100.log
- re_vs_wp_04.py (RE288, RE DP, paired evaluation), run_re_vs_wp.log
- re_vs_wp_05_checks.py (solver cycling, Wharton window), run_re_checks.log
- Outputs kept in the local data folder: dp_C_RE_2026.npy, dp_C_RE_2026_damped.npy, re288_2023_2025.npy, opps_2026_with_re.parquet (reproducible from the release assets with the scripts above).

## 3. Out-of-time headline (oot_06.py, run_oot.log)

Everything learned is fit on games through July 31 (1,650 games, 241,110 opportunities) and scored once on August-September (775 games, 113,378 opportunities, 1,550 team-games), 100 perception draws. Training-window scales 3.061 / 1.899 inches; training DP V(2) at first pitch, tie: 2.442 pp.

| Policy | Aug-Sep (out of time), pp per team-game | Challenges | Success | Training window in sample |
|---|---|---|---|---|
| Observed realized | 2.210 | 2.308 | 0.548 | 2.052 |
| Benchmark (optimal) | 2.598 | 2.734 | 0.428 | 2.510 |
| Card (48 thresholds, fit on training) | 2.401 | 2.509 | 0.469 | 2.332 |
| Naive, challenge if p >= 0.5 | 1.163 | 1.373 | 0.637 | 1.161 |
| Oracle | 6.426 | 4.968 | 1.000 | 6.322 |

- Capture out of time 0.851 (game-clustered bootstrap, fits fixed: 0.804-0.898); matches the published robustness row (0.853).
- Card recovers 49.1% of the gap out of time (23.6%-64.0%) against 61.3% in sample on the training window and 60.3% on the full season.
- Missed value by inning band (test): 1-3: 71%; 4-6: 27%; 7-8: 11%; 9+: -9% (observed late challenges worth slightly more than the benchmark's, which spent earlier).
- By side (test): batters 68% of the gap (1.187 benchmark vs 0.925 observed), fielders 32% (1.410 vs 1.285). Observed challenges Aug-Sep: batters 1,539 at 50.8%, catchers 1,979 at 58.2%, pitchers 59 at 45.8%.
- Outputs: oot_card_train_2026.csv, oot_C_train_2026.npy, oot_summary_2026.json in the local data folder.
