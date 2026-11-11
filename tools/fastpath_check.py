#!/usr/bin/env python3
"""Check from recorded data that the server's motion fast-path was not acting.

The fast-path (GLOBAL,fast_path_enable in server/prompt_settings.csv) gives an
orb whose accelerometer deviates more than 0.10 g from its ~1 s baseline a label
debounce of 150 ms instead of 400 ms, and a link hold of 0.4 s instead of 6 s,
for the next 1.2 s. The setting in force at run time was never logged, so this
script tests the recordings instead.

  labels <per-orb log .csv[.gz]> [--write <intervals .csv>]
      Columns t,serial,cluster,ax,ay,az (10 Hz). Measures the time between
      successive label changes of the same orb. With the fast-path off no two
      are closer than 400 ms. With it on, a moving orb can change again after
      150 ms, which a 10 Hz log shows as intervals of 0.2 and 0.3 s.

  intervals <intervals .csv>
      The same summary from the list of intervals that "labels ... --write"
      saves. That list has no orb identity and no accelerometer reading; it is
      the released form of the per-orb log, which is not released.

  rest <directory of e7_*.jsonl.gz>
      Captures of orbs at rest that recorded the accelerometers. Reports the
      largest deviation from the baseline, to compare with the 0.10 g trigger.

Results on the archived data (2026-11-11):
  labels <the per-orb log of 22 July 2026: 24 orbs, 125 min; not released>
      2965 label changes; 2817 successive pairs on one orb, 2291 of them with
      the orb in motion; shortest interval 0.400 s; none at 0.1, 0.2 or 0.3 s.
      Saved as data/deployment-20260722/label_change_intervals.csv.
  rest "data/calibration-2026/E7_runs/raw"
      seven of eight captures: largest deviation 0.018 g (44,030 samples);
      e7_20260925-120841 (repeated after the anchor mounts were adjusted):
      10 of 5,990 samples over 0.10 g.
"""
import collections
import csv
import glob
import gzip
import json
import os
import sys

import numpy as np

TRIGGER_G = 0.10      # fast_move_g
WINDOW_S = 1.2        # fast_window_ms
BASELINE = 0.1        # per-sample EMA weight at 10 Hz, about a 1 s baseline


def _open(path):
    return gzip.open(path, "rt") if path.endswith(".gz") else open(path)


def deviation(a, t=None):
    """Deviation of each accelerometer sample from a running baseline, in g.
    The baseline starts again after a gap of more than 1 s in the times t."""
    base = a[0].copy()
    dev = np.zeros(len(a))
    for i in range(1, len(a)):
        if t is not None and t[i] - t[i - 1] > 1.0:
            base = a[i].copy()
        d = a[i] - base
        dev[i] = np.linalg.norm(d)
        base += BASELINE * d
    return dev


def summarise(g, gm):
    edges = [0, 0.15, 0.25, 0.35, 0.45, 0.55, 0.75, 1.0, 2.0, 1e9]
    for name, x in (("all pairs", g), ("orb in motion", gm)):
        h = " ".join(f"{lo:.2f}-{min(hi, 99):.2f}:{int(((x >= lo) & (x < hi)).sum())}" for lo, hi in zip(edges, edges[1:]))
        print(f"{name}: {len(x)} pairs, shortest {x.min():.3f} s | {h}")


def intervals(path):
    with _open(path) as fh:
        rows = [(float(r["interval_s"]), int(r["orb_in_motion"])) for r in csv.DictReader(fh)]
    g = np.array([r[0] for r in rows])
    summarise(g, g[np.array([r[1] for r in rows]) == 1])


def labels(path, write=None):
    rows = collections.defaultdict(list)
    with _open(path) as fh:
        for r in csv.DictReader(fh):
            rows[r["serial"]].append((float(r["t"]), int(r["cluster"]), float(r["ax"]), float(r["ay"]), float(r["az"])))
    gaps, flags, changes, steps = [], [], 0, []
    for L in rows.values():
        L.sort()
        t = np.array([x[0] for x in L])
        c = np.array([x[1] for x in L])
        dev = deviation(np.array([x[2:] for x in L]), t)
        steps.extend(np.diff(t))
        last = None
        for i in range(1, len(L)):
            if t[i] - t[i - 1] > 0.25:        # a gap in the log: start again
                last = None
                continue
            if c[i] != c[i - 1] and c[i] >= 0 and c[i - 1] >= 0:
                changes += 1
                moving = dev[max(0, i - int(WINDOW_S * 10)):i + 1].max() > TRIGGER_G
                if last is not None:
                    gaps.append(t[i] - last)
                    flags.append(moving)
                last = t[i]
    g = np.array(gaps)
    gm = g[np.array(flags, bool)]
    print(f"{len(rows)} orbs, median sample interval {np.median(steps):.3f} s")
    print(f"{changes} label changes; {len(g)} successive pairs on one orb; {len(gm)} with the orb in motion")
    summarise(g, gm)
    if write:
        with open(write, "w") as fh:
            fh.write("interval_s,orb_in_motion\n")
            for x, m in sorted(zip(gaps, flags)):
                fh.write(f"{x:.3f},{int(m)}\n")
        print("wrote", write)


def rest(directory):
    for f in sorted(glob.glob(os.path.join(directory, "e7_*.jsonl.gz"))):
        per = collections.defaultdict(list)
        with gzip.open(f, "rt") as fh:
            for line in fh:
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                for s, o in (d.get("orbs") or {}).items():
                    if "accel_x" in o:
                        per[s].append((o["accel_x"], o["accel_y"], o["accel_z"]))
        n = over = 0
        worst = 0.0
        for L in per.values():
            dev = deviation(np.array(L, float))[1:]
            n += len(dev)
            over += int((dev > TRIGGER_G).sum())
            worst = max(worst, float(dev.max()))
        print(f"{os.path.basename(f)}: {len(per)} orbs, {n} samples, largest deviation {worst:.3f} g, over {TRIGGER_G:.2f} g: {over}")


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) == 4 and a[0] == "labels" and a[2] == "--write":
        labels(a[1], a[3])
    elif len(a) == 2 and a[0] in ("labels", "intervals", "rest"):
        {"labels": labels, "intervals": intervals, "rest": rest}[a[0]](a[1])
    else:
        sys.exit(__doc__)
