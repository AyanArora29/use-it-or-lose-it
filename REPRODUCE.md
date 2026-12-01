# Reproducing the tables and figures

Every number in the paper's tables and figures comes from a script in this repository run on public data. This page maps each exhibit to its script, its inputs and the file that holds the published values.

Data: the nightly workflow (`.github/workflows/nightly.yml`) pulls Statcast and the MLB StatsAPI feeds, runs `code/analysis/build_all.py` and publishes its outputs to the rolling `data` release with `run_manifest.json` (input and source hashes). In the commands below, `<data>` is a folder holding the release files and `<repo>` is a clone of this repository. Frozen copies of the values used in the paper are under `results/`.

The paper was shortened before submission and its exhibits renumbered. Scripts and result files written before that name tables, figures and sections by their old numbers; the last section of this page maps old numbers to new ones.

## Headline (nightly build)

| Exhibit | Script | Published values |
|---|---|---|
| Table 1, full-season column: observed, benchmark, more-likely-than-not, oracle, capture, challenges per team-game and success rates; Section 4.1, overturned calls per team-game and the success rate of the more-likely-than-not rule | `code/analysis/tier1_dp_2026.py --draws 200 --reps 2` (run by `build_all.py`) | `tier1_results_2026.json`, `tier1_policies_2026.csv`; frozen in `results/2026-09-28/` |
| Capture interval; intervals for the thresholds of Table 2 | `code/analysis/bootstrap_2026.py --B 200 --draws 30` | `tier1_bootstrap_2026.md`; frozen in `results/2026-09-28/` |
| Table 2, the card | `tier1_dp_2026.py` | `tier1_card_2026.csv`; frozen in `results/2026-09-28/` |
| Section 4.2, the gap by inning band and by side (the first three innings' share; the batting and fielding sides' shares; challenges and success rates by inning band) | `code/analysis/decompose_2026.py` (run by `build_all.py`) | `tier1_decomposition_2026.md`, `tier1_decomposition_2026.csv`; frozen in `results/2026-09-28/` |
| Figure 2, value of holding a challenge and challenges per team-game | `FIG_HEIGHT=2.1 python code/analysis/paper_fig2_value_use.py <data>` | reads `tier1_mtv_2026.csv`, `tier1_decomposition_2026.csv` |
| Section 2, verdict agreement and the match with the public leaderboards | `code/analysis/build_opps_2026.py` | `verification_2026.md` |

The headline file is identical from night to night and across machines once the season's data are complete (checked on four machines; last on Nov 29, 2026, `results/2026-11-29/wp_rebuild.md`).

## Tabulations of the opportunity table

| Exhibit | Script | Published values |
|---|---|---|
| Section 2, challenges and overturn rates by role | `python code/analysis/paper_exhibits_2026.py <data>` | `results/2026-11-01/paper_exhibits_2026.md`, first table |
| Sections 1, 4.2 and 7, challenges by stakes against the benchmark (all calls, each side, called third strikes, called ball fours) | the same script; its last table | `results/2026-11-29/paper_exhibits_2026.md` |
| Figure 3, challenges by stakes | `python code/analysis/paper_fig_stakes.py results/2026-11-29/paper_exhibits_2026.md out.png` | reads the table above; nothing is recomputed |
| Sections 1, 4.2 and 7, the share of the gap on high-stakes calls in the first three innings over the full season, and the wrong calls among them that teams and the benchmark challenged; Sections 1 and 4.1, value per overturned call; Section 3.1 and Appendix A, negative estimated gains, the observed value with signed gains and the check of win-probability changes against Statcast; Section 4.3, the thresholds of Table 2 that differ between the full-season fit and the fit through July 31; Section 5, challenges in the ninth inning with the benchmark's own inventory, with the benchmark started in the ninth on the challenges the team then held, and with its rule at the challenges teams held on every pitch, and challenges held entering the ninth; Appendix B, the fitted model of players' decisions replayed as a policy; not in the paper, the gap by inning and stakes at the second win-probability model's prices | `python code/analysis/final_tabulations_15.py <data> <repo>` (sums over the published tables, with `perception_pm_2026.npz` for the ninth inning, where the rule's own count of challenges is carried exactly from pitch to pitch; no random draws) | `results/2026-11-30/final_tabulations.md` |
| Figure 1, posterior and prior of the margin | `python code/analysis/paper_fig1_posterior.py <data> out.png` | reads `perception_pm_2026.npz`, `opps_2026.parquet` |
| Figure 4, value of policies and of sharper perception | `python code/analysis/paper_fig3_value_ladder.py <data>/tier1_results_2026.json results/2026-11-01/appendix_d_rows.csv out.png` | values of Table 1 and Table A1; the card bar is the card of Table 2 |

## November analyses (`python code/analysis/<script> <data> <repo>`; logs and outputs in `results/2026-11-01/`)

| Exhibit | Script | Published values |
|---|---|---|
| Table 1, out-of-time column (values, capture, challenges and success rates); Section 4.2, the first three innings' share on the test window | `oot_06.py` | `run_oot.log`, `oot_card_train_2026.csv`, `RESULTS.md` |
| Sections 1 and 4.2, the share of the gap on high-stakes calls in the first three innings on the test window | `oot_gap_cells_16.py <data> <repo>` (the fit, the scoring and the seeds of `oot_06.py`; stops if the first three innings' share is not that script's 71%) | `results/2026-11-30/oot_gap_cells.md` |
| Section 6 and Appendix B, the behavior model refit with six, nine and twelve stakes classes: the noise scales, the fitted model replayed as a policy, the benchmark and the capture ratio; the same replay out of time, fit through July 31 and replayed on August-September, with teams' challenges per team-game in both windows | `stakes_cells_17.py <data> <repo>` (stops if the three-class fit does not give the paper's scales, full season and through July) | `results/2026-11-30/stakes_cells.md` |
| Sections 1 and 4.3 and Appendix C, where the scoreboard card's gain on the test window comes from: high-stakes calls in the first three innings against all other calls, for the weighted card and for the tree fit without the weights; the card with its thresholds rounded to whole percents; the same decisions valued at the second win-probability model's prices | `card_gain_cells_18.py <data> <repo>` (the fit, the replay and the draws of `card_stakes_12.py`; needs the outputs of `oot_06.py` in `<data>`; stops if the card's total is not that script's) | `results/2026-11-30/card_gain_cells.md` |
| Section 4.5 and Appendix A, run expectancy against win probability; Section 5, the comparison on the post-All-Star window | `re_vs_wp_04.py`, `re_vs_wp_05_checks.py` | `run_re_vs_wp.log`, `run_re_checks.log`, `RESULTS.md`; the disagreement rates of Appendix A are in `results/2026-11-29/run_re_vs_wp_04_corrected.log` (the rates in the earlier logs divided by the wrong count; see the note in `RESULTS.md`) |
| Section 4.5 and Appendix A, the same comparison priced with the second win-probability model, the comparison out of time, and challenges by run margin | `re_vs_wp_pricing_14.py <data> <repo>` (needs the outputs of `re_vs_wp_04.py` and of `oot_06.py` in `<data>`) | `results/2026-11-29/re_vs_wp_pricing.json`, `run_re_vs_wp_pricing.log` |
| Section 4.6, umpire priors | `ump_signal_01.py <data>/opps_2026.parquet` (one argument: the opportunity table itself, not the folder); `ump_policy_02.py <data>`, `ump_policy_03_edge.py <data> 100`, `ump_policy_04_oracle.py <data>` (the folder, then optionally the shrinkage weight in pitches, default 300, and the number of draws, default 100; these three take no `<repo>`) | `ump_signal_01.log`, `run_k300.log`, `run_edge_k100.log`, `run_ump04.log` |
| Section 3.1, Brier scores of the win probability; the opening pair of Section 1 | `queue_q1_q4.py` | `queue_q1_q4_results.md` (its decomposition by inning is a 100-draw rerun and gives 78% for the first three innings where the nightly table above, which the paper quotes, gives 77%) |
| Table A1, the random-intercept row | `q9_random_effects.py`, `q9b_converge.py` | `q9_random_effects.json`, `q9b_converged.json`, `q9_capture_rows.csv`, `q9_run.log` |
| Section 4.1, capture by month; Section 4.2, the batting side's share by month | `by_month_09.py` | `capture_by_month.csv` (the paper's figures; a rerun on the Nov 29 release files gives every month within one point of them, May 76.8% against 76.0%) |
| Section 4.3, thresholds by inning alone and by inning and stakes, in sample | `card_curve_08.py` | `card_curve.json` |
| Section 4.3 and Appendix C, the card of Table 2 out of time when the stakes are told and when they are read off the scoreboard, cards cut on scoreboard states by size, and the confidence tests out of time | `card_stakes_12.py <data> <repo> 400 oot` and `... 200 full` (needs the outputs of `oot_06.py` in `<data>`) | `results/2026-11-29/card_stakes_oot.json`, `card_stakes_full.json`, `run_card_stakes_oot.log`, `run_card_stakes_full.log`; the scoreboard card's 24 leaves and 48 thresholds are in `scoreboard_card_oot.csv` (fit through July 31) and `scoreboard_card_full.csv` (full season) |
| Table C1 (Appendix C), the scoreboard card leaf by leaf, and what its tree splits on (Section 4.3) | `scoreboard_card_table_13.py <data> <repo>` (needs the outputs of `oot_06.py` in `<data>`; checks itself against `scoreboard_card_oot.csv`) | `results/2026-11-29/scoreboard_card_table.md`, `scoreboard_card_table.csv`, `run_scoreboard_card_table.log` (the paper prints the 24 rows in two parts of twelve and writes "occupied" where the file writes "runner on") |
| Table B1 (Appendix B), calibration by decile, fold-level scales and implied overturn rates | `calibration_2026.py --opps <data>/opps_2026.parquet --fit <data>/perception_fit_2026.json --out <folder for the two output files>` (named arguments; without them it reads and writes `data/derived/` inside the clone) | `calibration_2026.md`, `calibration_2026.csv` |
| Appendix A, count-adjustment slopes of the two win-probability models | `wp_delta_06.py` | `wp_delta_calibration.csv` |
| Section 3.3, the two-cycle of the solver | `solver_diag_05.py` | `solver_diag_fullseason.json`; the count of decisions that flip between the two phases is from a rerun, `results/2026-11-29/rerun_solver_diag_05.log` and `solver_diag_rerun.json` (that rerun's perception stream differs from the Nov 1 run's, so its other figures differ in the third decimal) |
| Table A1, the other rows | `code/analysis/robustness_2026.py` (run by `build_all.py`) | `results/2026-11-01/appendix_d_rows.csv` (the rows as tabled, from the nightly build of Nov 1; the paper prints eleven of the sixteen rows) |

Table A1 re-solves the program on one perception stream per row, and its rows change in the third decimal from one nightly run to the next (`results/2026-11-29/wp_rebuild.md` lists three runs). The tabled rows are frozen in `appendix_d_rows.csv`.

## Analyses kept here that the paper reports in a sentence or not at all

| Analysis | Script | Published values |
|---|---|---|
| Rule counterfactuals (third challenge, no retention) | `code/analysis/counterfactuals_2026.py` | `tier1_counterfactuals_2026.csv` |
| Verdict agreement by distance and edge; observed challenges by card cell | `paper_exhibits_2026.py` | `results/2026-11-01/paper_exhibits_2026.md`, second and third tables |
| Feed and leaderboard reconciliation of challenge counts | `build_opps_2026.py` | `verification_2026.md` |
| Random intercepts for players and teams | `q9_random_effects.py`, `q9b_converge.py` | `q9_random_effects.json`, `q9b_converged.json` |
| Opponent inventory | `q10_opponent_tokens.py` | `q10_opponent_tokens.json` |
| Noise scale by state | `slope_hetero_07.py` | `slope_heterogeneity.json` |
| The card with coarse or noisy confidence, in sample (confidence levels, rounded thresholds, noise on the probability and log-odds scales) | `card_confidence_11.py` | `results/2026-11-29/card_confidence.json`, `results/2026-11-29/run_card_confidence.log` |
| Pitchers' challenges; calibration error of the win probability | `queue_q1_q4.py` | `queue_q1_q4_results.md` |
| Fit statistics of the perception model | `calibration_2026.py` | `calibration_2026.md` |

## Win-probability tables

The lookup tables in `data/derived/` (called cubes in the code) are read by every analysis. `code/engine/retro_fetch.sh`, `retro_parse.py`, `wp_count.py build` and `wp_model.py fit` rebuild them from Retrosheet event files; `code/analysis/wp_rebuild_check.py` compares a rebuild with the shipped tables. The Nov 29, 2026 rebuild, its logs, the rebuilt tables and the full analysis rerun on them are in `results/2026-11-29/`.

## Old exhibit numbers

Scripts, logs and result files written before the paper was shortened use these numbers.

| Old | Now |
|---|---|
| Table 1 (roles) | Section 2, two sentences |
| Table 2 (value of policies) | Table 1 |
| Table 3 (two objectives) | Section 4.5 and Appendix A, in text |
| Table 4 (the card) | Table 2 |
| Table 5 (the card by how the player knows the stakes) | Section 4.3 and Appendix C, in text |
| Table B1 (verdict agreement by distance and edge) | Section 2, the total only |
| Table C1 (calibration by decile) | Table B1 |
| Table C2 (fit statistics) | not in the paper |
| Table D1 (robustness) | Table A1, eleven of sixteen rows |
| Table G1 (observed challenges by card cell) | not in the paper |
| Table I1 (the scoreboard card) | Table C1 |
| Figure 3 (value of policies and of sharper perception) | Figure 4; Figure 3 is now challenges by stakes |
| Sections 3, 4, 5 | Sections 3.1, 3.2, 3.3 |
| Sections 6.1, 6.2, 6.3, 6.4, 6.5, 6.6 | Sections 4.1, 4.2, 4.5, 4.6, 4.3, 4.4 |
| Section 6.7 (postseason) | not in the paper |
| Sections 7, 8, 9 | Sections 5, 6, 7 |
| Appendix A (win-probability inputs), D (robustness), E (run expectancy) | Appendix A |
| Appendix C (calibration) | Appendix B |
| Appendix G (the card against the challenges teams made), I (the scoreboard card) | Appendix C and Section 4.3 |
| Appendix B (zone geometry), F (solver), H (three challenge counts) | Sections 2 and 3.3, in a sentence each |

## Checks

`python code/engine/abs_zone.py`, `python -m pytest tests -q`, `python code/engine/test_dp.py`, `python code/engine/perception.py`.

The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.
