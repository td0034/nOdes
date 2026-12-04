#!/usr/bin/env python3
"""metric_datum_figs.py -- figures for the metric-datum report, from METRIC_DATUM/datum.json.

    python3 tools/metric_datum_figs.py     # writes METRIC_DATUM/figs/*.png and figs/extra.json
"""
import json, math, os, statistics as st, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle
from metric_datum_lib import D, adaptive_cut, symmetrise, ORB_D
from metric_datum_rigs import rigs

OUT = os.path.join(D, "METRIC_DATUM"); FIG = os.path.join(OUT, "figs"); os.makedirs(FIG, exist_ok=True)
R = json.load(open(os.path.join(OUT, "datum.json")))
INK, INK2, GRID, NEUTRAL = "#0b0b0b", "#52514e", "#e6e5e0", "#c9c8c2"
BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"          # documented palette slots 1-3 (validated all-pairs)
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8, "axes.edgecolor": NEUTRAL, "axes.linewidth": 0.6,
                     "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2, "xtick.major.width": 0.6,
                     "ytick.major.width": 0.6, "axes.spines.top": False, "axes.spines.right": False, "text.color": INK,
                     "axes.titlesize": 8.5, "axes.titleweight": "bold", "axes.titlelocation": "left", "figure.dpi": 200,
                     "savefig.dpi": 320, "savefig.bbox": "tight", "savefig.facecolor": "white", "legend.frameon": False})
MODEL = R["radio_model"]
def to_m(T): return MODEL["d_break_m"] * 10 ** ((MODEL["a"] - T * 2.55 / 3) / (MODEL["b_near"] if T * 2.55 / 3 > MODEL["a"] else MODEL["b_far"]))
def grid(ax, axis="y"): ax.grid(axis=axis, color=GRID, lw=0.6); ax.set_axisbelow(True)
CLASSES = [("Close pairs", ["e1_near_A", "e1_near_B", "e1_near_C"]), ("Tight spiral", ["spiral_tight"]),
           ("Wide spiral", ["spiral_wide"]), ("3 m square", ["e1_wide_A", "e1_wide_B", "e1_wide_C"])]
extra = {}


# ---------------------------------------------------------------- fig 1: the algorithm on one real frame
def fig_algorithm():
    RG = {r["key"]: r for r in rigs()}
    fig, axs = plt.subplots(1, 2, figsize=(7.1, 2.9), sharey=True)
    for ax, key, title in zip(axs, ("e1_wide_A", "spiral_tight"), ("Four groups on the 3 m square", "Six groups on the tight spiral")):
        r = RG[key]; _, frames = r["loader"](r["cap"]); f = frames[len(frames) // 2]
        close = symmetrise(f["orbs"], f["directed"], k=10)
        vals = sorted(close.items(), key=lambda kv: kv[1]); n = len(vals)
        same = [r["intended"][a] == r["intended"][b] for (a, b), _ in vals]
        lo = max(c for ((a, b), c), s in zip(vals, same) if not s)
        w = R["rigs"][key]["window"]["deployed_gain"]
        ax.axhspan(w["all_frames_lo"], w["all_frames_hi"], color=AQUA, alpha=0.16, lw=0)
        ax.scatter([i for i, s in enumerate(same) if not s], [v for (_, v), s in zip(vals, same) if not s], s=9, color=ORANGE, lw=0, label="pair in different built groups")
        ax.scatter([i for i, s in enumerate(same) if s], [v for (_, v), s in zip(vals, same) if s], s=9, color=BLUE, lw=0, label="pair in the same built group")
        cut = adaptive_cut(close.values())
        ax.axhline(cut, color=INK, lw=1.0); ax.axvline(n // 2, color=NEUTRAL, lw=0.8)
        ax.text(1, cut - 2.5, f"cut chosen by the gap rule: {cut:.0f}", fontsize=7.5, color=INK, va="top")
        ax.text(n // 2 + 2, 122, "gap search\nstarts here", fontsize=7, color=INK2, va="bottom")
        ax.text(1, (w["all_frames_lo"] + w["all_frames_hi"]) / 2, "cuts that return\nthe built groups", fontsize=7.5, color="#0e7a55", ha="left", va="center")
        ax.set_title(title); ax.set_xlabel("pairs of orbs, sorted weakest to strongest"); grid(ax)
        ax.set_ylim(120, 262); ax.set_xlim(-3, n + 2)
    axs[0].set_ylabel("pair strength (0 to 255)")
    fig.legend(*axs[0].get_legend_handles_labels(), loc="lower center", ncol=2, fontsize=7.5, handletextpad=0.2, bbox_to_anchor=(0.5, -0.05))
    fig.tight_layout(w_pad=1.2); fig.savefig(os.path.join(FIG, "fig1_algorithm.png")); plt.close(fig)


# ---------------------------------------------------------------- fig 2: the rigs to scale, with the metric clusters
def fig_rigs():
    show = [("line_full", "Graduated line (21)"), ("e7", "Anchor rig (13)"), ("e1_near_A", "Close pairs (18)"),
            ("e1_wide_A", "3 m square (18)"), ("spiral_tight", "Tight spiral (21)"), ("spiral_wide", "Wide spiral (21)")]
    PHOTO = {"line_full": "line of orbs - left most orbs touching, increasing in separation as we move across to the right of the line.jpeg",
             "e7": "anchor_rig_photo-back speaker in the near filed, left speaker on the left, right on right side, with orbs spaced between.jpeg",
             "e1_near_A": "near.jpeg", "e1_wide_A": "far.jpeg", "spiral_tight": "better spiral 0.5m radius.jpeg", "spiral_wide": "1m radius spiral rig.jpeg"}
    fig, grid4 = plt.subplots(4, 3, figsize=(7.1, 8.6), gridspec_kw={"height_ratios": [1, 0.78, 1, 0.78]})
    axs = [grid4[0][0], grid4[0][1], grid4[0][2], grid4[2][0], grid4[2][1], grid4[2][2]]
    paxs = [grid4[1][0], grid4[1][1], grid4[1][2], grid4[3][0], grid4[3][1], grid4[3][2]]
    for pax, (key, title) in zip(paxs, show):
        im = plt.imread(os.path.join(D, "photos", PHOTO[key])); h, w = im.shape[:2]; c = int(w * 0.75)  # centre crop to 4:3 then show
        im = im[:, max(0, (w - int(h / 0.75)) // 2):][:, :int(h / 0.75)] if w / h > 4 / 3 else im
        pax.imshow(im); pax.set_xticks([]); pax.set_yticks([])
        for sp in pax.spines.values(): sp.set_visible(False)
    for ax, (key, title) in zip(axs, show):
        e = R["rigs"][key]; pos = e["pos"]; lab = e["true_distance"]["labels"]
        xs = [p[0] for p in pos.values()]; ys = [p[1] for p in pos.values()]
        span = max(max(xs) - min(xs), max(ys) - min(ys), 0.6); cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
        groups = {}
        for s, g in lab.items(): groups.setdefault(g, []).append(pos[s])
        if key != "line_full":
            for pts in groups.values():
                if len(pts) < 2: continue
                gx, gy = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
                rad = max(math.dist((gx, gy), p) for p in pts) + ORB_D * 0.9 + span * 0.012
                ax.add_patch(Circle((gx, gy), rad, fc=BLUE, ec="none", alpha=0.13))
        for (x, y) in pos.values(): ax.add_patch(Circle((x, y), max(ORB_D / 2, span * 0.011), fc=INK, ec="white", lw=0.3))
        pad = span * 0.14; ax.set_xlim(cx - span / 2 - pad, cx + span / 2 + pad); ax.set_ylim(cy - span / 2 - pad, cy + span / 2 + pad)
        ax.set_aspect("equal"); ax.set_xticks([]); ax.set_yticks([])
        for sp in ax.spines.values(): sp.set_visible(True); sp.set_color(GRID)
        bar = 1.0 if span > 2.5 else 0.5
        x0, y0 = cx - span / 2 - pad * 0.6, cy - span / 2 - pad * 0.55
        ax.plot([x0, x0 + bar], [y0, y0], color=INK, lw=1.2, solid_capstyle="butt"); ax.text(x0 + bar + span * 0.03, y0, f"{bar:g} m", ha="left", va="center", fontsize=7, color=INK2)
        n = e["true_distance"]["clusters"]
        sub = (f"built groups for any cut {e['metric_band_m'][0]:.2f} to {e['metric_band_m'][1]:.2f} m" if "metric_band_m" in e
               else ("no gap to find: one cluster" if n == 1 else f"{n} clusters at a 0.5 to 0.94 m cut"))
        ax.set_title(title); ax.text(0.0, -0.035, sub, transform=ax.transAxes, fontsize=7, color=INK2, va="top")
    fig.tight_layout(h_pad=1.2, w_pad=0.8); fig.savefig(os.path.join(FIG, "fig2_rigs.png")); plt.close(fig)


# ---------------------------------------------------------------- fig 3: RSSI as a stand-in for distance
def fig_proxy():
    fig, axs = plt.subplots(1, 2, figsize=(7.1, 2.9), gridspec_kw={"width_ratios": [1.25, 1]})
    ax = axs[0]
    P = [(x["d"], x["s"]) for k in ("line_full", "line_contact", "e7") for x in R["rigs"][k]["scatter"] if x["seen"] > 0.5]
    ax.scatter([d for d, _ in P], [s for _, s in P], s=7, color=BLUE, alpha=0.45, lw=0)
    ds = [0.06 * (8 / 0.06) ** (i / 200) for i in range(201)]
    ax.plot(ds, [MODEL["a"] - (MODEL["b_near"] if d < MODEL["d_break_m"] else MODEL["b_far"]) * math.log10(d / MODEL["d_break_m"]) for d in ds], color=INK, lw=1.4)
    ax.axvline(MODEL["d_break_m"], color=NEUTRAL, lw=0.8)
    ax.text(MODEL["d_break_m"] * 1.08, 222, f"{MODEL['d_break_m']:.2f} m", fontsize=7.5, color=INK2)
    ax.text(0.068, 150, "steep: strength\nfollows distance", fontsize=7.5, color=INK2, va="top"); ax.text(1.1, 175, "flat: strength says\nonly 'not close'", fontsize=7.5, color=INK2)
    ax.set_xscale("log"); ax.set_xlim(0.06, 8); ax.set_xticks([0.07, 0.15, 0.3, 0.56, 1, 2, 4, 8]); ax.set_xticklabels(["0.07", "0.15", "0.3", "0.56", "1", "2", "4", "8"]); ax.minorticks_off()
    ax.set_xlabel("true centre-to-centre distance (m)"); ax.set_ylabel("pair strength, unclipped")
    ax.set_title(f"Strength against measured distance, {len(P)} pairs"); grid(ax)
    ax = axs[1]; o = R["ordering"]; labels = ["1 to 1.1", "1.1 to 1.25", "1.25 to 1.5", "1.5 to 2", "2 to 3", "3 to 5", "5 to 10", "over 10"]
    x = list(range(len(labels)))
    for zone, col, name in (("near", BLUE, "closer pair under 0.56 m"), ("far", ORANGE, "both pairs beyond 0.56 m")):
        y = [b["correct_pct"] for b in o[zone]]
        ax.plot(x, y, color=col, lw=2, marker="o", ms=4.5, mec="white", mew=0.8, label=name)
        ax.text(x[-1] + 0.15, y[-1], f"{y[-1]:.0f}%", color=INK, fontsize=7.5, va="center")
    ax.axhline(50, color=NEUTRAL, lw=0.8); ax.text(len(x) - 0.2, 48.6, "chance", fontsize=7, color=INK2, va="top", ha="right")
    ax.set_xticks(x); ax.set_xticklabels(labels, rotation=40, ha="right"); ax.set_ylim(45, 102); ax.set_xlim(-0.4, len(x) - 0.1)
    ax.set_xlabel("how many times farther the farther pair is"); ax.set_ylabel("ranked the right way round (%)")
    ax.set_title("Does RSSI rank two pairs correctly?"); ax.legend(loc="upper left", fontsize=7, bbox_to_anchor=(0.0, 1.0), borderaxespad=0.1); grid(ax)
    fig.tight_layout(w_pad=1.5); fig.savefig(os.path.join(FIG, "fig3_proxy.png")); plt.close(fig)


# ---------------------------------------------------------------- fig 4: the window, and where each selector lands
def fig_window():
    keys = ["e1_wide_A", "e1_wide_B", "e1_wide_C", "spiral_wide", "e1_near_A", "e1_near_B", "e1_near_C", "spiral_tight"]
    names = {"e1_wide_A": "3 m square, pass A", "e1_wide_B": "3 m square, pass B", "e1_wide_C": "3 m square, pass C", "spiral_wide": "Wide spiral",
             "e1_near_A": "Close pairs, pass A", "e1_near_B": "Close pairs, pass B", "e1_near_C": "Close pairs, pass C", "spiral_tight": "Tight spiral"}
    fig, ax = plt.subplots(figsize=(7.1, 3.05))
    for i, k in enumerate(keys):
        e = R["rigs"][k]; w = e["window"]["deployed_gain"]; y = len(keys) - 1 - i
        ax.barh(y, w["within_min"] - w["between_max"], left=w["between_max"], height=0.5, color=AQUA, alpha=0.2, lw=0)
        ax.barh(y, w["all_frames_hi"] - w["all_frames_lo"], left=w["all_frames_lo"], height=0.5, color=AQUA, alpha=0.4, lw=0)
        for cfg, col, mk, dy in (("deployed", BLUE, "o", 0.13), ("orb_standalone", ORANGE, "D", -0.13)):
            c = e[cfg]
            ax.errorbar(c["cut"], y + dy, xerr=c["cut_sd"], fmt=mk, ms=5, color=col, mec="white", mew=0.8, elinewidth=1.2, capsize=0)
        ax.text(257.5, y + 0.13, f"{e.get('live_labels', e['deployed'])['exact_pct']:.0f}%", fontsize=7.5, color=INK, va="center")
        ax.text(266.5, y - 0.13, f"{e['orb_standalone']['exact_pct']:.0f}%", fontsize=7.5, color=INK, va="center")
    ax.text(257.5, len(keys) - 0.42, "server", fontsize=7, color=INK2); ax.text(266.5, len(keys) - 0.42, "orb", fontsize=7, color=INK2)
    ax.text(262, len(keys) + 0.05, "frames exactly right", fontsize=7, color=INK2, ha="center")
    ax.axvline(220, color=NEUTRAL, lw=0.8); ax.text(220.6, -0.85, "server floor 220", fontsize=7, color=INK2, va="bottom")
    ax.set_yticks(range(len(keys))); ax.set_yticklabels([names[k] for k in reversed(keys)]); ax.tick_params(axis="y", length=0, labelcolor=INK)
    ax.set_xlim(170, 275); ax.set_ylim(-0.9, len(keys) - 0.3); ax.set_xticks(range(170, 256, 10)); grid(ax, "x")
    ax.set_xlabel("threshold (pair strength)")
    ax.set_title("Thresholds that return the built groups, and the thresholds the swarm chose", pad=14)
    h = [plt.Rectangle((0, 0), 1, 1, color=AQUA, alpha=0.2, lw=0), plt.Rectangle((0, 0), 1, 1, color=AQUA, alpha=0.55, lw=0),
         plt.Line2D([], [], marker="o", color=BLUE, mec="white", lw=1.2, ms=5), plt.Line2D([], [], marker="D", color=ORANGE, mec="white", lw=1.2, ms=5)]
    ax.legend(h, ["thresholds that return the built groups on a typical frame", "on every frame", "threshold the server arrives at (mean, spread)", "threshold the orb chooses (mean, spread)"],
              loc="upper center", bbox_to_anchor=(0.42, -0.16), ncol=2, fontsize=7, handletextpad=0.4, columnspacing=1.2)
    fig.savefig(os.path.join(FIG, "fig4_window.png")); plt.close(fig)


# ---------------------------------------------------------------- fig 4b: each grouped rig, its photo and its window
def fig_window_rigs():
    """One row per grouped rig: the layout to scale with the built groups, the photo, and that rig's
    rows of the window figure (one bar per pass). Replaces fig4_window.png in the article."""
    from matplotlib.gridspec import GridSpec
    ROWS = [("e1_wide", "3 m square", "far.jpeg", "ABC"), ("spiral_wide", "Wide spiral", "1m radius spiral rig.jpeg", ""),
            ("e1_near", "Close pairs", "near.jpeg", "ABC"), ("spiral_tight", "Tight spiral", "better spiral 0.5m radius.jpeg", "")]
    fig = plt.figure(figsize=(7.1, 7.0))
    gs = GridSpec(len(ROWS), 3, figure=fig, width_ratios=[1, 1.33, 2.6], hspace=0.38, wspace=0.08,
                  left=0.01, right=0.89, top=0.91, bottom=0.12)
    fig.suptitle("Grouped rigs: thresholds that return the built groups, and the thresholds chosen by the swarm",
                 x=0.01, ha="left", fontsize=8.5, fontweight="bold")
    wax = None
    for row, (base, title, photo, passes) in enumerate(ROWS):
        keys = [f"{base}_{q}" for q in passes] if passes else [base]
        e0 = R["rigs"][keys[0]]
        # -- layout to scale (as fig_rigs)
        ax = fig.add_subplot(gs[row, 0]); pos = e0["pos"]; lab = e0["true_distance"]["labels"]
        xs = [q[0] for q in pos.values()]; ys = [q[1] for q in pos.values()]
        span = max(max(xs) - min(xs), max(ys) - min(ys), 0.6); cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
        groups = {}
        for sv, g in lab.items(): groups.setdefault(g, []).append(pos[sv])
        for pts in groups.values():
            if len(pts) < 2: continue
            gx, gy = sum(q[0] for q in pts) / len(pts), sum(q[1] for q in pts) / len(pts)
            rad = max(math.dist((gx, gy), q) for q in pts) + ORB_D * 0.9 + span * 0.012
            ax.add_patch(Circle((gx, gy), rad, fc=BLUE, ec="none", alpha=0.13))
        for (x, y) in pos.values(): ax.add_patch(Circle((x, y), max(ORB_D / 2, span * 0.011), fc=INK, ec="white", lw=0.3))
        pad = span * 0.14; ax.set_xlim(cx - span / 2 - pad, cx + span / 2 + pad); ax.set_ylim(cy - span / 2 - pad, cy + span / 2 + pad)
        ax.set_aspect("equal"); ax.set_xticks([]); ax.set_yticks([])
        for sp in ax.spines.values(): sp.set_visible(True); sp.set_color(GRID)
        bar = 1.0 if span > 2.5 else 0.5; x0, y0 = cx - span / 2 - pad * 0.6, cy - span / 2 - pad * 0.55
        ax.plot([x0, x0 + bar], [y0, y0], color=INK, lw=1.2, solid_capstyle="butt")
        ax.text(x0 + bar + span * 0.03, y0, f"{bar:g} m", ha="left", va="center", fontsize=6.5, color=INK2)
        ax.set_title(f"{title} ({len(pos)} orbs)", fontsize=8)
        # -- photo, centre-cropped to 4:3
        pax = fig.add_subplot(gs[row, 1]); im = plt.imread(os.path.join(D, "photos", photo)); h, w = im.shape[:2]
        if w / h > 4 / 3:
            cw = int(h * 4 / 3); im = im[:, (w - cw) // 2:(w - cw) // 2 + cw]
        else:
            ch = int(w * 3 / 4); im = im[(h - ch) // 2:(h - ch) // 2 + ch]
        pax.imshow(im); pax.set_xticks([]); pax.set_yticks([])
        for sp in pax.spines.values(): sp.set_visible(False)
        # -- the window rows for this rig (as fig_window)
        wax = fig.add_subplot(gs[row, 2], sharex=wax)
        for i, k in enumerate(keys):
            e = R["rigs"][k]; wd = e["window"]["deployed_gain"]; y = (len(keys) - 1 - i) if passes else 1
            wax.barh(y, wd["within_min"] - wd["between_max"], left=wd["between_max"], height=0.55, color=AQUA, alpha=0.2, lw=0)
            wax.barh(y, wd["all_frames_hi"] - wd["all_frames_lo"], left=wd["all_frames_lo"], height=0.55, color=AQUA, alpha=0.4, lw=0)
            for cfg, col, mk, dy in (("deployed", BLUE, "o", 0.14), ("orb_standalone", ORANGE, "D", -0.14)):
                c = e[cfg]
                wax.errorbar(c["cut"], y + dy, xerr=c["cut_sd"], fmt=mk, ms=4, color=col, mec="white", mew=0.6, elinewidth=1.0, capsize=0)
            wax.text(1.01, y, f"{e.get('live_labels', e['deployed'])['exact_pct']:.0f}%", transform=wax.get_yaxis_transform(), fontsize=6.5, va="center", color=INK)
            wax.text(1.12, y, f"{e['orb_standalone']['exact_pct']:.0f}%", transform=wax.get_yaxis_transform(), fontsize=6.5, va="center", color=INK)
        if row == 0:
            wax.text(1.01, 1.04, "server", transform=wax.transAxes, fontsize=6.5, color=INK2, va="bottom")
            wax.text(1.12, 1.04, "orb", transform=wax.transAxes, fontsize=6.5, color=INK2, va="bottom")
            wax.text(1.01, 1.2, "correct frames", transform=wax.transAxes, fontsize=6.5, color=INK2, va="bottom", ha="left")
        wax.axvline(220, color=NEUTRAL, lw=0.8)
        for i, q in enumerate(passes): wax.text(171, len(keys) - 1 - i, f"pass {q}", fontsize=6.5, color=INK2, va="center")
        wax.set_yticks([]); wax.set_ylim(-0.6, 2.6)
        wax.set_xlim(170, 255); grid(wax, "x")
        if row < len(ROWS) - 1: plt.setp(wax.get_xticklabels(), visible=False)
    wax.set_xlabel("threshold (pair strength)"); wax.text(220.6, -0.55, "server floor 220", fontsize=6.5, color=INK2, va="bottom")
    hd = [plt.Rectangle((0, 0), 1, 1, color=AQUA, alpha=0.2, lw=0), plt.Rectangle((0, 0), 1, 1, color=AQUA, alpha=0.55, lw=0),
          plt.Line2D([], [], marker="o", color=BLUE, mec="white", lw=1.0, ms=4), plt.Line2D([], [], marker="D", color=ORANGE, mec="white", lw=1.0, ms=4)]
    fig.legend(hd, ["thresholds that return the built groups on a typical frame", "on every frame",
                    "threshold the server arrives at (mean, spread)", "threshold the orb chooses (mean, spread)"],
               loc="lower center", ncol=2, fontsize=7, bbox_to_anchor=(0.5, 0.0), handletextpad=0.4, columnspacing=1.2)
    fig.savefig(os.path.join(FIG, "fig4b_window_rigs.png")); plt.close(fig)


# ---------------------------------------------------------------- the gap rule on one frame of two rigs
def fig_gap_rule():
    """The clusterer's threshold rule (middle of the biggest jump in the stronger half of the sorted
    pair strengths) on the middle frame of the 3 m square (it works) and the tight spiral (it falls
    just short of the window). Article Fig. 4."""
    RG = {r["key"]: r for r in rigs()}
    WITH, BETW = "pair in the same group", "pair in different groups"

    def panel(ax, key, title):
        r = RG[key]; _, fs = r["loader"](r["cap"]); f = fs[len(fs) // 2]
        cl = symmetrise(f["orbs"], f["directed"], k=10); vv = sorted(cl.items(), key=lambda kv: kv[1])
        v = [c for _, c in vv]; same = [r["intended"][a] == r["intended"][b] for (a, b), _ in vv]; n = len(v); mid = n // 2
        big, ib = max((v[i] - v[i - 1], i) for i in range(mid + 1, n)); th = (v[ib] + v[ib - 1]) / 2
        w = R["rigs"][key]["window"]["deployed_gain"]
        ax.axhspan(w["all_frames_lo"], w["all_frames_hi"], color=AQUA, alpha=0.18, lw=0)
        ax.scatter([i for i, q in enumerate(same) if not q], [x for x, q in zip(v, same) if not q], s=9, color=ORANGE, lw=0, label=BETW)
        ax.scatter([i for i, q in enumerate(same) if q], [x for x, q in zip(v, same) if q], s=9, color=BLUE, lw=0, label=WITH)
        ax.axhline(th, color=INK, lw=1.0)
        ax.annotate("", xy=(ib - 0.5, v[ib]), xytext=(ib - 0.5, v[ib - 1]), arrowprops=dict(arrowstyle="<->", color=INK, lw=1.0, shrinkA=0, shrinkB=0))
        ax.text(2, th - 2, f"biggest jump: {big:.0f} units,\nthreshold {th:.0f}", fontsize=7, va="top", color=INK)
        ax.text(2, (w["all_frames_lo"] + w["all_frames_hi"]) / 2, "thresholds that return\nthe built groups", fontsize=7, color="#0e7a55", va="center")
        ax.set_title(title, fontsize=8); ax.set_xlabel("pairs, sorted weakest to strongest"); grid(ax); ax.set_xlim(-2, n + 1)
        return v, same

    fig, (a1, a2) = plt.subplots(1, 2, figsize=(7.1, 3.1), sharey=True)
    panel(a1, "e1_wide_A", "3 m square: a clean jump, the rule works")
    v, same = panel(a2, "spiral_tight", "Tight spiral: no clean jump, the rule falls short")
    iB = max(i for i, q in enumerate(same) if not q)          # strongest between-group pair: the lone centre orb
    a2.scatter([iB], [v[iB]], s=70, facecolors="none", edgecolors=INK, lw=0.9, zorder=5)
    a2.annotate("the lone centre orb and\nits nearest group: above\nthe threshold, so they\nmerge into one cluster", xy=(iB + 0.8, v[iB] - 1.2),
                xytext=(iB + 3, 196), fontsize=7, color=INK, ha="left", va="center", arrowprops=dict(arrowstyle="-", color=INK, lw=0.7))
    a1.set_ylabel("pair strength"); a1.set_ylim(125, 262)
    fig.legend(*a1.get_legend_handles_labels(), loc="lower center", ncol=2, fontsize=7.5, bbox_to_anchor=(0.5, -0.04), handletextpad=0.2)
    fig.tight_layout(w_pad=1.0, rect=(0, 0.06, 1, 1)); fig.savefig(os.path.join(FIG, "fig_gap_rule.png")); plt.close(fig)


# ---------------------------------------------------------------- fig 5: every parameter, on every clump rig
def agg(keys, fn):
    cols = list(zip(*[fn(R["rigs"][k]) for k in keys]))
    return [st.mean(c) for c in cols], [min(c) for c in cols], [max(c) for c in cols]


def fig_params():
    rows = [("One fixed cut for the whole capture", "cut (strength)", lambda e: e["fixed"]["T"], [("", BLUE, lambda e: e["fixed"]["ari"])], 220, (150, 255)),
            ("Gap rule with a floor under it", "floor (strength)", lambda e: e["floor"]["F"], [("", BLUE, lambda e: e["floor"]["ari"])], 220, (150, 255)),
            ("Neighbours each orb reports", "neighbours reported", lambda e: [int(k) for k in e["k"]],
             [("gap rule + floor 220", BLUE, lambda e: [v["deployed"]["ari"] for v in e["k"].values()]), ("gap rule, no floor (as on the orb)", ORANGE, lambda e: [v["no_floor"]["ari"] for v in e["k"].values()])], None, (1.6, 10.4)),
            ("Gain before the clip at 255", "gain g", lambda e: [float(g) for g in e["gain"] if float(g) <= 4.5],
             [("gap rule + floor 220", BLUE, lambda e: [v["deployed_floor"]["ari"] for g, v in e["gain"].items() if float(g) <= 4.5]),
              ("best single cut at that gain", AQUA, lambda e: [v["best_fixed_ari"] for g, v in e["gain"].items() if float(g) <= 4.5])], 3.0, (2.9, 4.6))]
    fig, axs = plt.subplots(4, 4, figsize=(7.1, 7.4), sharey=True)
    fig.subplots_adjust(left=0.09, right=0.99, top=0.915, bottom=0.055, hspace=0.78, wspace=0.1)
    for ri, (rt, xl, xf, series, dep, xlim) in enumerate(rows):
        for ci, (cn, keys) in enumerate(CLASSES):
            ax = axs[ri][ci]; x = xf(R["rigs"][keys[0]])
            for name, col, yf in series:
                m, lo, hi = agg(keys, yf)
                if len(keys) > 1: ax.fill_between(x, lo, hi, color=col, alpha=0.15, lw=0)
                ax.plot(x, m, color=col, lw=1.6, label=name or None, marker="o" if len(x) < 12 else None, ms=3, mec="white", mew=0.5)
            if dep is not None: ax.axvline(dep, color=NEUTRAL, lw=0.8)
            ax.set_ylim(-0.04, 1.06); ax.set_xlim(*xlim); grid(ax); ax.set_xlabel(xl, fontsize=7, labelpad=1.5); ax.tick_params(labelsize=7)
            if ri == 0: fig.text(ax.get_position().x0 + ax.get_position().width / 2, 0.975, cn, ha="center", fontsize=9, fontweight="bold")
            if ci == 0: ax.set_ylabel("agreement with\nreference clustering", fontsize=7); ax.set_title(rt, fontsize=8, pad=5)
            if ci == 3 and len(series) > 1: ax.legend(loc="lower right", fontsize=7, bbox_to_anchor=(1.0, 1.0), ncol=2, borderaxespad=0.2, handlelength=1.4, columnspacing=1.0)
            if ri == 2: ax.set_xticks([2, 4, 6, 8, 10])
            if ri == 3: ax.set_xticks([3, 3.5, 4, 4.5])
    fig.savefig(os.path.join(FIG, "fig5_params.png")); plt.close(fig)


# ---------------------------------------------------------------- fig 6: the continuum rigs
def fig_continuum():
    fig, ax = plt.subplots(figsize=(7.1, 2.7))
    for key, col, name in (("line_full", BLUE, "graduated line"), ("line_contact", ORANGE, "line with contact end")):
        b = R["rigs"][key]["by_cut"]; x = [(c["from_m"] + c["to_m"]) / 2 for c in b]; y = [c["best_ari"] for c in b]
        ax.plot(x, y, color=col, lw=1.6, label=name, zorder=2)
        ok = [c["frames_with_window_pct"] >= 95 for c in b]
        ax.scatter([a for a, o in zip(x, ok) if o], [a for a, o in zip(y, ok) if o], s=34, color=col, ec="white", lw=0.8, zorder=3)
        ax.scatter([a for a, o in zip(x, ok) if not o], [a for a, o in zip(y, ok) if not o], s=22, fc="white", ec=col, lw=1.2, zorder=3)
    b = R["rigs"]["e7"]["by_cut"]
    ax.scatter([0.72], [b[0]["best_ari"]], s=30, marker="s", fc="white", ec=AQUA, lw=1.4, zorder=3, label="anchor rig, 0.5 to 0.94 m cut")
    ax.text(0.72, b[0]["best_ari"] + 0.06, "anchor rig", fontsize=7, color=INK2, ha="center", va="bottom")
    ax.set_xscale("log"); ax.set_xticks([0.07, 0.1, 0.15, 0.2, 0.3, 0.5, 0.75]); ax.set_xticklabels(["0.07", "0.1", "0.15", "0.2", "0.3", "0.5", "0.75"]); ax.minorticks_off()
    ax.set_ylim(0, 1.08); ax.set_xlim(0.065, 0.85); grid(ax)
    ax.set_xlabel("true cut distance (m): 'orbs closer than this are together'"); ax.set_ylabel("best agreement any\nsingle cut reaches")
    ax.set_title("Which reference clusterings can RSSI reproduce?")
    h, l = ax.get_legend_handles_labels()
    h += [plt.Line2D([], [], marker="o", color=INK2, mec="white", lw=0, ms=6), plt.Line2D([], [], marker="o", mfc="white", mec=INK2, lw=0, ms=5)]
    l += ["a correct cut exists on 95% of frames or more", "it does not"]
    ax.legend(h, l, loc="upper center", fontsize=7, ncol=5, bbox_to_anchor=(0.47, -0.24), columnspacing=1.0, handletextpad=0.3)
    fig.savefig(os.path.join(FIG, "fig6_continuum.png")); plt.close(fig)


# ---------------------------------------------------------------- numbers the report quotes that are not in datum.json
def extras():
    clump = [k for k in R["order"] if R["rigs"][k]["family"] == "clumps"]
    Ts = R["rigs"][clump[0]]["fixed"]["T"]
    per_T = [(st.mean(R["rigs"][k]["fixed"]["exact_pct"][i] for k in clump), min(R["rigs"][k]["fixed"]["exact_pct"][i] for k in clump), T) for i, T in enumerate(Ts)]
    best = max(per_T); extra["universal_cut"] = {"T": best[2], "mean_exact_pct": round(best[0], 1), "worst_capture_exact_pct": round(best[1], 1),
                                                "at_220": {"mean_exact_pct": round(per_T[Ts.index(220)][0], 1), "worst": round(per_T[Ts.index(220)][1], 1)}}
    extra["window_intersection"] = {"lo": max(R["rigs"][k]["window"]["deployed_gain"]["all_frames_lo"] for k in clump),
                                    "hi": min(R["rigs"][k]["window"]["deployed_gain"]["all_frames_hi"] for k in clump)}
    # how big is the jump the gap rule actually finds, against how wide the window is?
    RG = {r["key"]: r for r in rigs()}; extra["gap_found"] = {}
    for k in clump:
        r = RG[k]; _, frames = r["loader"](r["cap"]); g = []
        for f in frames[::max(1, len(frames) // 150)]:
            v = sorted(x for x in symmetrise(f["orbs"], f["directed"], k=10).values() if x > 0); mid = len(v) // 2
            g.append(max(v[i] - v[i - 1] for i in range(mid + 1, len(v))))
        extra["gap_found"][k] = {"mean": round(st.mean(g), 1), "max": round(max(g), 1), "window": R["rigs"][k]["window"]["deployed_gain"]["width"]}
    json.dump(extra, open(os.path.join(FIG, "extra.json"), "w"), indent=1); print(json.dumps(extra, indent=1))


if __name__ == "__main__":
    fig_algorithm(); fig_rigs(); fig_proxy(); fig_window(); fig_window_rigs(); fig_gap_rule(); fig_params(); fig_continuum(); extras()
    print("figures in", FIG)
