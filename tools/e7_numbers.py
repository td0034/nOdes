#!/usr/bin/env python3
"""
e7_numbers.py: the numbers of the anchored-localisation section of the
supplementary material, computed from the released captures.

Inputs (all under data/calibration-2026 in the public release):
  E7_runs/E7_summary.json                     written by e7_localisation.py analyse
  E7_runs/raw/e7_20260925-121453_n10_arena_all13.jsonl.gz    arena, firmware 3.24
  E7_runs/raw/e7_20260825-160320_triangle_r1.jsonl.gz        office, firmware 3.23
  E7_runs/walks/walk_20260825-1616_0718a0_prox.csv.gz        office, one carried orb

Prints every number and writes E7_runs/E7_numbers.json.
"""
import gzip, json, math, os, itertools, collections
from metric_datum_lib import D

ARENA = "e7_20260925-121453_n10_arena_all13.jsonl.gz"
OFFICE = "e7_20260825-160320_triangle_r1.jsonl.gz"
WALK = "walk_20260825-1616_0718a0_prox.csv.gz"
WALKED = "L R B L B R L R B L B R L".split()   # the route walked, from the session notes
AT_STATION = 180                               # strength above which the orb is at a station


def spearman(x, y):
    def rank(v):
        o = sorted(range(len(v)), key=lambda i: v[i]); r = [0.0] * len(v); i = 0
        while i < len(o):
            j = i
            while j + 1 < len(o) and v[o[j + 1]] == v[o[i]]: j += 1
            for k in range(i, j + 1): r[o[k]] = (i + j) / 2 + 1
            i = j + 1
        return r
    rx, ry = rank(x), rank(y); mx, my = sum(rx) / len(rx), sum(ry) / len(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    return num / math.sqrt(sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry))


def pairs(run):
    """Mean strength of every pair of orbs at a measured position, both directions pooled."""
    pos, acc = {}, collections.defaultdict(list)
    for line in gzip.open(os.path.join(D, "E7_runs", "raw", run), "rt"):
        r = json.loads(line)
        if r.get("type") == "e7_header":
            for a in r["anchors"]: pos[a["serial"]] = a["xy"]
            for s, p in r["placements"].items(): pos[s] = p["xy"]
        elif r.get("type") == "snap":
            s2s = r["slot_to_serial"]
            for i, row in r["proximity_matrix"].items():
                for j, v in row.items():
                    a, b = s2s.get(i), s2s.get(j)
                    if a in pos and b in pos and a != b and v > 0: acc[tuple(sorted((a, b)))].append(v)
    out = []
    for (a, b), v in sorted(acc.items()):
        out.append((math.dist(pos[a], pos[b]), sum(v) / len(v)))
    return len(pos), out


def pair_stats(run):
    n, p = pairs(run); d = [x[0] for x in p]; w = [x[1] for x in p]
    return dict(orbs=n, pairs=len(p), distance_m=[round(min(d), 2), round(max(d), 2)],
                strength=[round(min(w)), round(max(w))], spearman=round(spearman(d, w), 2))


def localisation():
    s = json.load(open(os.path.join(D, "E7_runs", "E7_summary.json")))
    run = [r for r in s["runs"] if r["run"] == ARENA][0]
    w = run["estimators"]["wcl"]; per = w["per_orb"]
    truth_r = {k: math.hypot(*v["truth"]) for k, v in per.items()}
    est_r = {k: math.hypot(*v["est"]) for k, v in per.items()}
    rings = collections.defaultdict(list)
    for k in per:
        if truth_r[k] > 0: rings[round(truth_r[k], 2)].append(k)
    comp = {str(r): round(r / (sum(est_r[k] for k in ks) / len(ks)), 1) for r, ks in sorted(rings.items())}
    outer = max(rings)
    bearing = {}
    for k in rings[outer]:
        a = math.degrees(math.atan2(per[k]["truth"][1], per[k]["truth"][0]) - math.atan2(per[k]["est"][1], per[k]["est"][0]))
        bearing[per[k]["point"]] = round(abs((a + 180) % 360 - 180))
    return dict(weighted_centroid=w["stats"], multidimensional_scaling_median_m=run["estimators"]["amds"]["stats"]["median_m"],
                always_guess_centroid_mean_m=round(sum(truth_r.values()) / len(truth_r), 2),
                range_compression_by_ring_radius_m=comp, largest_estimate_radius_m=round(max(est_r.values()), 2),
                outer_ring_bearing_error_deg=bearing)


def walk():
    names = {"006dc4": "L", "0069a4": "R", "006740": "B"}
    rows = collections.defaultdict(dict)
    for line in gzip.open(os.path.join(D, "E7_runs", "walks", WALK), "rt"):
        p = line.strip().split(",")
        if len(p) >= 4 and p[1] in names:
            try: rows[float(p[0])][names[p[1]]] = float(p[3])
            except ValueError: pass
    visits = []
    for t in sorted(rows):
        r = rows[t]
        if len(r) < 3: continue
        k = max(r, key=r.get)
        if r[k] >= AT_STATION and (not visits or visits[-1] != k): visits.append(k)
    return dict(walked=WALKED, strongest_anchor_at_each_visit=visits,
                correct=sum(a == b for a, b in zip(WALKED, visits)) if len(visits) == len(WALKED) else None,
                of=len(WALKED))


def main():
    out = dict(arena_localisation=localisation(), arena_pairs=pair_stats(ARENA),
               office_pairs_25_august=pair_stats(OFFICE), office_walk_25_august=walk())
    print(json.dumps(out, indent=1))
    json.dump(out, open(os.path.join(D, "E7_runs", "E7_numbers.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
