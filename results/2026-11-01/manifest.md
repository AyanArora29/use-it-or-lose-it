# results/2026-11-01 — calibration of the challenge-propensity model

Produced 2026-11-01 from the rolling `data` release (nightly run started 2026-11-01T15:54:01Z, completed 16:35:37Z, 200 bootstrap replicates; see that run's `run_manifest.json` for source and input hashes). Code unchanged since a39b259 except the new script `code/analysis/calibration_2026.py`.

Inputs (SHA-256):

- `opps_2026.parquet` 9ad1aa3de77ec9278dcb731eb288f368f5096253779c760c9cc556afd24fa75a
- `perception_fit_2026.json` 0ce6b9ce95482146b246a25a1038ad24b63ba5735c10f1be9d720fa56ee08270

Files:

- `calibration_2026.md`: Brier and log-loss of the production probit against the cell-mean and margin-only baselines, in sample and 5-fold out of fold (grouped by game), with the implied vs realized overturn rate of challenges.
- `calibration_2026.csv`: decile calibration tables (predicted vs observed challenge rate) for both sides, in sample and out of fold.

Headline: out-of-fold decile calibration matches within 0.5 percentage points in every decile for both sides; fold-level noise scales are 3.01-3.06 in (batting) and 1.87-1.90 in (fielding); the model's implied overturn rate of predicted challenges is 0.501 (batting) and 0.578 (fielding) against realized 0.489 and 0.580.

Command: `python code/analysis/calibration_2026.py` (reads `data/derived/opps_2026.parquet` and `perception_fit_2026.json`; writes `calibration_2026.md/.csv` to `data/derived/`).

## Added November 29, 2026: the other November analyses

Run November 1, 2026 on the same release files (scripts in `code/analysis/`, arguments `<data_dir> <repo_dir>` unless the header says otherwise). `REPRODUCE.md` at the repository root maps each file to the table or figure it supports.

- `RESULTS.md`: umpire priors (null), run expectancy against win probability, out-of-time headline. Logs: `ump_signal_01.log`, `run_k300.log`, `run_edge_k100.log`, `run_ump04.log`, `run_re_vs_wp.log`, `run_re_checks.log`, `run_oot.log`; `oot_card_train_2026.csv`.
- `queue_q1_q4_results.md`: win-probability Brier scores and calibration, value by role, full-season decomposition, the two opening examples.
- `q9_random_effects.json`, `q9b_converged.json`, `q9_capture_rows.csv`, `q9_run.log`: random-intercept perception fits. `q10_opponent_tokens.json`: opponent inventory.
- `solver_diag_fullseason.json`, `wp_delta_calibration.csv`, `slope_heterogeneity.json`, `card_curve.json`, `capture_by_month.csv`: solver two-cycle, count-delta calibration, noise scale by state, card size and confidence noise, capture by month.
- `appendix_d_rows.csv`: the robustness rows as tabled (nightly build of November 1 plus the two random-intercept rows).
- `paper_exhibits_2026.md`: output of `code/analysis/paper_exhibits_2026.py` on the release files of November 29 (roles, verdict agreement, observed challenges by card cell).

Local paths in the logs were shortened to file names; nothing else was edited.
