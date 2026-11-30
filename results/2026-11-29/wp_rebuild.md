# Win-probability cubes: rebuild from fresh Retrosheet files (November 29, 2026)

The two win-probability lookup cubes in `data/derived/` (`wp_count_cube.npz`, primary; `wp_cube.npz`, direct count-level model) were built in August 2026 (commits 9d738be and a4f2c83) and have been used unchanged since; every release manifest carries their hashes. Their training inputs, the Retrosheet event files, are not in the repository. This note records a rebuild from freshly downloaded files and what it changes.

## What was run

1. `sh code/engine/retro_fetch.sh`: Retrosheet regular-season event files for 2015-2025 from the Chadwick Baseball Bureau's copy (https://github.com/chadwickbureau/retrosheet, commit ee82e50bad713c27df6ca12a81d206de4267e073), converted with Chadwick 0.10.0 `cwevent -f 0-96 -x 0-62`. Games per season: 2,429 / 2,428 / 2,430 / 2,431 / 2,429 / 898 / 2,429 / 2,430 / 2,430 / 2,429 / 2,430.
2. `python code/engine/retro_parse.py`: 7,423,740 pitch rows (log: `retro_parse.log`).
3. `python code/engine/wp_count.py build`: base model fit on 1,655,199 plate-appearance starts (2015-2025 without 2020; held-out log-loss 0.4690, Brier 0.1574); transition table from 913,349 plate appearances of 2021-2025 (log: `wp_count_build.log`).
4. `python code/engine/wp_model.py fit`: direct count-level model (log: `wp_model_fit.log`).
5. `python code/analysis/wp_rebuild_check.py` (log: `wp_rebuild_check.log`).
6. `build_opps_2026.py`, `perception_fit_2026.py`, `tier1_dp_2026.py --draws 200 --reps 2` and `robustness_2026.py`, once on the shipped cubes and once on the rebuilt cubes, with the release inputs of November 29 (hashes in `run_manifest_nightly_2026-11-29.json`).

Environment: Python 3.13.18, scikit-learn 1.9.1, numpy 2.5.3, pandas 3.0.5, pyarrow 26.0.1, numba 0.68.1, scipy 1.18.1. The August build environment was not recorded.

## Result 1: the cubes are not reproduced cell for cell

| | Primary cube | Direct cube |
|---|---|---|
| Cells compared | 191,520 | 133,056 |
| Absolute difference, points: median | 0.127 | 0.163 |
| mean | 0.258 | 0.498 |
| 95th percentile | 0.895 | 2.085 |
| maximum (an extra-inning cell) | 11.08 | 17.83 |
| Share of cells within 0.5 points | 84% | 71% |
| Ball-minus-strike values on the grid: correlation | 0.9949 | 0.8909 |

Notes.
- The cube-building logic of `wp_count.py` has not changed since the shipped primary cube was committed (only file paths did), and running the August 17 version of the script on today's files misses the August 17 cube by the same amount (mean 0.262 points). The difference therefore comes from the library versions or the input files of the August build, not from a code change.
- The shipped direct cube was fit on 2015-2025 including 2020 (the August version of `wp_model.py`); the current code leaves 2020 out, so the rebuilt direct cube differs by construction as well.
- On the 355,555 called pitches of 2026, the reversal values from the shipped and the rebuilt primary cube correlate 0.9955; the absolute difference has mean 0.090, median 0.048 and 95th percentile 0.313 points.

## Result 2: the analysis does not depend on which cubes are used

Points per team-game, full 2026 season (2,425 games):

| | Observed | Benchmark | Card | More likely than not | Oracle | Capture | Card share of the gap |
|---|---|---|---|---|---|---|---|
| Published nightly build, Nov 29 (shipped cubes) | 2.1022 | 2.5568 | 2.3763 | 1.2003 | 6.3555 | 0.8222 | 0.603 |
| Same code and inputs on a fresh machine (shipped cubes) | 2.1022 | 2.5568 | 2.3763 | 1.2003 | 6.3555 | 0.8222 | 0.603 |
| Rebuilt cubes | 2.1137 | 2.5698 | 2.3943 | 1.2081 | 6.3970 | 0.8225 | 0.615 |

Robustness rows on the rebuilt cubes (`tier1_robustness_2026_rebuilt.csv`), capture ratio, with the nightly value of November 1 in parentheses: primary 0.822, 0.821, 0.824 (0.823, 0.823, 0.823); direct cube 0.788 (0.786); edge exclusions 0.824, 0.825, 0.828 (0.825, 0.824, 0.825); hurdle 0.903 and 0.783 (0.897, 0.783); batters at the fielding-side scale 0.713 (0.713); one inch 0.497 (0.498); half an inch 0.392 (0.392); player fixed effects 0.806 (0.804); out of time 0.849 (0.853). No row moves by 0.01.

Card thresholds (`tier1_card_2026_rebuilt.csv` against the published card): the 48 thresholds move by 0.65 percentage points on average; 18 change by a point or more after rounding; the largest changes are in the ninth-inning low-stakes cells (plate-appearance-ending: 6.1 points with one challenge held, 4.0 with two; count-changing: 3.2 and 2.7).

## A note on run-to-run noise in the robustness table

`robustness_2026.py` re-solves the program on one perception stream per row and scores 60 draws. The headline file (`tier1_results_2026.json`) is identical from night to night and across machines, but the robustness rows are not: the benchmark of the three primary rows was 2.556 / 2.562 / 2.550 in the Sep 28 snapshot, 2.553 / 2.556 / 2.556 on Nov 1 and 2.566 / 2.549 / 2.558 on Nov 29 (`tier1_robustness_2026_nightly_2026-11-29.csv`). Differences in the third decimal of that table are noise.

## Clean reruns of two November analyses on the same day

`oot_06.py` (`rerun_oot_06.log`) and `re_vs_wp_04.py` (`rerun_re_vs_wp_04.log`) were rerun from a fresh clone and the release files of November 29. Both reproduce the November 1 logs in `results/2026-11-01/`: out of time, observed 2.210, benchmark 2.598, card 2.401, capture 0.851 [0.804, 0.898]; run expectancy against win probability, 2.484 against 2.563 points, a loss of 0.079 [0.064, 0.094].

## Files

`wp_count_cube_rebuilt.npz`, `wp_cube_rebuilt.npz`, `retro_parse.log`, `wp_count_build.log`, `wp_model_fit.log`, `wp_rebuild_check.log`, `tier1_results_2026_rebuilt.json`, `tier1_card_2026_rebuilt.csv`, `tier1_robustness_2026_rebuilt.csv`, `tier1_robustness_2026_nightly_2026-11-29.csv`, `run_manifest_nightly_2026-11-29.json`, `rerun_oot_06.log`, `rerun_re_vs_wp_04.log`.

The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.
