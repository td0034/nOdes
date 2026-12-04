#!/usr/bin/env python3
"""e6_built_groups.py -- the handover scored against the groups as built.

For each handover capture whose groups are known, the clustering is rebuilt per 0.5 s window
from the orbs' ESP-NOW broadcasts (as tools/e6_handover.py does: gap rule, floor 200) and each
window is scored exactly right or not against the built groups. This is the same measure the
article uses for every other clustering result (frames exactly the built groups), and it
replaces the agreement between consecutive windows (adjusted Rand index) used before v11.

A window in which any orb of the rig was not heard is left out.

    python3 tools/e6_built_groups.py     # writes E6_runs/E6_built_groups.json
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import e6_handover as E                                     # noqa: E402
from sat_ari_truth import flood                             # noqa: E402
from mutual_knn_eval import adaptive_gap_thr                # noqa: E402

D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "calibration-2026")
DATUM = json.load(open(os.path.join(D, "METRIC_DATUM", "datum.json")))["rigs"]
RUNS = {  # capture: (label, built groups)
    "e6_20260908-130607_c0_to_c3.jsonl.gz":
        ("Office spiral", json.load(open(os.path.join(D, "E1_runs", "E2_ground_truth.json")))),
    "e6_20260925-145309_arena_wide_c0_to_c3.jsonl.gz":
        ("Arena, wide spiral", DATUM["spiral_wide"]["intended"]),
    "e6_20260925-144142_arena_tight_c0_to_c3.jsonl.gz":
        ("Arena, tight spiral", DATUM["spiral_tight"]["intended"]),
}
# The office wide layout (e6_20260908-132425) has no record of its built groups and is not scored.


def exact(lab, truth):
    if any(s not in lab for s in truth):
        return None
    g = {}
    for s in truth:
        g.setdefault(truth[s], set()).add(lab[s])
    if any(len(v) > 1 for v in g.values()):
        return False
    v = [next(iter(x)) for x in g.values()]
    return len(set(v)) == len(v)


def main(floor=200):
    excl = E.anchor_serials()
    out = {}
    for f, (label, truth) in RUNS.items():
        _, _, frames = E.load(os.path.join(E.RUNS, "raw", f), excl)
        h = max(E.broadcast_gaps(frames), key=lambda g: g["dur_s"])
        res = []
        for t, sers, sym in E.matrices(frames):
            sub = {k: v for k, v in sym.items() if k[0] in truth and k[1] in truth}
            lab = flood([s for s in sers if s in truth], sub, adaptive_gap_thr(sub, floor=floor))
            res.append((t, exact(lab, truth)))
        pre = [e for t, e in res if e is not None and t < h["start"]]
        post = [e for t, e in res if e is not None and t >= h["end"]]
        out[label] = {"capture": f, "orbs": len(truth),
                      "windows_before": len(pre), "exact_pct_before": round(100 * sum(pre) / len(pre), 1),
                      "windows_after": len(post), "exact_pct_after": round(100 * sum(post) / len(post), 1)}
        print(f"{label:>20}: before {out[label]['exact_pct_before']:5.1f}% of {len(pre)} windows,"
              f" after {out[label]['exact_pct_after']:5.1f}% of {len(post)}")
    with open(os.path.join(E.RUNS, "E6_built_groups.json"), "w") as fh:
        json.dump({"floor": floor, "window_s": E.WINDOW_S, "runs": out}, fh, indent=1)


if __name__ == "__main__":
    main()
