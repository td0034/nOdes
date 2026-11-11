#!/usr/bin/env python3
"""orb_sim_gain.py -- the simulated copy of the tight spiral at six values of the gain.
Seven groups of touching orbs (0.07 m) on the spiral with 0.60 m between groups, held still, at the
fitted noise. Three seeds x 120 frames per gain. For each gain: the mean window width, the share of
frames with a window, and the share of frames on which the gap rule, the server (cut smoothing and
floor), the orb (six neighbours, no floor) and the tree selector were exactly right. The gain of 2.55
is run a second time with the server's floor lowered from 220 to 187, which is the same signal level
at that gain (220 x 2.55 / 3).

    python3 tools/orb_sim_gain.py     # writes METRIC_DATUM/sim_gain.json
"""
import json, math, os, statistics as st, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from metric_datum_lib import D, adaptive_cut, components, symmetrise, same_partition, spiral_centres
from metric_datum import spanning_tree_cut
from orb_sim import Radio, directed_reports, window

OUT = os.path.join(D, "METRIC_DATUM")
GAINS = [2.55, 2.8, 3.0, 3.2, 3.5, 4.0]
FRAMES, SEEDS, DT, S_W = 120, 3, 0.2, 0.07


def rig(centres_by_size, s_w=S_W):
    """One ring of touching orbs per group, the largest group first."""
    pos, truth = {}, {}
    for gi, (n, (cx, cy)) in enumerate(sorted(centres_by_size.items(), reverse=True)):
        r = 0.0 if n == 1 else (s_w / 2) / math.sin(math.pi / n) * 1.02
        for i in range(n):
            s = f"g{gi}_{i}"; a = 2 * math.pi * i / n + math.pi / 2
            pos[s] = (cx + r * math.cos(a), cy + r * math.sin(a)); truth[s] = gi
    return pos, truth


def static(pos, truth, g=3.0, k=10, floor=220):
    names = sorted(pos); n = len(names); x = np.array([pos[s] for s in names])
    dist = np.sqrt(((x[:, None, :] - x[None, :, :]) ** 2).sum(2))
    tr = {s: truth[s] for s in names}; W, G, Sv, Ob, Tr, tot = [], 0, 0, 0, 0, 0
    for seed in range(SEEDS):
        rng = np.random.default_rng(900 + seed); radio = Radio(n, rng, scale=1.0, g=g); ema = None
        for _ in range(FRAMES):
            radio.step(DT); S = radio.strengths(dist)
            _, d = directed_reports(S, k, names); close = symmetrise(names, d, k=k)
            gap = adaptive_cut(close.values()); ema = gap if ema is None else 0.9 * ema + 0.1 * gap
            lo, hi = window(names, close, tr); W.append(hi - lo); tot += 1
            G += same_partition(components(names, close, gap), tr)
            Sv += same_partition(components(names, close, max(ema, floor)), tr)
            Tr += same_partition(components(names, close, spanning_tree_cut(names, close)), tr)
            _, d6 = directed_reports(S, 6, names); c6 = symmetrise(names, d6, k=6)
            Ob += same_partition(components(names, c6, adaptive_cut(c6.values())), tr)
    return {"window": round(st.mean(W), 1), "window_pct": round(100 * sum(w > 0 for w in W) / tot, 1), "gap": round(100 * G / tot, 1),
            "server": round(100 * Sv / tot, 1), "orb": round(100 * Ob / tot, 1), "tree": round(100 * Tr / tot, 1)}


def main():
    pos, truth = rig(spiral_centres(0.60))
    out = {"rig": "tight spiral, simulated copy: 0.60 m between groups, orbs touching", "orbs": len(pos), "frames": FRAMES, "seeds": SEEDS,
           "floor": 220, "gain": {f"{g:g}": static(pos, truth, g=g) for g in GAINS},
           "gain_2.55_floor_187": static(pos, truth, g=2.55, floor=187)}
    json.dump(out, open(os.path.join(OUT, "sim_gain.json"), "w"), indent=1)
    print(f"{'gain':>6} {'window':>7} {'gap rule':>9} {'server':>7} {'orb':>6} {'tree':>6}")
    for g, r in out["gain"].items(): print(f"{g:>6} {r['window']:>7} {r['gap']:>9} {r['server']:>7} {r['orb']:>6} {r['tree']:>6}")
    r = out["gain_2.55_floor_187"]; print(f"  2.55 with the floor at 187: server {r['server']} % of frames exactly right")


if __name__ == "__main__":
    main()
