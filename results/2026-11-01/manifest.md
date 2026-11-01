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
