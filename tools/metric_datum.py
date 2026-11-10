#!/usr/bin/env python3
"""metric_datum.py -- the metric datum for the proximity clusterer (2026-10-02).

Question, in three steps:
  1. what does the clusterer return when it is given the TRUE taped distances?  (the datum)
  2. what does it return when given a noise-free radio (strength a clean function of distance)?
  3. what does it return when given the MEASURED RSSI, and how far does each tunable
     parameter move that answer toward or away from the datum?

Every score is ARI against the metric clustering of step 1, never one RSSI clustering
against another. On rigs built as clumps the datum is one partition. On the continuum rigs
(the line, the anchor rig) the datum is a family, one partition per cut distance, and an RSSI
partition is scored by the family member it matches best and the cut distance (metres) of
that member.

    python3 tools/metric_datum.py        # writes data/calibration-2026/METRIC_DATUM/datum.json
"""
import json, math, os, statistics as st, sys
from collections import Counter, defaultdict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from metric_datum_lib import (D, adaptive_cut, components, symmetrise, cluster, ari, same_partition,
                              distances, metric_family, _frames_rp)
from metric_datum_rigs import rigs

OUT = os.path.join(D, "METRIC_DATUM")
G_DEPLOYED, FLOOR_DEPLOYED, K_SERVER, K_ORB = 3.0, 220, 10, 6
MAXF = 300                                   # frames scored per rig (evenly strided)


def sizes(lab): return sorted(Counter(lab.values()).values(), reverse=True)


# ----------------------------------------------------------------- noise-free radio
def fit_two_slope(points):
    """strength = a - b_near*log10(d/d_b) for d < d_b, a - b_far*log10(d/d_b) beyond.
    Least squares over a grid of break distances. points: [(d, strength)]."""
    best = None
    for db in [x / 100 for x in range(20, 121, 2)]:
        X = [(1.0, -math.log10(d / db) if d < db else 0.0, -math.log10(d / db) if d >= db else 0.0) for d, _ in points]
        y = [s for _, s in points]
        A = [[sum(r[i] * r[j] for r in X) for j in range(3)] for i in range(3)]
        bvec = [sum(r[i] * v for r, v in zip(X, y)) for i in range(3)]
        try: sol = solve3(A, bvec)
        except ZeroDivisionError: continue
        res = [v - sum(c * x for c, x in zip(sol, r)) for r, v in zip(X, y)]
        sse = sum(e * e for e in res)
        if best is None or sse < best[0]: best = (sse, db, sol, (sse / len(res)) ** 0.5)
    _, db, (a, bn, bf), rms = best
    return {"d_break_m": db, "a": a, "b_near": bn, "b_far": bf, "rms": rms}


def solve3(A, b):
    M = [row[:] + [v] for row, v in zip(A, b)]
    for i in range(3):
        p = max(range(i, 3), key=lambda r: abs(M[r][i])); M[i], M[p] = M[p], M[i]
        for r in range(3):
            if r != i:
                f = M[r][i] / M[i][i]; M[r] = [x - f * y for x, y in zip(M[r], M[i])]
    return [M[i][3] / M[i][i] for i in range(3)]


def model_strength(d, m):
    return m["a"] - (m["b_near"] if d < m["d_break_m"] else m["b_far"]) * math.log10(d / m["d_break_m"])


def model_distance(strength, m):
    """The distance at which the fitted curve reads `strength` (units at g = 2.55)."""
    slope = m["b_near"] if strength > m["a"] else m["b_far"]
    return m["d_break_m"] * 10 ** ((m["a"] - strength) / slope)


def spanning_tree_cut(orbs, close):
    """EXPLORATORY, not deployed. The clusters depend only on the links of the maximum spanning
    tree (the strongest set of links that joins everything), so look for the biggest jump among
    those n-1 values instead of among all pair strengths."""
    parent = {s: s for s in orbs}
    def find(x):
        while parent[x] != x: parent[x] = parent[parent[x]]; x = parent[x]
        return x
    tree = []
    for (a, b), c in sorted(close.items(), key=lambda kv: -kv[1]):
        ra, rb = find(a), find(b)
        if ra != rb: parent[ra] = rb; tree.append(c)
    tree.sort()
    if len(tree) < 2: return 230
    i = max(range(1, len(tree)), key=lambda i: tree[i] - tree[i - 1])
    return (tree[i] + tree[i - 1]) / 2


def ideal_directed(pos, model, g):
    """What every orb would report if strength were the fitted curve exactly (captured at 2.55)."""
    orbs = sorted(pos)
    return {a: {b: min(255.0, model_strength(math.dist(pos[a], pos[b]), model) * g / 2.55) for b in orbs if b != a} for a in orbs}


# ----------------------------------------------------------------- scoring against the datum
class Target:
    def __init__(self, rig):
        self.fam = metric_family(rig["pos"]); self.kind = rig["family"]; self.order = sorted(rig["pos"])
        self.intended = rig["intended"]
        if self.kind == "clumps":
            self.band = next((lo, hi) for lo, hi, l in self.fam if same_partition(l, self.intended))
        # continuum: every family member except "all one cluster" (a chaining method must not get that free)
        self.members = [(lo, hi, l) for lo, hi, l in self.fam if hi != float("inf")]

    def score(self, lab):
        """-> (ARI against the datum, cut distance in metres of the datum member matched, exact?)"""
        if self.kind == "clumps":
            return ari(lab, self.intended), None, same_partition(lab, self.intended)
        a, lo, hi, l = max(((ari(lab, l), lo, hi, l) for lo, hi, l in self.members), key=lambda x: (x[0], -x[1]))
        return a, lo, same_partition(lab, l)

    def member(self, d):
        return next(l for lo, hi, l in self.fam if lo <= d < hi)


def smoothed_cuts(rig, k, rule, gain, margin):
    """The server smooths the gap rule's cut over time: cut <- 0.9*cut + 0.1*new on every server
    frame. Replay that over EVERY frame of the capture (not just the scored ones), in order."""
    key = (k, rule, gain, margin)
    if key not in rig["_ema"]:
        out, ema, last = [], None, None
        for f in rig["all"]:
            new = adaptive_cut(symmetrise(f["orbs"], f["directed"], k=k, rule=rule, gain=gain).values(), margin)
            if ema is None: ema = new
            else:
                a = 1 - 0.9 ** max(1.0, f["sf"] - last); ema = (1 - a) * ema + a * new
            last = f["sf"]; out.append(ema)
        rig["_ema"][key] = out
    return rig["_ema"][key]


def run(rig, target, **cfg):
    """Cluster every scored frame under one configuration and score it against the datum.
    smooth=True replays the server's smoothing of the cut; the orb has none."""
    frames = rig["frames"]
    k = cfg.get("k", K_SERVER); rule = cfg.get("rule", "mean"); gain = cfg.get("gain")
    ema = smoothed_cuts(rig, k, rule, gain, cfg.get("margin", 5)) if cfg.get("smooth") else None
    A, cuts, ex, ncl, thr, none, one = [], [], 0, [], [], 0, 0
    for fr in frames:
        close = fr["_close"].get((k, rule, gain))
        if close is None:
            close = symmetrise(fr["orbs"], fr["directed"], k=k, rule=rule, gain=gain); fr["_close"][(k, rule, gain)] = close
        fixed = spanning_tree_cut(fr["orbs"], close) if cfg.get("selector") == "tree" else cfg.get("fixed")
        if ema is not None: fixed = max(ema[fr["_i"]], cfg.get("floor", 0))
        lab, cut = cluster(fr["orbs"], close, floor=cfg.get("floor", 0), fixed=fixed, margin=cfg.get("margin", 5))
        a, d, e = target.score(lab)
        n = len(set(lab.values()))
        A.append(a); ex += e; ncl.append(n); thr.append(cut); none += n == len(fr["orbs"]); one += n == 1
        if d is not None: cuts.append(d)
    out = {"ari": round(st.mean(A), 3), "ari_min": round(min(A), 3), "exact_pct": round(100 * ex / len(frames), 1),
           "clusters": round(st.mean(ncl), 2), "cut": round(st.mean(thr), 1), "cut_sd": round(st.pstdev(thr), 1),
           "nothing_merged_pct": round(100 * none / len(frames), 1), "one_cluster_pct": round(100 * one / len(frames), 1)}
    if cuts: out.update({"cut_m": round(st.mean(cuts), 3), "cut_m_sd": round(st.pstdev(cuts), 3)})
    return out


def window(frames, intended, gain, k=K_SERVER, rule="mean"):
    """Clump rigs. For each frame, the range of fixed cuts that returns EXACTLY the datum:
    above the strongest link between two different groups, at or below the weakest link each
    group needs to hold together. Width > 0 means some threshold works on that frame."""
    lo_l, hi_l = [], []
    groups = defaultdict(list)
    for s, g in intended.items(): groups[g].append(s)
    for fr in frames:
        close = symmetrise(fr["orbs"], fr["directed"], k=k, rule=rule, gain=gain)
        lo = max((c for (a, b), c in close.items() if intended[a] != intended[b]), default=0)
        hi = 255.0
        for g, mem in groups.items():
            if len(mem) < 2: continue
            inner = sorted(((c, a, b) for (a, b), c in close.items() if intended[a] == g and intended[b] == g), reverse=True)
            parent = {s: s for s in mem}
            def find(x):
                while parent[x] != x: parent[x] = parent[parent[x]]; x = parent[x]
                return x
            n, bott = len(mem), 0.0
            for c, a, b in inner:
                ra, rb = find(a), find(b)
                if ra != rb:
                    parent[ra] = rb; n -= 1; bott = c
                    if n == 1: break
            hi = min(hi, bott if n == 1 else 0.0)
        lo_l.append(lo); hi_l.append(hi)
    w = [h - l for l, h in zip(lo_l, hi_l)]
    return {"between_max": round(st.mean(lo_l), 1), "within_min": round(st.mean(hi_l), 1), "width": round(st.mean(w), 1),
            "width_min": round(min(w), 1), "frames_with_window_pct": round(100 * sum(x > 0 for x in w) / len(w), 1),
            "all_frames_lo": round(max(lo_l), 1), "all_frames_hi": round(min(hi_l), 1)}


def band(curve, level=0.99):
    """Longest run of thresholds whose mean ARI is at or above `level`."""
    best, cur = None, None
    for T, a in curve:
        if a >= level: cur = (cur[0], T) if cur else (T, T)
        else: cur = None
        if cur and (best is None or cur[1] - cur[0] > best[1] - best[0]): best = cur
    return list(best) if best else None


def main():
    os.makedirs(OUT, exist_ok=True)
    R = rigs(); res = {"rigs": {}, "order": [r["key"] for r in R]}
    # ---- load, and collect the strength-against-distance scatter
    for r in R:
        meta, frames = r["loader"](r["cap"])
        frames = [f for f in frames if set(f["orbs"]) == set(r["pos"])]
        for i, f in enumerate(frames): f["_i"] = i; f["_close"] = {}
        step = max(1, len(frames) // MAXF); r["frames"] = frames[::step][:MAXF]; r["all"] = frames; r["_ema"] = {}
        r["n_all"] = len(frames); r["target"] = Target(r)
        dist = distances(r["pos"]); acc = defaultdict(list); seen = Counter()
        for f in r["frames"]:
            for p, c in symmetrise(f["orbs"], f["directed"], k=10).items(): acc[p].append(c)
        r["scatter"] = [{"d": round(dist[p], 4), "s": round(st.median(acc[p]), 1), "sd": round(st.pstdev(acc[p]), 2),
                         "seen": round(len(acc[p]) / len(r["frames"]), 2),
                         "same": (r["intended"][p[0]] == r["intended"][p[1]]) if r["intended"] else None}
                        for p in sorted(dist) if p in acc]
        r["unreported_pairs"] = sum(1 for p in dist if p not in acc)
    # ---- the noise-free radio: one curve from the rigs taped per orb and captured unclipped
    pts = [(x["d"], x["s"]) for r in R if r["positions"] == "taped per orb" and r["g"] == 2.55 for x in r["scatter"] if x["seen"] > 0.5]
    model = fit_two_slope(pts); res["radio_model"] = dict(model, n_pairs=len(pts),
        note="strength units at g = 2.55 (unclipped); 2.55 units = 1 dB")
    print("radio model:", {k: round(v, 3) if isinstance(v, float) else v for k, v in res["radio_model"].items()})
    res["threshold_to_metres_g3"] = {str(T): round(model_distance(T * 2.55 / 3.0, model), 3) for T in range(150, 256, 2)}
    # how often does RSSI put two pairs in the right order, as a function of how different their distances are?
    P = [(x["d"], x["s"]) for r in R if r["positions"] == "taped per orb" and r["g"] == 2.55 for x in r["scatter"] if x["seen"] > 0.5]
    edges = [1.0, 1.1, 1.25, 1.5, 2.0, 3.0, 5.0, 10.0, 1e9]
    disc = {"near": [[0, 0] for _ in edges[:-1]], "far": [[0, 0] for _ in edges[:-1]]}
    for i, (d1, s1) in enumerate(P):
        for d2, s2 in P[i + 1:]:
            lo, hi, slo, shi = (d1, d2, s1, s2) if d1 < d2 else (d2, d1, s2, s1)
            if hi / lo <= 1.0: continue
            zone = "near" if lo < model["d_break_m"] else "far"
            b = next(j for j in range(len(edges) - 1) if edges[j] < hi / lo <= edges[j + 1])
            disc[zone][b][0] += (slo > shi) + 0.5 * (slo == shi); disc[zone][b][1] += 1
    res["ordering"] = {"ratio_edges": edges[:-1] + [None],
                       **{z: [{"correct_pct": round(100 * c / n, 1) if n else None, "pairs": n} for c, n in v] for z, v in disc.items()}}
    print("ordering:", res["ordering"])

    for r in R:
        fr, tg = r["frames"], r["target"]; gcap = r["g"]; RUN = lambda **c: run(r, tg, **c)
        gain3 = None if gcap == 3.0 else (gcap, 3.0)               # re-map to the deployed gain
        e = {"label": r["label"], "short": r["short"], "n_orbs": len(r["pos"]), "positions": r["positions"], "family": r["family"],
             "captured_gain": gcap, "frames_scored": len(fr), "frames_total": r["n_all"], "scatter": r["scatter"],
             "unreported_pairs": r["unreported_pairs"], "pos": {s: [round(x, 4), round(y, 4)] for s, (x, y) in r["pos"].items()},
             "intended": r["intended"],
             "metric_family": [{"from_m": round(lo, 3), "to_m": (round(hi, 3) if hi != float("inf") else None),
                                "clusters": len(set(l.values())), "sizes": sizes(l)} for lo, hi, l in tg.fam]}
        if r["family"] == "clumps":
            e["metric_band_m"] = [round(tg.band[0], 3), round(tg.band[1], 3)]; e["separation_ratio"] = round(tg.band[1] / tg.band[0], 1)

        # (1) the algorithm on the true distances, via the noise-free curve, nothing hidden, nothing clipped
        orbs = sorted(r["pos"])
        full = {a: {b: model_strength(math.dist(r["pos"][a], r["pos"][b]), model) for b in orbs if b != a} for a in orbs}
        def ideal(g, k, floor):
            d = {a: {b: min(255.0, v * g / 2.55) for b, v in row.items()} for a, row in full.items()}
            lab, cut = cluster(orbs, symmetrise(orbs, d, k=k), floor=floor)
            a, dm, ex = tg.score(lab)
            return {"ari": round(a, 3), "exact": bool(ex), "clusters": len(set(lab.values())), "sizes": sizes(lab), "cut": round(cut, 1),
                    "cut_as_distance_m": round(model_distance(cut * 2.55 / g, model), 3), "labels": lab,
                    **({"cut_m": round(dm, 3)} if dm is not None else {})}
        e["true_distance"] = ideal(2.55, len(orbs), 0)                               # all pairs, no clip, no floor
        e["noise_free_deployed"] = ideal(G_DEPLOYED, K_SERVER, FLOOR_DEPLOYED)         # server as deployed
        e["noise_free_orb"] = ideal(G_DEPLOYED, K_ORB, 0)                              # orb standalone

        # (3) measured RSSI
        e["deployed"] = RUN(gain=gain3, k=K_SERVER, floor=FLOOR_DEPLOYED, smooth=True)
        e["deployed_unsmoothed"] = RUN(gain=gain3, k=K_SERVER, floor=FLOOR_DEPLOYED)
        e["orb_standalone"] = RUN(gain=gain3, k=K_ORB, floor=0)
        e["no_floor"] = RUN(gain=gain3, k=K_SERVER, floor=0)
        e["no_floor_smoothed"] = RUN(gain=gain3, k=K_SERVER, floor=0, smooth=True)
        curve = [(T, RUN(gain=gain3, fixed=T)) for T in range(120, 256, 2)]
        e["fixed"] = {"T": [T for T, _ in curve], "ari": [c["ari"] for _, c in curve], "exact_pct": [c["exact_pct"] for _, c in curve],
                      "clusters": [c["clusters"] for _, c in curve], "cut_m": [c.get("cut_m") for _, c in curve]}
        bT, bc = max(curve, key=lambda x: (x[1]["ari"], x[1]["exact_pct"]))
        e["best_fixed"] = dict(bc, T=bT, band99=band([(T, c["ari"]) for T, c in curve]))
        fl = [(F, RUN(gain=gain3, floor=F, smooth=True)) for F in range(120, 256, 4)]
        e["floor"] = {"F": [F for F, _ in fl], "ari": [c["ari"] for _, c in fl], "exact_pct": [c["exact_pct"] for _, c in fl],
                      "cut_m": [c.get("cut_m") for _, c in fl], "band99": band([(F, c["ari"]) for F, c in fl])}
        e["k"] = {str(k): {"deployed": RUN(gain=gain3, k=k, floor=FLOOR_DEPLOYED, smooth=True), "no_floor": RUN(gain=gain3, k=k, floor=0),
                           "best_fixed": RUN(gain=gain3, k=k, fixed=bT)} for k in range(2, 11)}
        e["rule"] = {rule: {"deployed": RUN(gain=gain3, rule=rule, floor=FLOOR_DEPLOYED, smooth=True), "no_floor": RUN(gain=gain3, rule=rule, floor=0)}
                     for rule in ("mean", "max", "min")}
        e["margin"] = {str(m): RUN(gain=gain3, floor=0, margin=m) for m in (0, 2, 5, 10, 20, 40)}
        gains = [2.55, 2.8, 3.0, 3.2, 3.5, 4.0, 4.5, 5.0, 6.0] if gcap == 2.55 else [3.0, 3.2, 3.5, 4.0, 4.5, 5.0, 6.0]
        e["gain"] = {}
        for g in gains:
            gg = None if g == gcap else (gcap, g)
            c = [(T, RUN(gain=gg, fixed=T)["ari"]) for T in range(120, 256, 4)]
            e["gain"][f"{g:g}"] = {"deployed_floor": RUN(gain=gg, floor=FLOOR_DEPLOYED, smooth=True), "no_floor": RUN(gain=gg, floor=0),
                                   "best_fixed_ari": max(a for _, a in c), "band99": band(c)}
        # every selector row again, scored against the ONE partition the algorithm returns on true distances
        ref = e["true_distance"]["labels"]
        def against_ref(**cfg):
            em = smoothed_cuts(r, cfg.get("k", K_SERVER), "mean", gain3, 5) if cfg.get("smooth") else None
            v = [ari(cluster(f["orbs"], symmetrise(f["orbs"], f["directed"], k=cfg.get("k", K_SERVER), gain=gain3), floor=cfg.get("floor", 0),
                             fixed=(max(em[f["_i"]], cfg.get("floor", 0)) if em else None))[0], ref) for f in fr]
            return {"ari": round(st.mean(v), 3), "exact_pct": round(100 * sum(x > 0.9999 for x in v) / len(v), 1)}
        e["vs_true_distance"] = {"deployed": against_ref(k=K_SERVER, floor=FLOOR_DEPLOYED, smooth=True), "orb_standalone": against_ref(k=K_ORB, floor=0),
                                 "noise_free_deployed": round(ari(e["noise_free_deployed"]["labels"], ref), 3),
                                 "noise_free_orb": round(ari(e["noise_free_orb"]["labels"], ref), 3)}
        e["tree_selector"] = RUN(gain=gain3, selector="tree")
        e["tree_selector_k6"] = RUN(gain=gain3, selector="tree", k=K_ORB)
        if r["family"] == "clumps":
            e["window"] = {"deployed_gain": window(fr, tg.intended, gain3), "k6": window(fr, tg.intended, gain3, k=6)}
            e["window_by_k"] = {str(k): window(fr, tg.intended, gain3, k=k) for k in range(2, 11)}
            e["window_by_gain"] = {f"{g:g}": window(fr, tg.intended, None if g == gcap else (gcap, g)) for g in gains}
            e["window_by_rule"] = {rule: window(fr, tg.intended, gain3, rule=rule) for rule in ("mean", "max", "min")}
            inner = [x["s"] for x in r["scatter"] if x["same"]]
            e["clipped_within_pct"] = round(100 * sum(v >= 254 for v in inner) / len(inner), 1)
        else:
            # continuum: for every true cut distance, can ANY threshold reproduce that metric clustering?
            Ts = list(range(120, 256, 2)); labs = {T: [cluster(f["orbs"], symmetrise(f["orbs"], f["directed"], k=K_SERVER, gain=gain3), fixed=T)[0] for f in fr] for T in Ts}
            e["by_cut"] = []
            for lo, hi, l in tg.fam:
                if lo == 0.0 or hi == float("inf"): continue
                per_T = [(st.mean(ari(x, l) for x in labs[T]), T) for T in Ts]
                bA, bT2 = max(per_T)
                w = window(fr, l, gain3)
                e["by_cut"].append({"from_m": round(lo, 3), "to_m": round(hi, 3), "clusters": len(set(l.values())), "best_T": bT2,
                                    "best_ari": round(bA, 3), "window_width": w["width"], "frames_with_window_pct": w["frames_with_window_pct"]})
        # how well does this plain re-implementation reproduce what the server did live?
        # (captured strengths are at the captured gain, so no re-map; the floor is the one in force on that frame)
        topk = r["loader"].__name__ == "_frames_topk"
        live = [f for f in fr if f.get("live") and (f.get("floor") is not None or topk)]
        if live:
            em = smoothed_cuts(r, 10, "mean", None, 5); e["vs_live"] = {}
            for fl_name, fl_val in ((("floor 200", 200), ("floor 220", 220)) if topk else (("logged floor", None),)):
                v = [ari(cluster(f["orbs"], symmetrise(f["orbs"], f["directed"], k=10), fixed=max(em[f["_i"]], fl_val if fl_val else f["floor"]))[0], f["live"]) for f in live]
                e["vs_live"][fl_name] = {"ari": round(st.mean(v), 3), "exact_pct": round(100 * sum(x > 0.999 for x in v) / len(v), 1), "frames": len(v)}
            sc = [tg.score(f["live"]) for f in (r["all"] if topk else [f for f in r["all"] if f.get("floor") in (218, 220, 222)])]
            if sc: e["live_labels"] = {"ari": round(st.mean(x[0] for x in sc), 3), "exact_pct": round(100 * sum(x[2] for x in sc) / len(sc), 1), "frames": len(sc)}
        res["rigs"][r["key"]] = e
        print(f"{r['key']:18} true-dist {e['true_distance']['ari']:.2f} ({e['true_distance']['clusters']} cl)  noise-free deployed {e['noise_free_deployed']['ari']:.2f}"
              f"  | RSSI deployed {e['deployed']['ari']:.3f} exact {e['deployed']['exact_pct']:5.1f}%  orb {e['orb_standalone']['ari']:.3f}"
              f"  best fixed T={bT} {bc['ari']:.3f} band {e['best_fixed']['band99']}"
              + (f"  window {e['window']['deployed_gain']['width']:+.0f} ({e['window']['deployed_gain']['frames_with_window_pct']:.0f}% frames)" if "window" in e else f"  cut {e['deployed'].get('cut_m')} m"))

    # ---- E3: the smoothing constant, live, scored against the taped grouping (office spiral, 8 Sep)
    truth = json.load(open(os.path.join(D, "E1_runs", "E2_ground_truth.json")))
    _, e3 = _frames_rp(os.path.join(D, "E1_runs", "raw", "E3_20260908-124617.jsonl.gz"))
    cells = defaultdict(list)
    for f in e3: cells[(f["tau"], f["sw_ms"])].append(f)
    res["smoothing"] = []
    for (tau, sw), fs in sorted(cells.items()):
        fs = fs[int(len(fs) * 0.3):]                                   # drop the settling frames after the change
        live = [ari(f["live"], truth) for f in fs]
        raw = [ari(cluster(f["orbs"], symmetrise(f["orbs"], f["directed"], k=10), floor=220)[0], truth) for f in fs]
        flick = [1 - ari(a["live"], b["live"]) for a, b in zip(fs, fs[1:])]
        res["smoothing"].append({"tau_s": tau, "debounce_ms": sw, "frames": len(fs), "ari_live": round(st.mean(live), 3),
                                 "ari_undebounced": round(st.mean(raw), 3), "flicker": round(st.mean(flick), 4)})
    json.dump(res, open(os.path.join(OUT, "datum.json"), "w"), indent=1)
    print("wrote", os.path.join(OUT, "datum.json"))


if __name__ == "__main__":
    main()
