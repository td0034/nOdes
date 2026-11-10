#!/usr/bin/env python3
"""t0_orb_offsets.py -- T0: does per-orb calibration help the clusterer?  (2026-10-19)

A global offset and gain on RSSI cannot change the clustering (it only sees the order of pair
values).  Per-orb offsets can.  So: fit each orb's receive offset r_i and transmit offset t_j
on the rigs whose every orb position was MEASURED and which were captured unclipped (the two
graduated lines and the anchor rig), with the fitted two-slope curve as the distance term:

    s_ij  (i's report of j, units at g = 2.55)  =  f(d_ij) + r_i + t_j + noise

then subtract the fitted offsets from every report in the eight clump captures (a different
set of rigs, so the test is not circular), and re-score against the metric datum exactly as
metric_datum.py does: the window, and frames exactly right for the gap rule alone, the server
replayed, the orb alone and the tree selector.  A symmetric one-offset-per-orb model (a_i, as
the simulator assumes) is fitted and tested too.

    python3 tools/t0_orb_offsets.py      # writes METRIC_DATUM/t0_offsets.json and figs/fig_t0.png
"""
import json, math, os, statistics as st, sys
from collections import defaultdict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from metric_datum_lib import D, symmetrise, distances
from metric_datum_rigs import rigs
import metric_datum as MD
from metric_datum import Target, run, window, model_strength, K_SERVER, K_ORB, FLOOR_DEPLOYED, MAXF

OUT = os.path.join(D, "METRIC_DATUM"); FIG = os.path.join(OUT, "figs")
R0 = json.load(open(os.path.join(OUT, "datum.json"))); MODEL = R0["radio_model"]
CLUMP = ["e1_wide_A", "e1_wide_B", "e1_wide_C", "spiral_wide", "e1_near_A", "e1_near_B", "e1_near_C", "spiral_tight"]
FIT = ["line_full", "line_contact", "e7"]          # measured per orb, captured unclipped at g = 2.55


def load(r):
    meta, frames = r["loader"](r["cap"])
    frames = [f for f in frames if set(f["orbs"]) == set(r["pos"])]
    for i, f in enumerate(frames): f["_i"] = i; f["_close"] = {}
    step = max(1, len(frames) // MAXF); r["frames"] = frames[::step][:MAXF]; r["all"] = frames; r["_ema"] = {}
    r["target"] = Target(r)
    return r


def residuals(r):
    """median residual of every DIRECTED report against the fitted curve, in units at g = 2.55."""
    dist = distances(r["pos"]); acc = defaultdict(list)
    for f in r["frames"]:
        for a, rep in f["directed"].items():
            for b, v in rep.items():
                if v <= 0 or v >= 255 or b not in r["pos"] or a not in r["pos"]: continue
                d = dist[(a, b) if (a, b) in dist else (b, a)]
                acc[(a, b)].append(v * 2.55 / r["g"] - model_strength(d, MODEL))
    return {k: st.median(v) for k, v in acc.items() if len(v) >= 0.5 * len(r["frames"])}


def fit(res_by_rig, orbs, model="rxtx"):
    """least squares: resid_ij = r_i + t_j (+ one intercept per rig, so a rig-wide day offset is not
    read as orb offsets).  model='sym': resid_ij = a_i + a_j."""
    idx = {s: i for i, s in enumerate(orbs)}; n = len(orbs); rows, y = [], []
    rig_keys = list(res_by_rig)
    for ri, key in enumerate(rig_keys):
        for (a, b), v in res_by_rig[key].items():
            if a not in idx or b not in idx: continue
            row = np.zeros((2 * n if model == "rxtx" else n) + len(rig_keys))
            if model == "rxtx": row[idx[a]] = 1; row[n + idx[b]] = 1
            else: row[idx[a]] += 1; row[idx[b]] += 1
            row[-len(rig_keys) + ri] = 1; rows.append(row); y.append(v)
    X = np.array(rows); y = np.array(y)
    sol = np.linalg.lstsq(X, y, rcond=None)[0]
    if model == "rxtx":
        rx, tx = sol[:n], sol[n:2 * n]; rx -= rx.mean(); tx -= tx.mean()
        off = {"rx": {s: float(rx[i]) for s, i in idx.items()}, "tx": {s: float(tx[i]) for s, i in idx.items()}}
    else:
        a = sol[:n]; a -= a.mean(); off = {"sym": {s: float(a[i]) for s, i in idx.items()}}
    pred = X @ sol
    return off, float(np.sqrt(np.mean(y ** 2))), float(np.sqrt(np.mean((y - pred) ** 2)))


def correction(off, a, b):
    """what to subtract from a's report of b, units at g = 2.55"""
    if "sym" in off: return off["sym"].get(a, 0.0) + off["sym"].get(b, 0.0)
    return off["rx"].get(a, 0.0) + off["tx"].get(b, 0.0)


def corrected(r, off):
    """a copy of the rig with every report shifted by its fitted offsets (scaled to the captured gain)."""
    g = r["g"]
    def fix(f):
        d = {a: {b: max(0.0, v - correction(off, a, b) * g / 2.55) for b, v in rep.items()} for a, rep in f["directed"].items()}
        return dict(f, directed=d, _close={})
    allf = [fix(f) for f in r["all"]]
    for i, f in enumerate(allf): f["_i"] = i
    step = max(1, len(allf) // MAXF)
    return dict(r, all=allf, frames=allf[::step][:MAXF], _ema={})


def score(r):
    tg = r["target"]; fr = r["frames"]; gain3 = None if r["g"] == 3.0 else (r["g"], 3.0)
    w = window(fr, tg.intended, gain3)
    return {"window_width": w["width"], "window_pct": w["frames_with_window_pct"], "between_max": w["between_max"], "within_min": w["within_min"],
            "gap_rule": run(r, tg, gain=gain3, k=K_SERVER, floor=0)["exact_pct"],
            "server": run(r, tg, gain=gain3, k=K_SERVER, floor=FLOOR_DEPLOYED, smooth=True)["exact_pct"],
            "orb": run(r, tg, gain=gain3, k=K_ORB, floor=0)["exact_pct"],
            "tree": run(r, tg, gain=gain3, selector="tree")["exact_pct"]}


def main():
    allr = {r["key"]: r for r in rigs()}
    fitr = {k: load(allr[k]) for k in FIT}
    res = {k: residuals(fitr[k]) for k in FIT}
    orbs = sorted({s for k in FIT for pair in res[k] for s in pair})
    out = {"fit_rigs": FIT, "orbs_fitted": len(orbs), "units": "strength units at g = 2.55; 2.55 units = 1 dB"}
    for model in ("rxtx", "sym"):
        off, rms0, rms1 = fit(res, orbs, model)
        out[model] = {"offsets": off, "rms_before": rms0, "rms_after": rms1,
                      "sd": {k: float(np.std(list(v.values()))) for k, v in off.items()}}
        # hold-out: fit on two rigs, test the residual reduction on the third
        cv = {}
        for hold in FIT:
            o2, _, _ = fit({k: res[k] for k in FIT if k != hold}, orbs, model)
            y = np.array(list(res[hold].values())); keys = list(res[hold])
            pred = np.array([correction(o2, a, b) for a, b in keys])
            cv[hold] = {"rms_before": float(np.sqrt(np.mean((y - y.mean()) ** 2))), "rms_after": float(np.sqrt(np.mean((y - y.mean() - (pred - pred.mean())) ** 2)))}
        out[model]["holdout"] = cv
        print(f"{model}: offsets SD {out[model]['sd']}  rms {rms0:.2f} -> {rms1:.2f}  holdout {[(h, round(c['rms_before'],2), round(c['rms_after'],2)) for h, c in cv.items()]}")
    # the clump captures, before and after
    out["clumps"] = {}
    for key in CLUMP:
        r = load(allr[key]); miss = [s for s in r["pos"] if s not in orbs]
        row = {"orbs_without_offset": miss, "raw": score(r)}
        for model in ("rxtx", "sym"):
            row[model] = score(corrected(r, out[model]["offsets"]))
        out["clumps"][key] = row
        print(f"{key:14s} window {row['raw']['window_width']:5.1f} -> {row['rxtx']['window_width']:5.1f} (sym {row['sym']['window_width']:5.1f})"
              f"  gap {row['raw']['gap_rule']:5.1f} -> {row['rxtx']['gap_rule']:5.1f}  server {row['raw']['server']:5.1f} -> {row['rxtx']['server']:5.1f}"
              f"  orb {row['raw']['orb']:5.1f} -> {row['rxtx']['orb']:5.1f}  tree {row['raw']['tree']:5.1f} -> {row['rxtx']['tree']:5.1f}  missing {len(miss)}")
    json.dump(out, open(os.path.join(OUT, "t0_offsets.json"), "w"), indent=1)
    # figure
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    INK, INK2, GRID, NEUTRAL = "#0b0b0b", "#52514e", "#e6e5e0", "#c9c8c2"; BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8, "axes.edgecolor": NEUTRAL, "axes.linewidth": 0.6, "axes.labelcolor": INK2,
                         "xtick.color": INK2, "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False, "text.color": INK,
                         "axes.titlesize": 8.5, "axes.titleweight": "bold", "axes.titlelocation": "left", "figure.dpi": 200, "savefig.dpi": 200,
                         "savefig.bbox": "tight", "savefig.facecolor": "white", "legend.frameon": False})
    fig, axs = plt.subplots(1, 2, figsize=(7.4, 2.7), gridspec_kw={"width_ratios": [1, 1.3], "wspace": 0.42})
    ax = axs[0]; o = out["rxtx"]["offsets"]; ss = sorted(orbs, key=lambda s: o["rx"][s] + o["tx"][s]); x = np.arange(len(ss))
    ax.bar(x - 0.2, [o["rx"][s] / 2.55 for s in ss], 0.4, color=BLUE, label="receive"); ax.bar(x + 0.2, [o["tx"][s] / 2.55 for s in ss], 0.4, color=ORANGE, label="transmit")
    ax.set_xticks(x); ax.set_xticklabels(ss, rotation=90, fontsize=5.5); ax.set_ylim(min(o["rx"][s_] for s_ in ss + [""] if s_)/2.55 - 0.5 if False else None, None); ax.set_ylabel("fitted offset (dB)"); ax.set_title("Per-orb offsets (fitted on the measured rigs)"); ax.legend(fontsize=7)
    ax.grid(axis="y", color=GRID, lw=0.6); ax.set_axisbelow(True)
    ax = axs[1]; NAME = {"e1_wide_A": "3 m sq A", "e1_wide_B": "3 m sq B", "e1_wide_C": "3 m sq C", "spiral_wide": "wide spiral", "e1_near_A": "close A", "e1_near_B": "close B", "e1_near_C": "close C", "spiral_tight": "tight spiral"}
    y = np.arange(len(CLUMP))
    for i, (lab, col, key) in enumerate((("window width", AQUA, "window_width"), ("gap rule exact %", BLUE, "gap_rule"), ("orb alone exact %", ORANGE, "orb"))):
        ax.barh(y + (i - 1) * 0.27, [out["clumps"][k]["raw"][key] for k in CLUMP], 0.25, color=col, alpha=0.35)
        ax.barh(y + (i - 1) * 0.27, [out["clumps"][k]["rxtx"][key] for k in CLUMP], 0.25, color="none", edgecolor=col, lw=1.2, label=lab + " (outline: corrected)")
    ax.set_yticks(y); ax.set_yticklabels([NAME[k] for k in CLUMP]); ax.invert_yaxis(); ax.set_xlabel("units or %"); ax.set_title("Clump captures: raw (filled), corrected (outline)")
    ax.legend(fontsize=6.5, loc="lower right"); ax.grid(axis="x", color=GRID, lw=0.6); ax.set_axisbelow(True)
    fig.savefig(os.path.join(FIG, "fig_t0.png")); print("wrote", os.path.join(OUT, "t0_offsets.json"), "and figs/fig_t0.png")


if __name__ == "__main__":
    main()
