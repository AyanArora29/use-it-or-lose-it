# Reproducing the tables and figures

Every number in the paper's tables and figures comes from a script in this repository run on public data. This page maps each exhibit to its script, its inputs and the file that holds the published values.

Data: the nightly workflow (`.github/workflows/nightly.yml`) pulls Statcast and the MLB StatsAPI feeds, runs `code/analysis/build_all.py` and publishes its outputs to the rolling `data` release with `run_manifest.json` (input and source hashes). In the commands below, `<data>` is a folder holding the release files and `<repo>` is a clone of this repository. Frozen copies of the values used in the paper are under `results/`.

## Headline (nightly build)

| Exhibit | Script | Published values |
|---|---|---|
| Table 2, full-season column: observed, benchmark, card, more-likely-than-not, oracle, capture, card share of the gap, challenges per team-game | `code/analysis/tier1_dp_2026.py --draws 200 --reps 2` (run by `build_all.py`) | `tier1_results_2026.json`; frozen in `results/2026-09-28/` |
| Capture interval and card-cell intervals | `code/analysis/bootstrap_2026.py --B 200 --draws 30` | `tier1_bootstrap_2026.md`; frozen in `results/2026-09-28/` |
| Table 4, the card | `tier1_dp_2026.py` | `tier1_card_2026.csv`; frozen in `results/2026-09-28/` |
| Sections 1 and 6.2, the gap by inning band and by side (the first three innings' share; the batting and fielding sides' shares; challenges and success rates by inning band) | `code/analysis/decompose_2026.py` (run by `build_all.py`) | `tier1_decomposition_2026.md`, `tier1_decomposition_2026.csv`; frozen in `results/2026-09-28/` |
| Figure 2, value of holding a challenge and challenges per team-game | `FIG_HEIGHT=2.1 python code/analysis/paper_fig2_value_use.py <data>` | reads `tier1_mtv_2026.csv`, `tier1_decomposition_2026.csv` |
| Rule counterfactuals (third challenge, no retention) | `code/analysis/counterfactuals_2026.py` | `tier1_counterfactuals_2026.csv` |
| Verdict agreement, feed and leaderboard reconciliation (Appendix H) | `code/analysis/build_opps_2026.py` | `verification_2026.md` |

The headline file is identical from night to night and across machines once the season's data are complete (checked on four machines; last on Nov 29, 2026, `results/2026-11-29/wp_rebuild.md`).

## Tabulations of the opportunity table

| Exhibit | Script | Published values |
|---|---|---|
| Table 1, roles; Table B1, verdict agreement by distance and edge; Table G1, observed challenges by card cell | `python code/analysis/paper_exhibits_2026.py <data>` | `results/2026-11-01/paper_exhibits_2026.md` |
| Sections 1, 6.2 and 9 and Appendix G, challenges by stakes against the benchmark (all calls, each side, called third strikes, called ball fours) | the same script; its last table | `results/2026-11-29/paper_exhibits_2026.md` (the three tables above, unchanged, and this one) |
| Figure 1, posterior and prior of the margin | `python code/analysis/paper_fig1_posterior.py <data> out.png` | reads `perception_pm_2026.npz`, `opps_2026.parquet` |
| Figure 3, value of policies and of sharper perception | `python code/analysis/paper_fig3_value_ladder.py <data>/tier1_results_2026.json results/2026-11-01/appendix_d_rows.csv out.png` | values of Table 2 and Table D1 |

## November analyses (`python code/analysis/<script> <data> <repo>`; logs and outputs in `results/2026-11-01/`)

| Exhibit | Script | Published values |
|---|---|---|
| Table 2, out-of-time column; decomposition by inning and side on the test window | `oot_06.py` | `run_oot.log`, `oot_card_train_2026.csv`, `RESULTS.md` |
| Table 3 and Section 6.3, run expectancy against win probability; Section 7, the comparison on the post-All-Star window | `re_vs_wp_04.py`, `re_vs_wp_05_checks.py` | `run_re_vs_wp.log`, `run_re_checks.log`, `RESULTS.md`; the disagreement rates of Section 6.3 are in `results/2026-11-29/run_re_vs_wp_04_corrected.log` (the rates in the earlier logs divided by the wrong count; see the note in `RESULTS.md`) |
| Section 6.3 and Appendix E, the same comparison priced with the direct count-level cube, the comparison out of time, and challenges by run margin | `re_vs_wp_pricing_14.py <data> <repo>` (needs the outputs of `re_vs_wp_04.py` and of `oot_06.py` in `<data>`) | `results/2026-11-29/re_vs_wp_pricing.json`, `run_re_vs_wp_pricing.log` |
| Section 6.4, umpire priors | `ump_signal_01.py <data>/opps_2026.parquet` (one argument: the opportunity table itself, not the folder); `ump_policy_02.py <data>`, `ump_policy_03_edge.py <data> 100`, `ump_policy_04_oracle.py <data>` (the folder, then optionally the shrinkage weight in pitches, default 300, and the number of draws, default 100; these three take no `<repo>`) | `ump_signal_01.log`, `run_k300.log`, `run_edge_k100.log`, `run_ump04.log` |
| Section 3, Brier scores and calibration of the win probability; the opening pair; pitchers' challenges (Section 6.6) | `queue_q1_q4.py` | `queue_q1_q4_results.md` (its decomposition by inning is a 100-draw rerun and gives 78% for the first three innings where the nightly table above, which the paper quotes, gives 77%) |
| Section 4, random intercepts; Table D1, last two rows | `q9_random_effects.py`, `q9b_converge.py` | `q9_random_effects.json`, `q9b_converged.json`, `q9_capture_rows.csv`, `q9_run.log` |
| Section 5, opponent inventory | `q10_opponent_tokens.py` | `q10_opponent_tokens.json` |
| Section 4, noise scale by state | `slope_hetero_07.py` | `slope_heterogeneity.json` |
| Section 6.2, capture by month | `by_month_09.py` | `capture_by_month.csv` (the paper's figures; a rerun on the Nov 29 release files gives every month within one point of them, May 76.8% against 76.0%) |
| Section 6.5, card size and confidence noise | `card_curve_08.py` | `card_curve.json` |
| Table 5, Section 6.5 and Appendix G, the card when the stakes are read off the scoreboard, cards cut on scoreboard states, and the confidence tests out of time | `card_stakes_12.py <data> <repo> 400 oot` and `... 200 full` (needs the outputs of `oot_06.py` in `<data>`) | `results/2026-11-29/card_stakes_oot.json`, `card_stakes_full.json`, `run_card_stakes_oot.log`, `run_card_stakes_full.log`; the scoreboard card's 24 leaves and 48 thresholds are in `scoreboard_card_oot.csv` (fit through July 31) and `scoreboard_card_full.csv` (full season) |
| Table I1 (Appendix I), the scoreboard card leaf by leaf, and what its tree splits on (Section 6.5, Appendix G) | `scoreboard_card_table_13.py <data> <repo>` (needs the outputs of `oot_06.py` in `<data>`; checks itself against `scoreboard_card_oot.csv`) | `results/2026-11-29/scoreboard_card_table.md`, `scoreboard_card_table.csv`, `run_scoreboard_card_table.log` |
| Section 6.5 and Appendix G, the card with coarse or noisy confidence (confidence levels, rounded thresholds, noise on the probability and log-odds scales) | `card_confidence_11.py` | `results/2026-11-29/card_confidence.json`, `results/2026-11-29/run_card_confidence.log` |
| Appendix C, calibration tables | `calibration_2026.py --opps <data>/opps_2026.parquet --fit <data>/perception_fit_2026.json --out <folder for the two output files>` (named arguments; without them it reads and writes `data/derived/` inside the clone) | `calibration_2026.md`, `calibration_2026.csv` |
| Appendix C, count-delta calibration | `wp_delta_06.py` | `wp_delta_calibration.csv` |
| Appendix F, solver diagnostics | `solver_diag_05.py` | `solver_diag_fullseason.json`; the count of decisions that flip between the two phases is from a rerun, `results/2026-11-29/rerun_solver_diag_05.log` and `solver_diag_rerun.json` (that rerun's perception stream differs from the Nov 1 run's, so its other figures differ in the third decimal) |
| Table D1, first fourteen rows | `code/analysis/robustness_2026.py` (run by `build_all.py`) | `results/2026-11-01/appendix_d_rows.csv` (the rows as tabled, from the nightly build of Nov 1) |

Table D1 re-solves the program on one perception stream per row, and its rows change in the third decimal from one nightly run to the next (`results/2026-11-29/wp_rebuild.md` lists three runs). The tabled rows are frozen in `appendix_d_rows.csv`.

## Win-probability cubes

The cubes in `data/derived/` are read by every analysis. `code/engine/retro_fetch.sh`, `retro_parse.py`, `wp_count.py build` and `wp_model.py fit` rebuild them from Retrosheet event files; `code/analysis/wp_rebuild_check.py` compares a rebuild with the shipped cubes. The Nov 29, 2026 rebuild, its logs, the rebuilt cubes and the full analysis rerun on them are in `results/2026-11-29/`.

## Checks

`python code/engine/abs_zone.py`, `python -m pytest tests -q`, `python code/engine/test_dp.py`, `python code/engine/perception.py`.

The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.
