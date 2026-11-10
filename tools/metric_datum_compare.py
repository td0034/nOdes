#!/usr/bin/env python3
"""metric_datum_compare.py -- the deployed clusterer against the standard alternatives, all run
on the same captured RSSI and all scored against the same metric datum (the clustering the
algorithm returns from taped distances). Clump rigs only: eight captures.

Each method is run two ways: 'auto' with its own built-in way of choosing its parameter, and
'oracle' with the single best parameter value for that capture (the ceiling for the method).

    python3 tools/metric_datum_compare.py   # writes METRIC_DATUM/compare.json and figs/fig7_compare.png
"""
import json, math, os, statistics as st, sys
from collections import defaultdict, Counter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from metric_datum_lib import D, adaptive_cut, components, symmetrise, cluster, ari, same_partition
from metric_datum_rigs import rigs
from metric_datum import Target, spanning_tree_cut, K_SERVER, FLOOR_DEPLOYED
from mutual_knn_eval import mutual_knn, mknn_select

OUT = os.path.join(D, "METRIC_DATUM"); FIG = os.path.join(OUT, "figs")
NF = 150                                                   # frames per capture


# ---------------------------------------------------------------- agglomerative linkage on similarity
def linkage_merges(orbs, w, kind):
    """Agglomerate on similarity (bigger = closer). Returns the merge heights in order and the
    partition after each merge. Missing pairs count as similarity 0."""
    S = {a: {b: w.get((a, b) if a < b else (b, a), 0.0) for b in orbs if b != a} for a in orbs}
    clusters = {i: [s] for i, s in enumerate(orbs)}
    def link(A, B):
        v = [S[a][b] for a in clusters[A] for b in clusters[B]]
        return max(v) if kind == "single" else min(v) if kind == "complete" else sum(v) / len(v)
    heights, parts = [], []
    while len(clusters) > 1:
        ids = list(clusters)
        (A, B), h = max((((A, B), link(A, B)) for i, A in enumerate(ids) for B in ids[i + 1:]), key=lambda x: x[1])
        clusters[A] = clusters[A] + clusters.pop(B); heights.append(h)
        parts.append({s: c for c, mem in clusters.items() for s in mem})
    return heights, parts


def linkage_auto(orbs, w, kind, margin=0):
    """Cut the dendrogram at its largest drop in merge height."""
    heights, parts = linkage_merges(orbs, w, kind)
    if len(heights) < 2: return {s: i for i, s in enumerate(orbs)}
    drops = [heights[i] - heights[i + 1] for i in range(len(heights) - 1)]
    i = max(range(len(drops)), key=lambda i: drops[i])
    if drops[i] <= margin: return parts[-1]
    return parts[i]                                         # keep merges up to and including i


def linkage_at(orbs, w, kind, T):
    heights, parts = linkage_merges(orbs, w, kind)
    lab = {s: i for i, s in enumerate(orbs)}
    for h, p in zip(heights, parts):
        if h >= T: lab = p
        else: break
    return lab


# ---------------------------------------------------------------- DBSCAN on similarity
def dbscan(orbs, w, T, min_pts):
    nb = {a: [b for b in orbs if b != a and w.get((a, b) if a < b else (b, a), 0.0) >= T] for a in orbs}
    core = {a for a in orbs if len(nb[a]) + 1 >= min_pts}
    lab, cid = {}, 0
    for s in orbs:
        if s in lab or s not in core: continue
        stack = [s]
        while stack:
            x = stack.pop()
            if x in lab: continue
            lab[x] = cid
            if x in core: stack.extend(y for y in nb[x] if y not in lab)
        cid += 1
    for s in orbs:                                           # noise -> its own singleton
        if s not in lab: lab[s] = cid; cid += 1
    return lab


# ---------------------------------------------------------------- greedy modularity (Clauset-Newman-Moore)
def modularity_greedy(orbs, w):
    n = len(orbs); idx = {s: i for i, s in enumerate(orbs)}
    A = np.zeros((n, n))
    for (a, b), v in w.items(): A[idx[a], idx[b]] = A[idx[b], idx[a]] = v
    m2 = A.sum()
    if m2 == 0: return {s: i for i, s in enumerate(orbs)}
    k = A.sum(1); groups = {i: [i] for i in range(n)}
    def dQ(G1, G2):
        e = A[np.ix_(groups[G1], groups[G2])].sum(); a1 = k[groups[G1]].sum(); a2 = k[groups[G2]].sum()
        return 2 * (e / m2 - a1 * a2 / m2 ** 2)
    while len(groups) > 1:
        ids = list(groups)
        (G1, G2), best = max((((G1, G2), dQ(G1, G2)) for i, G1 in enumerate(ids) for G2 in ids[i + 1:]), key=lambda x: x[1])
        if best <= 0: break
        groups[G1] = groups[G1] + groups.pop(G2)
    return {orbs[i]: c for c, mem in groups.items() for i in mem}


# ---------------------------------------------------------------- spectral clustering with the eigengap
def kmeans(X, k, seed=0, restarts=10):
    rng = np.random.default_rng(seed); best = None
    for _ in range(restarts):
        C = X[rng.choice(len(X), k, replace=False)]
        for _ in range(50):
            lab = np.argmin(((X[:, None, :] - C[None, :, :]) ** 2).sum(2), 1)
            C2 = np.array([X[lab == j].mean(0) if (lab == j).any() else C[j] for j in range(k)])
            if np.allclose(C2, C): break
            C = C2
        inertia = ((X - C[lab]) ** 2).sum()
        if best is None or inertia < best[0]: best = (inertia, lab)
    return best[1]


def spectral(orbs, w, k=None, kmax=10):
    n = len(orbs); idx = {s: i for i, s in enumerate(orbs)}
    A = np.zeros((n, n))
    for (a, b), v in w.items(): A[idx[a], idx[b]] = A[idx[b], idx[a]] = v
    d = A.sum(1); d[d == 0] = 1
    L = np.eye(n) - A / np.sqrt(np.outer(d, d))
    vals, vecs = np.linalg.eigh(L)
    if k is None:
        gaps = np.diff(vals[:kmax + 1]); k = int(np.argmax(gaps)) + 1
    U = vecs[:, :k]; U = U / np.maximum(np.linalg.norm(U, axis=1, keepdims=True), 1e-12)
    lab = kmeans(U, k)
    return {s: int(lab[idx[s]]) for s in orbs}


# ---------------------------------------------------------------- the comparison
def score(frames, target, fn):
    A, ex, ncl = [], 0, []
    for f in frames:
        lab = fn(f["orbs"], f["w"]); a, _, e = target.score(lab); A.append(a); ex += e; ncl.append(len(set(lab.values())))
    return {"ari": round(st.mean(A), 3), "exact_pct": round(100 * ex / len(frames), 1), "clusters": round(st.mean(ncl), 2)}


def oracle(frames, target, fn_of_T, Ts):
    best = max(((score(frames, target, lambda o, w, T=T: fn_of_T(o, w, T)), T) for T in Ts), key=lambda x: (x[0]["exact_pct"], x[0]["ari"]))
    return dict(best[0], param=best[1])


def main():
    res = {"methods": {}, "order": []}
    R = [r for r in rigs() if r["family"] == "clumps"]
    for r in R:
        _, frames = r["loader"](r["cap"]); frames = [f for f in frames if set(f["orbs"]) == set(r["pos"])]
        step = max(1, len(frames) // NF); fr = frames[::step][:NF]
        gain3 = None if r["g"] == 3.0 else (r["g"], 3.0)
        for f in fr: f["w"] = symmetrise(f["orbs"], f["directed"], k=K_SERVER, gain=gain3)
        tg = Target(r); K = len(set(tg.intended.values()))
        M = {}
        Ts = list(range(150, 256, 2))
        M["Deployed: threshold graph, upper-half gap rule, floor 220 (server)"] = {"auto": score(fr, tg, lambda o, w: cluster(o, w, floor=FLOOR_DEPLOYED)[0])}
        M["Deployed: threshold graph, upper-half gap rule, no floor (orb)"] = {"auto": score(fr, tg, lambda o, w: cluster(o, w, floor=0)[0])}
        M["Fixed threshold graph (badge-style)"] = {"oracle": oracle(fr, tg, lambda o, w, T: components(o, w, T), Ts)}
        M["Single linkage, largest drop in dendrogram"] = {"auto": score(fr, tg, lambda o, w: linkage_auto(o, w, "single")),
                                                          "oracle": oracle(fr, tg, lambda o, w, T: linkage_at(o, w, "single", T), Ts)}
        M["Complete linkage, largest drop in dendrogram"] = {"auto": score(fr, tg, lambda o, w: linkage_auto(o, w, "complete")),
                                                            "oracle": oracle(fr, tg, lambda o, w, T: linkage_at(o, w, "complete", T), Ts)}
        M["Average linkage, largest drop in dendrogram"] = {"auto": score(fr, tg, lambda o, w: linkage_auto(o, w, "average")),
                                                           "oracle": oracle(fr, tg, lambda o, w, T: linkage_at(o, w, "average", T), Ts)}
        M["DBSCAN, minPts 2 (eps = 220)"] = {"auto": score(fr, tg, lambda o, w: dbscan(o, w, 220, 2)), "oracle": oracle(fr, tg, lambda o, w, T: dbscan(o, w, T, 2), Ts)}
        M["DBSCAN, minPts 3 (eps = 220)"] = {"auto": score(fr, tg, lambda o, w: dbscan(o, w, 220, 3)), "oracle": oracle(fr, tg, lambda o, w, T: dbscan(o, w, T, 3), Ts)}
        M["Mutual kNN components, k chosen by modularity"] = {"auto": score(fr, tg, lambda o, w: mknn_select(o, w)),
                                                             "oracle": oracle(fr, tg, lambda o, w, k: mutual_knn(o, w, k), [2, 3, 4, 5, 6, 7, 8])}
        M["Greedy modularity on the weighted graph"] = {"auto": score(fr, tg, lambda o, w: modularity_greedy(o, w))}
        M["Spectral, k by eigengap"] = {"auto": score(fr, tg, lambda o, w: spectral(o, w)), "oracle": dict(score(fr, tg, lambda o, w: spectral(o, w, k=K)), param=K)}
        res["methods"][r["key"]] = M; res["order"].append(r["key"])
        print(f"\n== {r['key']} ({len(fr)} frames, {K} groups)")
        for name, v in M.items():
            print(f"  {name:62} auto {v['auto']['exact_pct'] if 'auto' in v else '   -':>6}  ari {v['auto']['ari'] if 'auto' in v else '-':>5}   oracle {v['oracle']['exact_pct'] if 'oracle' in v else '   -':>6} @ {v['oracle'].get('param') if 'oracle' in v else '-'}")
    json.dump(res, open(os.path.join(OUT, "compare.json"), "w"), indent=1)
    print("wrote compare.json")


if __name__ == "__main__":
    main()
