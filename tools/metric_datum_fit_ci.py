#!/usr/bin/env python3
"""metric_datum_fit_ci.py -- how well the two-slope fit of strength against distance is determined.

The article's Section 6.1 fits signal strength against distance with two slopes that meet at a
break distance (tools/metric_datum.py, fit_two_slope). This script repeats that fit on resampled
data and reports 95 % intervals for the break distance and the two slopes.

The pairs come from three captures (two placements of the graduated line, and the anchor rig).
Two resamplings, each done within each capture:

  pairs   pairs are drawn with replacement
  orbs    orbs are drawn with replacement, and a pair is weighted by the product of the number of
          times each of its two orbs was drawn. Pairs that share an orb are not independent, so
          this interval is the wider and the more cautious of the two.

The break distance is searched from 0.10 to 3.00 m in steps of 0.02 m, wider than the 0.20 to
1.20 m of the article's fit, so that no interval stops at the edge of the search. The fit on
the measured pairs is the same on both ranges.

    python3 tools/metric_datum_fit_ci.py     # writes data/calibration-2026/METRIC_DATUM/fit_ci.json
"""
import json, os, statistics as st, sys
from collections import defaultdict
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from metric_datum_lib import D, symmetrise, distances
from metric_datum_rigs import rigs

OUT = os.path.join(D, "METRIC_DATUM")
MAXF = 300                      # frames per rig, as in metric_datum.py
UNITS_PER_DB = 2.55             # firmware 3.24: strength = 2.55 * (RSSI + 100)
N_RESAMPLES, SEED = 2000, 0
GRID_ARTICLE = np.arange(0.20, 1.2001, 0.02)
GRID_WIDE = np.arange(0.10, 3.0001, 0.02)


def captures():
    """[(number of orbs, array of (orb i, orb j, distance m, median strength))], one per capture."""
    caps = []
    for r in rigs():
        if not (r["positions"] == "taped per orb" and r["g"] == UNITS_PER_DB): continue
        _, frames = r["loader"](r["cap"])
        frames = [f for f in frames if set(f["orbs"]) == set(r["pos"])]
        frames = frames[::max(1, len(frames) // MAXF)][:MAXF]
        dist = distances(r["pos"]); acc = defaultdict(list)
        for f in frames:
            for p, c in symmetrise(f["orbs"], f["directed"], k=10).items(): acc[p].append(c)
        ix = {o: i for i, o in enumerate(sorted(r["pos"]))}
        # the same rounding as metric_datum.py, and pairs seen on more than half the frames
        rows = [(ix[p[0]], ix[p[1]], round(dist[p], 4), round(st.median(acc[p]), 1))
                for p in sorted(dist) if p in acc and round(len(acc[p]) / len(frames), 2) > 0.5]
        caps.append((r["key"], len(ix), np.array(rows)))
    return caps


def fit(d, s, w, grid):
    """Weighted least squares over a grid of break distances.
    Returns break (m), slope below and beyond (dB per decade), scatter (dB)."""
    best = None; L = np.log10(d)
    for db in grid:
        x = -(L - np.log10(db))
        X = np.column_stack([np.ones_like(x), np.where(d < db, x, 0.0), np.where(d >= db, x, 0.0)])
        A = X.T @ (X * w[:, None])
        if abs(np.linalg.det(A)) < 1e-9: continue
        sol = np.linalg.solve(A, (X * w[:, None]).T @ s)
        sse = float(w @ (s - X @ sol) ** 2)
        if best is None or sse < best[0]: best = (sse, db, sol)
    sse, db, sol = best
    return float(db), sol[1] / UNITS_PER_DB, sol[2] / UNITS_PER_DB, (sse / w.sum()) ** 0.5 / UNITS_PER_DB


def bootstrap(caps, mode, grid, rng):
    d = np.concatenate([c[2][:, 2] for c in caps]); s = np.concatenate([c[2][:, 3] for c in caps])
    out = []
    for _ in range(N_RESAMPLES):
        W = []
        for _, n, rows in caps:
            if mode == "pairs":
                W.append(np.bincount(rng.integers(0, len(rows), len(rows)), minlength=len(rows)).astype(float))
            else:
                c = np.bincount(rng.integers(0, n, n), minlength=n)
                W.append((c[rows[:, 0].astype(int)] * c[rows[:, 1].astype(int)]).astype(float))
        w = np.concatenate(W); k = w > 0
        out.append(fit(d[k], s[k], w[k], grid)[:3])
    lo, hi = np.percentile(np.array(out), [2.5, 97.5], axis=0)
    return {name: [round(float(lo[i]), 2), round(float(hi[i]), 2)]
            for i, name in enumerate(("break_m", "slope_below_db_per_decade", "slope_beyond_db_per_decade"))}


def main():
    caps = captures()
    d = np.concatenate([c[2][:, 2] for c in caps]); s = np.concatenate([c[2][:, 3] for c in caps]); one = np.ones(len(d))
    res = {"captures": {c[0]: {"orbs": c[1], "pairs": len(c[2])} for c in caps}, "n_pairs": len(d),
           "resamples": N_RESAMPLES, "seed": SEED, "interval": "2.5th to 97.5th percentile", "fit": {}, "intervals": {}}
    for gname, grid in (("article_range_0.20_1.20_m", GRID_ARTICLE), ("wide_range_0.10_3.00_m", GRID_WIDE)):
        db, bn, bf, rms = fit(d, s, one, grid)
        res["fit"][gname] = {"break_m": round(db, 2), "slope_below_db_per_decade": round(bn, 2),
                             "slope_beyond_db_per_decade": round(bf, 2), "scatter_db": round(rms, 2),
                             "pairs_below_break": int((d < db).sum())}
    for mode in ("pairs", "orbs"):
        res["intervals"][mode] = bootstrap(caps, mode, GRID_WIDE, np.random.default_rng(SEED))
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "fit_ci.json"), "w") as f: json.dump(res, f, indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
