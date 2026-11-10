#!/usr/bin/env python3
"""orb_sim.py -- a simulation of the nOdes proximity clusterer: orbs moving in 2-D, RSSI as a
noisy function of true distance, the deployed pipeline (gain, clip, top-k reports, OR
symmetrisation, hold, gap rule, floor) run on it, and every result scored against the same
metric datum as the real captures.

The radio model is CALIBRATED on the 25 September captures (tools/metric_datum.py):
  strength = f(d) + a_i + a_j + u_ij + e_ij + v_ij(t)
  f        two-slope log curve fitted to the taped rigs (steep to 0.56 m, flat beyond)
  a_i      per-orb offset, SD 4.9 units (antenna, mounting, heading)
  u_ij     per-pair static offset, SD 4.3 (multipath, geometry)
  e_ij     per-direction static offset, SD 7.5 (the two reports of a link disagree)
  v_ij(t)  per-frame wander after the orb's own smoothing, SD 1.3, correlation time 1 s
Units are those of the unclipped (g = 2.55) mapping; 2.55 units = 1 dB. The deployed g = 3
and the clip at 255 are applied after.

    python3 tools/orb_sim.py            # writes METRIC_DATUM/sim.json (and sim_frames.json for figures)
"""
import json, math, os, statistics as st, sys
from collections import defaultdict, Counter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from metric_datum_lib import D, adaptive_cut, components, symmetrise, cluster, ari, same_partition, metric_family
from metric_datum import spanning_tree_cut, model_strength
from metric_datum_rigs import rigs

OUT = os.path.join(D, "METRIC_DATUM")
R = json.load(open(os.path.join(OUT, "datum.json"))); MODEL = R["radio_model"]
NOISE = dict(orb=4.9, pair=4.3, dirn=7.5, frame=1.3, tau_frame=1.0)


# ---------------------------------------------------------------- the radio
class Radio:
    def __init__(self, n, rng, scale=1.0, g=3.0):
        self.n, self.rng, self.g = n, rng, g
        self.a = rng.normal(0, NOISE["orb"] * scale, n)
        self.u = rng.normal(0, NOISE["pair"] * scale, (n, n)); self.u = np.triu(self.u, 1); self.u = self.u + self.u.T
        self.e = rng.normal(0, NOISE["dirn"] * scale, (n, n))
        self.v = rng.normal(0, NOISE["frame"] * scale, (n, n)); self.scale = scale

    def step(self, dt):
        r = math.exp(-dt / NOISE["tau_frame"])
        self.v = r * self.v + math.sqrt(1 - r * r) * self.rng.normal(0, NOISE["frame"] * self.scale, (self.n, self.n))

    def strengths(self, dist):
        d = np.maximum(dist, 0.07)
        f = np.where(d < MODEL["d_break_m"], MODEL["a"] - MODEL["b_near"] * np.log10(d / MODEL["d_break_m"]),
                     MODEL["a"] - MODEL["b_far"] * np.log10(d / MODEL["d_break_m"]))
        s = f + self.a[:, None] + self.a[None, :] + self.u + self.e + self.v
        return np.clip(s * self.g / 2.55, 0, 255)


def directed_reports(S, k, names=None):
    """Each orb reports its k strongest peers (S[i, j] = what i measures of j)."""
    n = len(S); names = names or [f"o{i:03d}" for i in range(n)]; out = {}
    for i in range(n):
        row = S[i].copy(); row[i] = -1
        top = np.argsort(-row)[:k]
        out[names[i]] = {names[j]: float(row[j]) for j in top}
    return names, out


# ---------------------------------------------------------------- motion
class Walkers:
    """Independent walkers: velocity is an Ornstein-Uhlenbeck process, walls reflect."""
    def __init__(self, n, W, H, rng, speed=0.3, tau=4.0):
        self.W, self.H, self.rng, self.speed, self.tau = W, H, rng, speed, tau
        self.x = rng.uniform([0, 0], [W, H], (n, 2)); self.v = rng.normal(0, speed, (n, 2))

    def step(self, dt):
        r = math.exp(-dt / self.tau)
        self.v = r * self.v + math.sqrt(1 - r * r) * self.rng.normal(0, self.speed, self.v.shape)
        self.x += self.v * dt
        for a, L in ((0, self.W), (1, self.H)):
            lo, hi = self.x[:, a] < 0, self.x[:, a] > L
            self.x[lo, a] = -self.x[lo, a]; self.x[hi, a] = 2 * L - self.x[hi, a]; self.v[lo | hi, a] *= -1


class Groups:
    """Orbs in rigid groups, like the rigs: each group is a ring of orbs with neighbours s_w
    apart (0.07 m = shells touching), the ring centres walk about. Group sizes are drawn so
    that groups of one and two occur. Members jitter by 1 cm."""
    def __init__(self, n, W, H, rng, n_groups, s_w=0.07, speed=0.2):
        self.rng = rng
        sizes = rng.multinomial(n - n_groups, np.ones(n_groups) / n_groups) + 1
        self.group = np.repeat(np.arange(n_groups), sizes)
        self.centres = Walkers(n_groups, W, H, rng, speed=speed, tau=6.0)
        off = []
        for m in sizes:
            r = 0.0 if m == 1 else (s_w / 2) / math.sin(math.pi / m)
            off += [(r * math.cos(2 * math.pi * i / m), r * math.sin(2 * math.pi * i / m)) for i in range(m)]
        self.off0 = np.array(off); self.off = self.off0.copy()
        self.x = self.centres.x[self.group] + self.off

    def step(self, dt):
        self.centres.step(dt)
        self.off = self.off0 + self.rng.normal(0, 0.01, self.off0.shape)
        self.x = self.centres.x[self.group] + self.off


# ---------------------------------------------------------------- one run
def datum_partition(names, dist):
    """The algorithm on the true distances: noise-free curve, every pair, no clip, no floor."""
    n = len(names); d = np.maximum(dist, 0.07)
    f = np.where(d < MODEL["d_break_m"], MODEL["a"] - MODEL["b_near"] * np.log10(d / MODEL["d_break_m"]), MODEL["a"] - MODEL["b_far"] * np.log10(d / MODEL["d_break_m"]))
    close = {(names[i], names[j]): float(f[i, j]) for i in range(n) for j in range(i + 1, n)}
    return cluster(names, close, floor=0)[0]


def window(names, close, truth):
    groups = defaultdict(list)
    for s, g in truth.items(): groups[g].append(s)
    lo = max((c for (a, b), c in close.items() if truth[a] != truth[b]), default=0.0); hi = 255.0
    for g, mem in groups.items():
        if len(mem) < 2: continue
        inner = sorted(((c, a, b) for (a, b), c in close.items() if truth[a] == g and truth[b] == g), reverse=True)
        parent = {s: s for s in mem}
        def find(x):
            while parent[x] != x: parent[x] = parent[parent[x]]; x = parent[x]
            return x
        left, bott = len(mem), 0.0
        for c, a, b in inner:
            ra, rb = find(a), find(b)
            if ra != rb:
                parent[ra] = rb; left -= 1; bott = c
                if left == 1: break
        hi = min(hi, bott if left == 1 else 0.0)
    return lo, hi


def run(motion, radio, frames, dt, k=10, floor=220, hold=6.0, smooth_cut=True, truth=None, record=None, orb_too=False):
    """Run the pipeline for `frames` frames. Returns per-frame records."""
    n = radio.n; names = [f"o{i:03d}" for i in range(n)]
    held = {}; ema = None; prev = None; rec = []
    for t in range(frames):
        motion.step(dt); radio.step(dt)
        x = motion.x; dist = np.sqrt(((x[:, None, :] - x[None, :, :]) ** 2).sum(2))
        S = radio.strengths(dist)
        _, directed = directed_reports(S, k)
        close = symmetrise(names, directed, k=k)
        if hold > 0:                                           # the server's hold on each link value
            a = 1 - math.exp(-dt / hold)
            for p, c in close.items(): held[p] = c if p not in held else (1 - a) * held[p] + a * c
            for p in [p for p in held if p not in close]: del held[p]
            close = dict(held)
        gap = adaptive_cut(close.values())
        if smooth_cut: ema = gap if ema is None else 0.9 * ema + 0.1 * gap                 # per frame, as the server does
        cut = max(ema if smooth_cut else gap, floor)
        lab = components(names, close, cut)
        datum = datum_partition(names, dist)
        row = {"t": round(t * dt, 2), "clusters": len(set(lab.values())), "cut": round(cut, 1), "gap_cut": round(gap, 1),
               "ari_datum": round(ari(lab, datum), 3), "exact_datum": same_partition(lab, datum), "datum_clusters": len(set(datum.values())),
               "stability": round(ari(lab, prev), 3) if prev else None, "tree_cut": round(spanning_tree_cut(names, close), 1)}
        if truth is not None:
            tr = {names[i]: int(g) for i, g in enumerate(truth)}
            lo, hi = window(names, close, tr); row.update({"win_lo": round(lo, 1), "win_hi": round(hi, 1), "ari_truth": round(ari(lab, tr), 3), "exact_truth": same_partition(lab, tr),
                                                            "tree_exact": same_partition(components(names, close, spanning_tree_cut(names, close)), tr)})
            # separation of the built groups right now: nearest between-group distance over the largest within-group nearest-neighbour step
            g = np.asarray(truth); same = g[:, None] == g[None, :]
            dd = dist + np.eye(n) * 1e9
            between = dd[~same].min() if (~same).any() else float("inf")
            row["sep_between_m"] = round(float(between), 3)
            if orb_too:
                _, d6 = directed_reports(S, 6); c6 = symmetrise(names, d6, k=6)
                row["orb_exact"] = same_partition(components(names, c6, adaptive_cut(c6.values())), tr)
        if record is not None and t in record: row["positions"] = x.round(3).tolist(); row["datum_labels"] = [datum[s] for s in names]
        if t % 10 == 0 or (record is not None and t in record): row["labels"] = [lab[s] for s in names]
        prev = lab; rec.append(row)
    return rec


def summarise(rec, keys=("ari_datum", "exact_datum", "clusters", "cut", "stability")):
    out = {}
    for k in keys:
        v = [r[k] for r in rec if r.get(k) is not None]
        if not v: continue
        out[k] = round(100 * sum(v) / len(v), 1) if isinstance(v[0], bool) else round(st.mean(v), 3)
    return out


# ---------------------------------------------------------------- experiments
def validate_on_real_rigs(scale=1.0, frames=150, seed=1):
    """Static orbs at the real rig positions, simulated radio, scored exactly as the captures were."""
    out = {}
    for r in rigs():
        if r["family"] != "clumps": continue
        rng = np.random.default_rng(seed); names = sorted(r["pos"]); n = len(names)
        x = np.array([r["pos"][s] for s in names]); dist = np.sqrt(((x[:, None, :] - x[None, :, :]) ** 2).sum(2))
        truth = {s: r["intended"][s] for s in names}; radio = Radio(n, rng, scale=scale)
        wins, gap_ok, srv_ok, orb_ok, tree_ok, ema = [], 0, 0, 0, 0, None
        for t in range(frames):
            radio.step(0.2); S = radio.strengths(dist)
            _, directed = directed_reports(S, 10, names); close = symmetrise(names, directed, k=10)
            gap = adaptive_cut(close.values()); ema = gap if ema is None else 0.9 * ema + 0.1 * gap
            lo, hi = window(names, close, truth); wins.append(hi - lo)
            gap_ok += same_partition(components(names, close, gap), truth)
            srv_ok += same_partition(components(names, close, max(ema, 220)), truth)
            tree_ok += same_partition(components(names, close, spanning_tree_cut(names, close)), truth)
            _, d6 = directed_reports(S, 6, names); c6 = symmetrise(names, d6, k=6)
            orb_ok += same_partition(components(names, c6, adaptive_cut(c6.values())), truth)
        e = R["rigs"][r["key"]]
        out[r["key"]] = {"sim": {"window": round(st.mean(wins), 1), "window_pct": round(100 * sum(w > 0 for w in wins) / frames, 1),
                                 "gap_alone": round(100 * gap_ok / frames, 1), "server": round(100 * srv_ok / frames, 1),
                                 "orb": round(100 * orb_ok / frames, 1), "tree": round(100 * tree_ok / frames, 1)},
                         "real": {"window": e["window"]["deployed_gain"]["width"], "window_pct": e["window"]["deployed_gain"]["frames_with_window_pct"],
                                  "gap_alone": e["no_floor"]["exact_pct"], "server": e["live_labels"]["exact_pct"],
                                  "orb": e["orb_standalone"]["exact_pct"], "tree": e["tree_selector"]["exact_pct"]}}
    return out


def ordering_curve(scale=1.0, seed=2):
    """The ranking test of the datum report, on simulated pairs spread like the taped rigs."""
    rng = np.random.default_rng(seed); n = 60
    x = rng.uniform(0, 6, (n, 2)); x[:20] = x[0] + rng.normal(0, 0.25, (20, 2))      # a dense patch so near pairs exist
    dist = np.sqrt(((x[:, None, :] - x[None, :, :]) ** 2).sum(2)); radio = Radio(n, rng, scale=scale, g=2.55)
    S = np.median([radio.strengths(dist) for _ in range(5)], axis=0); W = (S + S.T) / 2
    P = [(dist[i, j], W[i, j]) for i in range(n) for j in range(i + 1, n)]
    edges = [1.0, 1.1, 1.25, 1.5, 2.0, 3.0, 5.0, 10.0, 1e9]; disc = {"near": [[0, 0] for _ in edges[:-1]], "far": [[0, 0] for _ in edges[:-1]]}
    rng.shuffle(P); P = P[:400]
    for i, (d1, s1) in enumerate(P):
        for d2, s2 in P[i + 1:]:
            lo, hi, slo, shi = (d1, d2, s1, s2) if d1 < d2 else (d2, d1, s2, s1)
            if hi / lo <= 1.0: continue
            zone = "near" if lo < MODEL["d_break_m"] else "far"
            b = next(j for j in range(len(edges) - 1) if edges[j] < hi / lo <= edges[j + 1])
            disc[zone][b][0] += slo > shi; disc[zone][b][1] += 1
    return {z: [round(100 * c / m, 1) if m else None for c, m in v] for z, v in disc.items()}


def main():
    out = {"noise": NOISE, "model": MODEL}
    print("validation on the real rigs"); out["validate"] = {f"{s:g}": validate_on_real_rigs(scale=s) for s in (1.0, 1.5)}
    for s, v in out["validate"].items():
        for k, e in v.items(): print(f"  scale {s} {k:14} sim window {e['sim']['window']:5.1f} real {e['real']['window']:5.1f} | gap {e['sim']['gap_alone']:5.1f}/{e['real']['gap_alone']:5.1f} server {e['sim']['server']:5.1f}/{e['real']['server']:5.1f} orb {e['sim']['orb']:5.1f}/{e['real']['orb']:5.1f} tree {e['sim']['tree']:5.1f}/{e['real']['tree']:5.1f}")
    out["ordering"] = {"sim": ordering_curve(), "real": R["ordering"]}
    print("ordering sim near", out["ordering"]["sim"]["near"]); print("ordering real near", [b["correct_pct"] for b in R["ordering"]["near"]])

    dt, T = 0.2, 120.0; F = int(T / dt); W = H = 10.0; WW = 8.0
    # --- E1: 100 walkers, no built structure
    print("E1 walkers"); out["walkers"] = {}
    for label, k, floor in (("server k10 floor220", 10, 220), ("orb k6 no floor", 6, 0), ("k10 no floor", 10, 0), ("all pairs, floor220", 99, 220)):
        rng = np.random.default_rng(10); radio = Radio(100, rng); mot = Walkers(100, WW, WW, rng)
        rec = run(mot, radio, F, dt, k=k, floor=floor, hold=6.0, smooth_cut=(floor > 0), record={F - 1} if label.startswith("server") else None)
        out["walkers"][label] = {"summary": summarise(rec, keys=("ari_datum", "exact_datum", "clusters", "datum_clusters", "cut", "stability")), "series": [{kk: r[kk] for kk in ("t", "clusters", "datum_clusters", "cut", "ari_datum", "stability")} for r in rec],
                                 "sizes": dict(Counter(v for r in rec if "labels" in r for v in Counter(r["labels"]).values()))}
        if "positions" in rec[-1]: out["walkers"][label]["snapshot"] = {kk: rec[-1][kk] for kk in ("positions", "labels", "datum_labels")}
        print(f"  {label:22} {out['walkers'][label]['summary']}")
    # cluster size distribution for the server run from every 10th frame, needs labels: recompute cheaply
    # --- E2: the resolution map. Rigid groups with neighbour spacing s_w, centres walking, so the
    # smallest between-group gap varies frame by frame. Scored by whether any cut, the server, the
    # orb and the tree selector recover the built groups, binned by that gap.
    print("E2 resolution map"); out["resolution"] = {}
    for scale in (1.0, 1.5):
        out["resolution"][f"{scale:g}"] = {}
        for s_w in (0.07, 0.10, 0.15, 0.20, 0.30):
            rows = []
            for seed in range(3):
                rng = np.random.default_rng(100 + seed); radio = Radio(100, rng, scale=scale); mot = Groups(100, W, H, rng, n_groups=12, s_w=s_w)
                rows += run(mot, radio, F, dt, k=10, floor=220, truth=mot.group, orb_too=True)
            out["resolution"][f"{scale:g}"][f"{s_w:g}"] = [{kk: r[kk] for kk in ("sep_between_m", "win_lo", "win_hi", "exact_truth", "ari_truth", "orb_exact", "tree_exact", "clusters", "cut")} for r in rows]
            ex = 100 * sum(r["exact_truth"] for r in rows) / len(rows); w = 100 * sum(r["win_hi"] > r["win_lo"] for r in rows) / len(rows)
            print(f"  scale {scale} s_w {s_w}: window exists {w:5.1f}%  server exact {ex:5.1f}%  orb {100 * sum(r['orb_exact'] for r in rows) / len(rows):5.1f}%  tree {100 * sum(r['tree_exact'] for r in rows) / len(rows):5.1f}%  ari {st.mean(r['ari_truth'] for r in rows):.3f}")
    # --- E3: parameter sweeps on the group scenario (r_w 0.12)
    print("E3 sweeps"); out["sweeps"] = {}
    def sweep(name, values, make):
        out["sweeps"][name] = []
        for v in values:
            rng = np.random.default_rng(200); cfg = make(v, rng)
            rec = run(cfg["motion"], cfg["radio"], int(60 / dt), dt, k=cfg.get("k", 10), floor=cfg.get("floor", 220), hold=cfg.get("hold", 6.0), truth=cfg["motion"].group)
            s = summarise(rec, keys=("ari_truth", "exact_truth", "ari_datum", "clusters", "stability")); s["window_pct"] = round(100 * sum(r["win_hi"] > r["win_lo"] for r in rec) / len(rec), 1)
            s["value"] = v; out["sweeps"][name].append(s); print(f"  {name} = {v}: {s}")
    sweep("noise_scale", [0.0, 0.5, 1.0, 1.5, 2.0], lambda v, rng: {"motion": Groups(100, W, H, rng, 12), "radio": Radio(100, rng, scale=v)})
    sweep("neighbours_k", [3, 6, 10, 15, 25], lambda v, rng: {"motion": Groups(100, W, H, rng, 12), "radio": Radio(100, rng), "k": v})
    sweep("floor", [0, 200, 220, 235], lambda v, rng: {"motion": Groups(100, W, H, rng, 12), "radio": Radio(100, rng), "floor": v})
    sweep("gain", [2.55, 3.0, 3.5, 4.0], lambda v, rng: {"motion": Groups(100, W, H, rng, 12), "radio": Radio(100, rng, g=v)})
    sweep("n_orbs", [20, 50, 100], lambda v, rng: {"motion": Groups(v, W, H, rng, max(3, v // 8)), "radio": Radio(v, rng)})
    sweep("n_groups_of_100", [4, 8, 12, 20, 33], lambda v, rng: {"motion": Groups(100, W, H, rng, v), "radio": Radio(100, rng)})
    sweep("hold_s", [0.0, 2.0, 6.0, 12.0], lambda v, rng: {"motion": Groups(100, W, H, rng, 12), "radio": Radio(100, rng), "hold": v})
    json.dump(out, open(os.path.join(OUT, "sim.json"), "w"))
    print("wrote sim.json")


if __name__ == "__main__":
    main()
