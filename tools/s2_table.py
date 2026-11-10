#!/usr/bin/env python3
"""s2_table.py -- the per-capture table of supplementary Section 2: the share of frames exactly
right for each clustering method on each of the eight group captures.

Reads METRIC_DATUM/compare.json, method_table.json and datum.json (written by
metric_datum_compare.py, method_table.py and metric_datum.py) and prints the table as LaTeX.

    python3 tools/s2_table.py
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from metric_datum_lib import D


def s2_table():
    """Share of frames exactly right for each method on each of the eight group captures."""
    c = json.load(open(os.path.join(D, "METRIC_DATUM", "compare.json")))["methods"]
    m = json.load(open(os.path.join(D, "METRIC_DATUM", "method_table.json")))
    d = json.load(open(os.path.join(D, "METRIC_DATUM", "datum.json")))["rigs"]
    caps = ["e1_near_A", "e1_near_B", "e1_near_C", "e1_wide_A", "e1_wide_B", "e1_wide_C", "spiral_tight", "spiral_wide"]
    auto = lambda name: [c[k][name]["auto"]["exact_pct"] for k in caps]
    rows = [
        ("Fixed cut of 220", [m["fixed"][k]["220"] for k in caps]),
        ("Gap rule, floor 220, cut smoothing (the server, offline)", auto("Deployed: threshold graph, upper-half gap rule, floor 220 (server)")),
        ("Gap rule alone, no floor, ten neighbours", auto("Deployed: threshold graph, upper-half gap rule, no floor (orb)")),
        ("Tree selector, no floor", [d[k]["tree_selector"]["exact_pct"] for k in caps]),
        ("Single linkage, largest drop in dendrogram", auto("Single linkage, largest drop in dendrogram")),
        ("DBSCAN, minPts 2", auto("DBSCAN, minPts 2 (eps = 220)")),
        ("Complete linkage, largest drop", auto("Complete linkage, largest drop in dendrogram")),
        ("Average linkage, largest drop", auto("Average linkage, largest drop in dendrogram")),
        ("DBSCAN, minPts 3", auto("DBSCAN, minPts 3 (eps = 220)")),
        ("Mutual $k$NN components, $k$ by modularity", auto("Mutual kNN components, k chosen by modularity")),
        ("Greedy modularity", auto("Greedy modularity on the weighted graph")),
        ("Spectral, $k$ by eigengap", auto("Spectral, k by eigengap")),
        ("$k$-means on a 2-D embedding, $k$ by silhouette", [m["kmeans"][k]["auto"]["exact_pct"] for k in caps]),
    ]
    out = [r"\begin{table}[H]\centering\footnotesize",
           r"\caption{Share of frames exactly right (\%) for each method on each of the eight group captures, with the method's own choice of parameter. The methods were run on the same pair strengths and scored against the reference clustering. ``Served'' is the number of captures with at least 95\,\% of frames exactly right. Main-text Table~4 gives the means and the results with the best parameter value for each capture.}\label{tab:s2}",
           r"\setlength{\tabcolsep}{3.5pt}",
           r"\begin{tabular}{@{}L{0.33\linewidth}rrrrrrrrrr@{}}",
           r"\toprule & \multicolumn{3}{c}{Close pairs} & \multicolumn{3}{c}{3\,m square} & Tight & Wide & & \\",
           r"\cmidrule(lr){2-4}\cmidrule(lr){5-7}",
           r"Method & A & B & C & A & B & C & spiral & spiral & Mean & Served \\ \midrule"]
    for i, (name, v) in enumerate(rows):
        if i == 4: out.append(r"\midrule")
        out.append(name + " & " + " & ".join(f"{x:.0f}" for x in v) + f" & {sum(v)/8:.0f} & {sum(x >= 95 for x in v)}" + r" \\")
    out.append(r"\bottomrule\end{tabular}\end{table}")
    return "\n".join(out)


if __name__ == "__main__":
    print(s2_table())
