#!/usr/bin/env python3
"""method_table.py -- the two comparisons the group asked for (2 November 2026):

  1. SIMPLE THRESHOLDING with ONE number for the whole fleet, against the deployed clusterer that
     chooses its cut every frame. metric_datum_compare.py scored the fixed threshold only with the
     best value per capture; here every capture is scored at every threshold, so we can report the
     best single threshold across all eight captures, the deployed floor 220 used as a fixed cut,
     and how many captures each serves.
  2. k-MEANS, which needs the number of clusters in advance and points in a space. The closeness
     values are embedded in 2-D by classical multidimensional scaling and k-means is run with k
     chosen by the silhouette (its own choice) and with the true number of built groups (the
     ceiling it cannot know in deployment).

Everything else (linkages, DBSCAN, mutual kNN, modularity, spectral) is read from compare.json.

    python3 tools/method_table.py     # writes METRIC_DATUM/method_table.json, prints the table
"""
import json, os, statistics as st, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from metric_datum_lib import D, components, symmetrise
from metric_datum_rigs import rigs
from metric_datum import Target, K_SERVER
from metric_datum_compare import score, kmeans

OUT = os.path.join(D, "METRIC_DATUM"); NF = 150
TS = list(range(150, 256))


def mds2(orbs, w):
    """Classical MDS of the closeness values into 2-D. Dissimilarity = 255 - closeness; a pair
    neither orb reported is given the largest dissimilarity seen plus one step."""
    n = len(orbs); idx = {s: i for i, s in enumerate(orbs)}
    Dm = np.full((n, n), np.nan)
    for (a, b), v in w.items(): Dm[idx[a], idx[b]] = Dm[idx[b], idx[a]] = 255.0 - v
    far = np.nanmax(Dm) + 10.0 if np.isfinite(np.nanmax(Dm)) else 255.0
    Dm[np.isnan(Dm)] = far; np.fill_diagonal(Dm, 0.0)
    J = np.eye(n) - np.ones((n, n)) / n
    B = -0.5 * J @ (Dm ** 2) @ J
    vals, vecs = np.linalg.eigh(B); o = np.argsort(vals)[::-1][:2]
    return vecs[:, o] * np.sqrt(np.maximum(vals[o], 0))


def silhouette(X, lab):
    n = len(X); Dm = np.sqrt(((X[:, None, :] - X[None, :, :]) ** 2).sum(2)); s = []
    for i in range(n):
        own = lab == lab[i]
        if own.sum() == 1: s.append(0.0); continue
        a = Dm[i, own].sum() / (own.sum() - 1)
        b = min(Dm[i, lab == c].mean() for c in set(lab) if c != lab[i])
        s.append((b - a) / max(a, b))
    return float(np.mean(s))


def kmeans_labels(orbs, w, k=None, kmax=8):
    X = mds2(orbs, w)
    if k is None:
        k = max(range(2, min(kmax, len(orbs) - 1) + 1), key=lambda kk: silhouette(X, kmeans(X, kk)))
    lab = kmeans(X, k)
    return {s: int(lab[i]) for i, s in enumerate(orbs)}


def main():
    C = json.load(open(os.path.join(OUT, "compare.json")))
    R = [r for r in rigs() if r["family"] == "clumps"]
    out = {"order": [], "fixed": {}, "kmeans": {}, "K": {}}
    for r in R:
        _, frames = r["loader"](r["cap"]); frames = [f for f in frames if set(f["orbs"]) == set(r["pos"])]
        step = max(1, len(frames) // NF); fr = frames[::step][:NF]
        gain3 = None if r["g"] == 3.0 else (r["g"], 3.0)
        for f in fr: f["w"] = symmetrise(f["orbs"], f["directed"], k=K_SERVER, gain=gain3)
        tg = Target(r); K = len(set(tg.intended.values())); out["K"][r["key"]] = K
        curve = {T: score(fr, tg, lambda o, w, T=T: components(o, w, T))["exact_pct"] for T in TS}
        out["fixed"][r["key"]] = curve
        out["kmeans"][r["key"]] = {"auto": score(fr, tg, lambda o, w: kmeans_labels(o, w)),
                                  "oracle": dict(score(fr, tg, lambda o, w: kmeans_labels(o, w, k=K)), param=K)}
        out["order"].append(r["key"])
        ok = [T for T in TS if curve[T] >= 95]
        print(f"{r['key']:14} K={K}  fixed-T >=95% for T in [{min(ok) if ok else '-'}, {max(ok) if ok else '-'}]"
              f"  T220 {curve[220]:5.1f}  T230 {curve[230]:5.1f}   kmeans auto {out['kmeans'][r['key']]['auto']}  true-k {out['kmeans'][r['key']]['oracle']}")

    # the single best threshold for the whole set
    mean_at = {T: st.mean(out["fixed"][k][T] for k in out["order"]) for T in TS}
    n95_at = {T: sum(out["fixed"][k][T] >= 95 for k in out["order"]) for T in TS}
    Tbest = max(TS, key=lambda T: (mean_at[T], n95_at[T]))
    out["global"] = {"T_best": Tbest, "mean_at_best": round(mean_at[Tbest], 1), "n95_at_best": n95_at[Tbest],
                     "per_rig_at_best": {k: out["fixed"][k][Tbest] for k in out["order"]},
                     "T220": {"mean": round(mean_at[220], 1), "n95": n95_at[220], "per_rig": {k: out["fixed"][k][220] for k in out["order"]}},
                     "T230": {"mean": round(mean_at[230], 1), "n95": n95_at[230], "per_rig": {k: out["fixed"][k][230] for k in out["order"]}},
                     "best_n95": max(n95_at.values()), "T_with_best_n95": [T for T in TS if n95_at[T] == max(n95_at.values())]}
    print("\nbest single threshold", Tbest, "mean", out["global"]["mean_at_best"], ">=95 on", n95_at[Tbest], "of 8;",
          "most captures any one T serves:", out["global"]["best_n95"], "at T in", out["global"]["T_with_best_n95"][:3], "...")
    print("T=220:", out["global"]["T220"]); print("T=230:", out["global"]["T230"])
    km_auto = [out["kmeans"][k]["auto"]["exact_pct"] for k in out["order"]]; km_or = [out["kmeans"][k]["oracle"]["exact_pct"] for k in out["order"]]
    print(f"k-means: own k mean {st.mean(km_auto):.0f}% (>=95 on {sum(x >= 95 for x in km_auto)}), true k mean {st.mean(km_or):.0f}% (>=95 on {sum(x >= 95 for x in km_or)})")
    json.dump(out, open(os.path.join(OUT, "method_table.json"), "w"), indent=1)
    print("wrote method_table.json")


if __name__ == "__main__":
    main()
