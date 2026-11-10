#!/usr/bin/env python3
"""orb_sim_k100.py -- 100 simulated orbs, neighbours reported swept from 2 to 99 (99 = every pair).
Twelve moving groups of touching orbs (0.07 m) in a 10 x 10 m arena, calibrated noise, the same model as the
resolution map (orb_sim.py E2). Answers one question for a fleet four times the real one: how many neighbours must
each orb report before a correct cut exists, and before each selector finds it. Writes METRIC_DATUM/sim_k100.json and
figs/sim6_k100.png (22-orb panel from sim_k22.json beside the 100-orb panel).

    python3 tools/orb_sim_k100.py [--rerun] [--frames F] [--seeds S]
"""
import json, os, statistics as st, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from metric_datum_lib import D
from orb_sim import Radio, Groups, run

OUT = os.path.join(D, "METRIC_DATUM"); FIG = os.path.join(OUT, "figs")
INK, INK2, GRID, NEUTRAL = "#0b0b0b", "#52514e", "#e6e5e0", "#c9c8c2"; BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8, "axes.edgecolor": NEUTRAL, "axes.linewidth": 0.6, "axes.labelcolor": INK2,
                     "xtick.color": INK2, "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False, "text.color": INK,
                     "axes.titlesize": 8.5, "axes.titleweight": "bold", "axes.titlelocation": "left", "figure.dpi": 200, "savefig.dpi": 200,
                     "savefig.bbox": "tight", "savefig.facecolor": "white", "legend.frameon": False})
N, W, DT = 100, 10.0, 0.2
KS = [2, 3, 4, 5, 6, 8, 10, 12, 15, 20, 25, 30, 40, 50, 70, 99]


def point(k, seed, frames):
    rng = np.random.default_rng(700 + seed); radio = Radio(N, rng); mot = Groups(N, W, W, rng, n_groups=12, s_w=0.07)
    rec = run(mot, radio, frames, DT, k=k, floor=220, truth=mot.group)
    rng = np.random.default_rng(700 + seed); radio = Radio(N, rng); mot = Groups(N, W, W, rng, n_groups=12, s_w=0.07)
    rec2 = run(mot, radio, frames, DT, k=k, floor=0, smooth_cut=False, truth=mot.group)
    n = len(rec)
    return {"window": 100 * sum(r["win_hi"] > r["win_lo"] for r in rec) / n, "server": 100 * sum(r["exact_truth"] for r in rec) / n,
            "server_ari": st.mean(r["ari_truth"] for r in rec), "gap_alone": 100 * sum(r["exact_truth"] for r in rec2) / n,
            "gap_alone_ari": st.mean(r["ari_truth"] for r in rec2), "tree": 100 * sum(r["tree_exact"] for r in rec) / n,
            "window_width": st.mean(r["win_hi"] - r["win_lo"] for r in rec)}


def main():
    args = sys.argv[1:]; frames = int(args[args.index("--frames") + 1]) if "--frames" in args else 150
    seeds = int(args[args.index("--seeds") + 1]) if "--seeds" in args else 2
    path = os.path.join(OUT, "sim_k100.json")
    if os.path.exists(path) and "--rerun" not in args: return figure(json.load(open(path)))
    rows = []
    for k in KS:
        t0 = time.time(); pts = [point(k, s, frames) for s in range(seeds)]
        agg = {m: round(st.mean(p[m] for p in pts), 2) for m in pts[0]}; agg["k"] = k; rows.append(agg)
        print(f"k={k:2d}: window {agg['window']:5.1f}% width {agg['window_width']:5.1f}  server {agg['server']:5.1f}%  gap alone {agg['gap_alone']:5.1f}%  tree {agg['tree']:5.1f}%  ({time.time() - t0:.0f} s)", flush=True)
        json.dump({"n_orbs": N, "groups": 12, "spacing_m": 0.07, "arena_m": W, "frames": frames, "seeds": seeds, "rows": rows}, open(path, "w"), indent=1)
    figure(json.load(open(path)))


def figure(out):
    k22 = json.load(open(os.path.join(OUT, "sim_k22.json")))["s_w 0.07, noise x1"]
    fig, axs = plt.subplots(1, 2, figsize=(7.1, 2.9), sharey=True)
    for ax, rows, title, marks in ((axs[0], k22, "22 orbs in six moving groups", (6, 10)), (axs[1], out["rows"], f"{out['n_orbs']} orbs in {out['groups']} moving groups", (6, 10))):
        k = [r["k"] for r in rows]
        ax.plot(k, [r["window"] for r in rows], color=AQUA, lw=1.8, label="a correct cut exists")
        ax.plot(k, [r["server"] for r in rows], color=BLUE, lw=1.8, label="server exactly right (floor 220, cut smoothing)")
        ax.plot(k, [r["gap_alone"] for r in rows], color=ORANGE, lw=1.8, label="gap rule alone, no floor")
        ax.plot(k, [r["tree"] for r in rows], color=INK2, lw=1.0, ls=(0, (3, 2)), label="tree selector")
        for m, lab in zip(marks, ("orb", "server")):
            ax.axvline(m, color=NEUTRAL, lw=0.8); ax.text(m, 103, lab, ha="center", fontsize=7, color=INK2)
        ax.set_xscale("log"); ax.set_xticks([2, 3, 5, 10, 20, 50, 100]); ax.set_xticklabels(["2", "3", "5", "10", "20", "50", "100"])
        ax.set_xlim(1.8, 110); ax.set_ylim(-3, 110); ax.set_title(title); ax.grid(color=GRID, lw=0.6); ax.set_axisbelow(True)
        ax.set_xlabel("neighbours each orb reports")
    axs[0].set_ylabel("frames (%)")
    h, l = axs[0].get_legend_handles_labels()
    fig.suptitle("How many neighbours an orb must report, at two fleet sizes", x=0.01, ha="left", fontsize=9, fontweight="bold")
    fig.tight_layout(rect=(0, 0.12, 1, 1)); fig.legend(h, l, loc="lower center", ncol=4, fontsize=6.8, bbox_to_anchor=(0.5, 0.0), columnspacing=1.0, handletextpad=0.5)
    fig.savefig(os.path.join(FIG, "sim6_k100.png")); plt.close(fig); print("wrote figs/sim6_k100.png")


if __name__ == "__main__":
    main()
