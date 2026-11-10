#!/usr/bin/env python3
"""metric_datum_lib.py -- shared pieces for the metric-datum analysis (2026-10-02).

Three things live here, and nothing else:

  1. THE ALGORITHM, written as plainly as it can be (cluster / adaptive_cut / components).
     It is the same procedure as server/src/multicast_sender.cpp generate_proximity_colours()
     and client/main/hello_world_main.c compute_cluster_ids(), with the signal conditioning
     (top-k, symmetrisation, gain, floor) exposed as arguments instead of buried in plumbing.
  2. RIG GEOMETRY: where every orb physically was, in metres, per rig.
  3. CAPTURE LOADERS: every capture format reduced to one frame shape.

Closeness convention: bigger = closer. RSSI strength is a closeness. For true distances the
closeness is -distance (any decreasing function gives the same clusters at a matching cut).
"""
import gzip, json, math, os
from gzopen import gzopen
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, "..", "data", "calibration-2026")
ORB_D = 0.07          # shell diameter, m: two touching orbs are 0.07 m centre to centre


# ----------------------------------------------------------------------------- the algorithm
def adaptive_cut(values, margin=5, few=230):
    """The 'adaptive gap': sort every pair closeness, look only at the closer half, and put
    the cut in the middle of the biggest jump. No jump bigger than `margin` -> the median."""
    v = sorted(x for x in values if x > 0)
    if len(v) < 4:
        return few
    mid = len(v) // 2
    best, cut = 0, v[mid]
    for i in range(mid + 1, len(v)):
        if v[i] - v[i - 1] > best:
            best, cut = v[i] - v[i - 1], (v[i] + v[i - 1]) / 2
    return cut if best > margin else v[mid]


def components(orbs, close, cut):
    """Link every pair whose closeness is at or above the cut; a cluster is a connected set."""
    adj = defaultdict(list)
    for (a, b), c in close.items():
        if c >= cut:
            adj[a].append(b); adj[b].append(a)
    lab, cid = {}, 0
    for s in orbs:
        if s in lab: continue
        stack = [s]
        while stack:
            x = stack.pop()
            if x in lab: continue
            lab[x] = cid
            stack.extend(y for y in adj[x] if y not in lab)
        cid += 1
    return lab


def symmetrise(orbs, directed, k=10, rule="mean", gain=None):
    """Each orb reports the strength of its k strongest neighbours. A pair's closeness is the
    mean of the two reports when both exist, otherwise the one that does (the deployed rule).
    rule='min' needs both reports and keeps the weaker; rule='max' keeps the stronger.
    gain: optional (g_captured, g_wanted) to re-map strengths, clipping at 255."""
    kept = {}
    for a in orbs:
        rep = sorted(directed.get(a, {}).items(), key=lambda kv: (-kv[1], kv[0]))[:k]
        kept[a] = {b: v for b, v in rep if b in directed}
    if gain:
        g0, g1 = gain
        kept = {a: {b: min(255.0, v * g1 / g0) for b, v in r.items()} for a, r in kept.items()}
    close = {}
    for i, a in enumerate(orbs):
        for b in orbs[i + 1:]:
            ab, ba = kept[a].get(b), kept[b].get(a)
            if ab is None and ba is None: continue
            if rule == "mean":
                c = (ab + ba) / 2 if (ab is not None and ba is not None) else (ab if ab is not None else ba)
            elif rule == "max":
                c = max(x for x in (ab, ba) if x is not None)
            elif rule == "min":
                if ab is None or ba is None: continue
                c = min(ab, ba)
            close[(a, b)] = c
    return close


def cluster(orbs, close, floor=0, fixed=None, margin=5):
    """The whole clusterer. fixed=T forces the cut; otherwise adaptive gap, never below floor."""
    cut = fixed if fixed is not None else max(adaptive_cut(close.values(), margin), floor)
    return components(orbs, close, cut), cut


# ----------------------------------------------------------------------------- scoring
def ari(a, b):
    ks = [k for k in a if k in b]
    if len(ks) < 2: return 1.0
    ca = [a[k] for k in ks]; cb = [b[k] for k in ks]
    cont = Counter(zip(ca, cb)); ai = Counter(ca); bi = Counter(cb); n = len(ks)
    c2 = lambda x: x * (x - 1) // 2
    idx = sum(c2(v) for v in cont.values()); ea = sum(c2(v) for v in ai.values()); eb = sum(c2(v) for v in bi.values())
    exp = ea * eb / c2(n) if c2(n) else 0; mx = (ea + eb) / 2
    return (idx - exp) / (mx - exp) if mx != exp else 1.0


def same_partition(a, b):
    m, r = {}, {}
    for k in a:
        if m.setdefault(a[k], b[k]) != b[k] or r.setdefault(b[k], a[k]) != a[k]: return False
    return True


# ----------------------------------------------------------------------------- geometry
def ring(cx, cy, n):
    """n touching orbs round a centre: the layout the clump rigs were built in."""
    r = 0.0 if n == 1 else (ORB_D / 2) / math.sin(math.pi / n) * 1.02
    return [(cx + r * math.cos(2 * math.pi * i / n + math.pi / 2), cy + r * math.sin(2 * math.pi * i / n + math.pi / 2))
            for i in range(n)]


def clump_rig(centres_by_size):
    """{group size: (cx, cy)} -> list of (group index, [(x, y) ...]), biggest group first."""
    return [(gi, ring(cx, cy, n)) for gi, (n, (cx, cy)) in enumerate(sorted(centres_by_size.items(), reverse=True))]


def spiral_centres(radius):
    c = {1: (0.0, 0.0)}
    for i, n in enumerate([6, 5, 4, 3, 2]):
        t = math.pi / 2 - 2 * math.pi * i / 5
        c[n] = (radius * math.cos(t), radius * math.sin(t))
    return c


def distances(pos):
    s = sorted(pos)
    return {(a, b): math.dist(pos[a], pos[b]) for i, a in enumerate(s) for b in s[i + 1:]}


def metric_family(pos):
    """Every clustering the algorithm can produce from the TRUE distances, as the cut distance
    grows: [(d_lo, d_hi, labels)]. The partition is constant for any cut d with d_lo <= d < d_hi.
    (This is the single-linkage dendrogram; the breakpoints are the minimum-spanning-tree edges.)"""
    orbs = sorted(pos); dist = distances(pos)
    parent = {s: s for s in orbs}
    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]; x = parent[x]
        return x
    merges = []
    for (a, b), d in sorted(dist.items(), key=lambda kv: kv[1]):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb; merges.append(d)
    levels = []
    for m in sorted(merges):                      # merge distances, near-duplicates collapsed
        if levels and m - levels[-1] < 2e-3: levels[-1] = m
        else: levels.append(m)
    close = {p: -d for p, d in dist.items()}
    fam = [(0.0, levels[0], {s: i for i, s in enumerate(orbs)})]
    for i, lv in enumerate(levels):
        hi = levels[i + 1] if i + 1 < len(levels) else float("inf")
        fam.append((lv, hi, components(orbs, close, -(lv + 1e-9))))
    return fam


# ----------------------------------------------------------------------------- loaders
def _frames_rp(path):
    """floor_sweep / E2 / E3 / LINE captures: one 'frame' record per server snapshot."""
    meta, frames = {}, []
    with gzip.open(path, "rt") as f:
        for ln in f:
            d = json.loads(ln)
            if d.get("type") == "meta": meta = d; continue
            if d.get("type") != "frame": continue
            directed = {a: {b: int(v) for b, v in lst if b is not None} for a, lst in d["rp"].items()}
            frames.append({"t": d["t"], "orbs": sorted(directed), "directed": directed, "live": d.get("cluster"),
                           "live_cut": d.get("thr_eff"), "floor": d.get("thr"), "tau": d.get("tau"), "sw_ms": d.get("sw_ms")})
    for f in frames: f["sf"] = (f["t"] - frames[0]["t"]) * meta.get("rate_hz", 15.0)      # server frames elapsed
    return meta, frames


def _frames_topk(path, stride=3):
    """topk_ablation captures (E1): raw /tmp/orb_data snapshots at 50 Hz, strided."""
    frames = []
    with gzopen(path) as f:
        for i, ln in enumerate(f):
            if i % stride: continue
            d = json.loads(ln); s2s = {int(k): v for k, v in d["s2s"].items()}
            directed = {}
            for a, o in d["orbs"].items():
                directed[a] = {s2s[int(e["slot"])]: int(e["str"]) for e in o["rp"] if int(e["slot"]) in s2s}
            frames.append({"t": i / 50.0, "orbs": sorted(directed), "directed": directed, "sf": d["frame"],
                           "live": {a: o.get("cl") for a, o in d["orbs"].items()}, "live_cut": None, "floor": None})
    meta = json.load(open(path + ".meta.json"))
    return meta, frames


def _frames_e7(path):
    hdr, frames = {}, []
    with gzip.open(path, "rt") as f:
        for ln in f:
            d = json.loads(ln)
            if d.get("type") == "e7_header": hdr = d; continue
            if d.get("type") != "snap": continue
            s2s = {int(k): v for k, v in d["slot_to_serial"].items()}
            directed = {}
            for a, o in d["orbs"].items():
                directed[a] = {s2s[int(e["slot"])]: int(e["str"]) for e in o.get("rssi_proximity", [])
                               if int(e["slot"]) in s2s and int(e["str"]) > 0}
            frames.append({"t": d["t"], "orbs": sorted(directed), "directed": directed,
                           "live": {a: o.get("cluster") for a, o in d["orbs"].items()}, "live_cut": None, "floor": None})
    for f in frames: f["sf"] = (f["t"] - frames[0]["t"]) * 15.0                           # server rate not logged; ~15 Hz assumed
    return hdr, frames
