#!/usr/bin/env python3
"""orb_sim_k22.py -- 22 simulated orbs, neighbours reported swept from 2 to 21 (21 = every pair).
Six moving groups of touching orbs (0.07 m) or near-touching (0.10 m), in a 6 x 6 m arena like the
real one, at calibrated noise and at 1.5 x. Three seeds x 300 frames per point.

    python3 tools/orb_sim_k22.py     # writes METRIC_DATUM/sim_k22.json and figs/sim5_k22.png
"""
import json, os, statistics as st, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from metric_datum_lib import D
from orb_sim import Radio, Groups, run

OUT = os.path.join(D, "METRIC_DATUM"); FIG = os.path.join(OUT, "figs")
R = json.load(open(os.path.join(OUT, "datum.json")))
INK, INK2, GRID, NEUTRAL = "#0b0b0b", "#52514e", "#e6e5e0", "#c9c8c2"; BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8, "axes.edgecolor": NEUTRAL, "axes.linewidth": 0.6, "axes.labelcolor": INK2,
                     "xtick.color": INK2, "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False, "text.color": INK,
                     "axes.titlesize": 8.5, "axes.titleweight": "bold", "axes.titlelocation": "left", "figure.dpi": 200, "savefig.dpi": 200,
                     "savefig.bbox": "tight", "savefig.facecolor": "white", "legend.frameon": False})
N, W, DT, FRAMES, SEEDS = 22, 6.0, 0.2, 300, 3
KS = list(range(2, 22))


def point(k, s_w, scale, seed):
    rng = np.random.default_rng(500 + seed); radio = Radio(N, rng, scale=scale); mot = Groups(N, W, W, rng, n_groups=6, s_w=s_w)
    rec = run(mot, radio, FRAMES, DT, k=k, floor=220, truth=mot.group, orb_too=False)
    # the orb's own selector (no floor, no smoothing) at this k, and the tree selector, from the same frames
    rng = np.random.default_rng(500 + seed); radio = Radio(N, rng, scale=scale); mot = Groups(N, W, W, rng, n_groups=6, s_w=s_w)
    rec2 = run(mot, radio, FRAMES, DT, k=k, floor=0, smooth_cut=False, truth=mot.group)
    n = len(rec)
    return {"window": 100 * sum(r["win_hi"] > r["win_lo"] for r in rec) / n, "server": 100 * sum(r["exact_truth"] for r in rec) / n,
            "server_ari": st.mean(r["ari_truth"] for r in rec), "gap_alone": 100 * sum(r["exact_truth"] for r in rec2) / n,
            "gap_alone_ari": st.mean(r["ari_truth"] for r in rec2), "tree": 100 * sum(r["tree_exact"] for r in rec) / n,
            "window_width": st.mean(r["win_hi"] - r["win_lo"] for r in rec), "stability": st.mean(r["stability"] for r in rec2 if r["stability"] is not None)}


def main():
    if os.path.exists(os.path.join(OUT, "sim_k22.json")) and "--rerun" not in sys.argv:
        out = json.load(open(os.path.join(OUT, "sim_k22.json"))); return figure(out)
    out = {}
    for s_w in (0.07, 0.10):
        for scale in (1.0, 1.5):
            key = f"s_w {s_w:g}, noise x{scale:g}"; out[key] = []
            for k in KS:
                pts = [point(k, s_w, scale, s) for s in range(SEEDS)]
                agg = {m: round(st.mean(p[m] for p in pts), 2) for m in pts[0]}; agg["k"] = k; out[key].append(agg)
                print(f"{key} k={k:2d}: window {agg['window']:5.1f}% width {agg['window_width']:5.1f}  server {agg['server']:5.1f}%  gap alone {agg['gap_alone']:5.1f}%  tree {agg['tree']:5.1f}%  ari srv {agg['server_ari']:.3f} gap {agg['gap_alone_ari']:.3f}  stab {agg['stability']:.3f}")
    json.dump(out, open(os.path.join(OUT, "sim_k22.json"), "w"), indent=1); figure(out)


def figure(out):
    # ---- figure: four panels (one per scenario); real 18- to 21-orb rigs overlaid on the touching panels
    real = {"Close pairs (real, 18 orbs)": ["e1_near_A", "e1_near_B", "e1_near_C"], "3 m square (real, 18 orbs)": ["e1_wide_A", "e1_wide_B", "e1_wide_C"],
            "Spirals (real, 21 orbs)": ["spiral_tight", "spiral_wide"]}
    fig, axs = plt.subplots(2, 2, figsize=(7.1, 5.2), sharex=True, sharey=True)
    for ax, (key, rows) in zip(axs.flat, out.items()):
        k = [r["k"] for r in rows]
        ax.plot(k, [r["window"] for r in rows], color=AQUA, lw=1.8, label="a correct cut exists")
        ax.plot(k, [r["server"] for r in rows], color=BLUE, lw=1.8, label="server exactly right (floor 220, smoothed)")
        ax.plot(k, [r["gap_alone"] for r in rows], color=ORANGE, lw=1.8, label="gap rule alone (as on the orb)")
        ax.plot(k, [r["tree"] for r in rows], color=INK2, lw=1.0, ls=(0, (3, 2)), label="tree selector (exploratory)")
        if key.startswith("s_w 0.07") and key.endswith("x1"):
            for (name, keys), mk in zip(real.items(), ("o", "s", "D")):
                kk = list(range(2, 11))
                ax.plot(kk, [100 * st.mean(R["rigs"][r]["k"][str(x)]["deployed"]["exact_pct"] for r in keys) / 100 for x in kk], mk, color=BLUE, ms=4, mfc="white", mew=1.0, label=f"{name}: server")
                ax.plot(kk, [st.mean(R["rigs"][r]["k"][str(x)]["no_floor"]["exact_pct"] for r in keys) for x in kk], mk, color=ORANGE, ms=4, mfc="white", mew=1.0, label=f"{name}: gap rule alone")
        ax.axvline(6, color=NEUTRAL, lw=0.8); ax.axvline(10, color=NEUTRAL, lw=0.8)
        ax.text(6, 103, "orb", ha="center", fontsize=7, color=INK2); ax.text(10, 103, "server", ha="center", fontsize=7, color=INK2)
        ax.set_title(key.replace("s_w", "spacing").replace("x1.5", "× 1.5").replace("x1", "× 1 (calibrated)")); ax.set_ylim(-3, 110); ax.set_xticks([2, 5, 10, 15, 21]); ax.grid(color=GRID, lw=0.6); ax.set_axisbelow(True)
    for ax in axs[1]: ax.set_xlabel("neighbours each orb reports (21 = every pair)")
    for ax in axs[:, 0]: ax.set_ylabel("frames (%)")
    h, l = axs[0][0].get_legend_handles_labels()
    fig.suptitle("22 orbs in six moving groups: what the number of reported neighbours does", x=0.01, ha="left", fontsize=9, fontweight="bold")
    fig.tight_layout(h_pad=1.4, w_pad=1.0, rect=(0, 0.1, 1, 1))
    fig.legend(h, l, loc="lower center", ncol=3, fontsize=6.8, bbox_to_anchor=(0.5, 0.0), columnspacing=1.0, handletextpad=0.5)
    fig.savefig(os.path.join(FIG, "sim5_k22.png")); plt.close(fig)
    print("wrote sim_k22.json and figs/sim5_k22.png")


if __name__ == "__main__":
    main()
