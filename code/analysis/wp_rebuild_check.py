"""wp_rebuild_check.py - compare rebuilt win-probability cubes with the shipped ones, cell by cell.

Usage:  python code/analysis/wp_rebuild_check.py <dir_with_shipped_cubes> <dir_with_rebuilt_cubes> [opps_shipped.parquet opps_rebuilt.parquet]

Each directory holds wp_count_cube.npz (primary, count-composed) and wp_cube.npz (direct count-level model).
The rebuilt cubes come from code/engine/retro_fetch.sh, retro_parse.py, `wp_count.py build` and `wp_model.py fit`.
With the two optional opportunity tables (build_opps_2026.py run once on each pair of cubes) the script also compares
the reversal values g on the 2026 called pitches.

A gradient-boosted refit is not bit-reproducible across library versions, so the comparison is by value, not by hash.
"""
import hashlib
import os
import sys

import numpy as np

A, B = sys.argv[1], sys.argv[2]


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


for name, label in (("wp_count_cube.npz", "primary cube (count-composed)"), ("wp_cube.npz", "direct count-level cube")):
    pa, pb = os.path.join(A, name), os.path.join(B, name)
    a, b = np.load(pa)["cube"], np.load(pb)["cube"]
    d = np.abs(a - b) * 100
    m = ~np.isnan(d)
    print(f"== {label}: shape {a.shape}; shipped sha256 {sha(pa)[:16]}, rebuilt sha256 {sha(pb)[:16]}")
    print(f"   cells compared {int(m.sum()):,}; same NaN mask {bool((np.isnan(a) == np.isnan(b)).all())}; exactly equal {100 * float((a[m] == b[m]).mean()):.1f}%")
    print(f"   absolute difference, win-probability points: median {np.nanmedian(d):.3f}, mean {np.nanmean(d):.3f}, "
          f"95th percentile {np.nanpercentile(d, 95):.3f}, 99th {np.nanpercentile(d, 99):.3f}, max {np.nanmax(d):.2f}")
    print("   share of cells within 0.1 / 0.25 / 0.5 / 1.0 points: " + " / ".join(f"{100 * float((d[m] <= t).mean()):.0f}%" for t in (0.1, 0.25, 0.5, 1.0)))
    i = np.unravel_index(np.nanargmax(d), d.shape)
    print(f"   largest difference at cell {tuple(int(x) for x in i)} (inning, half, outs, bases, score, balls, strikes): shipped {a[i]:.4f}, rebuilt {b[i]:.4f}")
    # value of turning a called strike into a ball at each count: WP(b+1, s) - WP(b, s+1)
    fa = (a[..., 1:, :-1] - a[..., :-1, 1:]) * 100
    fb = (b[..., 1:, :-1] - b[..., :-1, 1:]) * 100
    k = ~np.isnan(fa) & ~np.isnan(fb)
    print(f"   ball-minus-strike values on the grid: correlation {np.corrcoef(fa[k], fb[k])[0, 1]:.4f}, mean absolute difference {np.abs(fa[k] - fb[k]).mean():.3f} points")

if len(sys.argv) > 4:
    import pandas as pd
    oa = pd.read_parquet(sys.argv[3], columns=["g"])["g"].values
    ob = pd.read_parquet(sys.argv[4], columns=["g"])["g"].values
    dd = np.abs(oa - ob) * 100
    print(f"== reversal values g on the 2026 called pitches ({len(oa):,} rows): correlation {np.corrcoef(oa, ob)[0, 1]:.4f}; "
          f"absolute difference mean {dd.mean():.3f}, median {np.median(dd):.3f}, 95th percentile {np.percentile(dd, 95):.3f} points; "
          f"mean g shipped {100 * oa.mean():.3f}, rebuilt {100 * ob.mean():.3f}")
