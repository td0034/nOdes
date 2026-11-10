#!/usr/bin/env python3
"""paper_tables.py -- print the article's Table 3 and Table 4 from the released result files.

Table 3: the eight group captures scored against the reference clustering.
Table 4: clustering methods on the same pair strengths, mean share of frames exactly right
         and the number of captures served (at least 95 % of frames exactly right).

Reads METRIC_DATUM/datum.json (metric_datum.py), compare.json (metric_datum_compare.py) and
method_table.json (method_table.py). Fails if any of them is missing.

    python3 tools/paper_tables.py
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from metric_datum_lib import D

MD = os.path.join(D, "METRIC_DATUM")
CAPS = [("e1_wide_A", "3 m square, A"), ("e1_wide_B", "3 m square, B"), ("e1_wide_C", "3 m square, C"),
        ("spiral_wide", "Wide spiral"), ("e1_near_A", "Close pairs, A"), ("e1_near_B", "Close pairs, B"),
        ("e1_near_C", "Close pairs, C"), ("spiral_tight", "Tight spiral")]
SERVED = 95.0


def table3():
    d = json.load(open(os.path.join(MD, "datum.json")))["rigs"]
    print("Table 3. The eight group captures scored against the reference clustering")
    print(f"{'Capture':<16}{'Sizes':<13}{'Cut m':>6}{'Clus':>5}{'Win %':>6}{'Width':>6}{'Clip %':>7}"
          f"{'Gap':>5}{'Server':>7}{'Live':>5}{'Orb':>5}{'Tree':>5}")
    for k, name in CAPS:
        e = d[k]; w = e["window"]["deployed_gain"]
        print(f"{name:<16}{'/'.join(str(x) for x in e['true_distance']['sizes']):<13}{e['metric_band_m'][1]:>6.2f}"
              f"{e['true_distance']['clusters']:>5}{w['frames_with_window_pct']:>6.0f}{w['width']:>6.0f}"
              f"{e['clipped_within_pct']:>7.0f}{e['no_floor']['exact_pct']:>5.0f}{e['deployed']['exact_pct']:>7.0f}"
              f"{e['live_labels']['exact_pct']:>5.0f}{e['orb_standalone']['exact_pct']:>5.0f}"
              f"{e['tree_selector']['exact_pct']:>5.0f}")


def table4():
    c = json.load(open(os.path.join(MD, "compare.json")))["methods"]
    m = json.load(open(os.path.join(MD, "method_table.json")))
    d = json.load(open(os.path.join(MD, "datum.json")))["rigs"]
    caps = [k for k, _ in CAPS]
    cmp_ = lambda name, which: [c[k][name][which]["exact_pct"] for k in caps] if which in c[caps[0]][name] else None
    fixed = lambda t: [m["fixed"][k][str(t)] for k in caps]
    best_fixed = [max(m["fixed"][k].values()) for k in caps]
    t_mean = max(m["fixed"][caps[0]], key=lambda t: sum(m["fixed"][k][t] for k in caps))
    rows = [("Fixed cut of 220, the deployed floor", fixed(220), best_fixed),
            (f"Fixed cut of {t_mean}, the highest mean", fixed(t_mean), None)]
    for label, name in [
            ("Gap rule, floor 220, cut smoothing (server, offline)", "Deployed: threshold graph, upper-half gap rule, floor 220 (server)"),
            ("Gap rule alone, no floor, ten neighbours", "Deployed: threshold graph, upper-half gap rule, no floor (orb)")]:
        rows.append((label, cmp_(name, "auto"), None))
    rows.append(("Tree selector, no floor", [d[k]["tree_selector"]["exact_pct"] for k in caps], None))
    for label, name, oracle in [
            ("Single linkage, largest drop in dendrogram", "Single linkage, largest drop in dendrogram", True),
            ("DBSCAN, minPts 2", "DBSCAN, minPts 2 (eps = 220)", True),
            ("Complete linkage, largest drop", "Complete linkage, largest drop in dendrogram", True),
            ("Average linkage, largest drop", "Average linkage, largest drop in dendrogram", True),
            ("DBSCAN, minPts 3", "DBSCAN, minPts 3 (eps = 220)", True),
            ("Mutual kNN components, k by modularity", "Mutual kNN components, k chosen by modularity", True),
            ("Greedy modularity", "Greedy modularity on the weighted graph", False),
            ("Spectral, k by eigengap", "Spectral, k by eigengap", True)]:
        rows.append((label, cmp_(name, "auto"), cmp_(name, "oracle") if oracle else None))
    rows.append(("k-means on a 2-D embedding, k by silhouette", [m["kmeans"][k]["auto"]["exact_pct"] for k in caps],
                 [m["kmeans"][k]["oracle"]["exact_pct"] for k in caps]))
    cell = lambda v: "    --   --" if v is None else f"{sum(v) / len(v):>6.0f}{sum(x >= SERVED for x in v):>5}"
    print("\nTable 4. Clustering methods on the same pair strengths of the eight group captures")
    print(f"{'Method':<54}{'own choice':>11}{'best value':>11}")
    print(f"{'':<54}{'mean %':>6}{'of 8':>5}{'mean %':>6}{'of 8':>5}")
    for label, own, best in rows:
        print(f"{label:<54}{cell(own)}{cell(best)}")


if __name__ == "__main__":
    table3(); table4()
