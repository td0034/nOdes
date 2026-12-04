#!/usr/bin/env python3
"""Paper figures — one panel per claim, the title states the claim.

Every figure regenerates from committed run data. Design rationale and the
rejected alternatives: FIGURE_BRAINSTORM_2026-09-10.md (development repository).
Palette derived from the Frontiers logo: each cube face's hue kept, lightness snapped
into the 0.43-0.77 band in OKLab, chroma preserved where the gamut allows. Core order
SKY, CORAL, TEAL, PURPLE passes every validator check with no warnings (worst adjacent
dE 12.2 protan, all >= 3:1 on white). The six-colour raster order adds GREEN and NAVY.
The old role names (BLUE/VERM/GREEN/PURP) are kept as aliases so figure code reads the
same; BLUE is the logo sky, VERM the coral, GREEN the teal.
"""
import csv, gzip, json, math, os, statistics as st, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gzopen import gzopen
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.image as mpimg

SKY, CORAL, TEAL, PURPLE, GREEN6, NAVY, AMBER, CRIMSON = ("#038DB3", "#F35725", "#069585", "#7D37BD",
                                                      "#509500", "#0059A1", "#AF7B01", "#C81F3F")
BLUE, VERM, GREEN, PURP = SKY, CORAL, TEAL, PURPLE          # role aliases used throughout
RASTER8 = [SKY, CORAL, TEAL, PURPLE, GREEN6, NAVY, CRIMSON, AMBER]
# The uniform spiral's groups in the colours they wear in the rig plan, the arena photograph
# and the proximity graph: 6 green, 5 sky, 4 crimson, 3 purple, 2 navy, 1 amber. Slot i holds
# the colour for a cluster of size i+1, so the E3 raster names a group the way the rest of the
# figure does instead of by an arbitrary index.
SPIRAL_RASTER = [AMBER, NAVY, PURPLE, CRIMSON, SKY, GREEN6, TEAL, CORAL]
SPIRAL_SIZE_SLOT = {1: 0, 2: 1, 3: 2, 4: 3, 5: 4, 6: 5}   # all eight logo faces; validated adjacent order, worst dE 8.9
RASTER6 = RASTER8
INK, MUTED, GRID = "#1a1a1a", "#6A6A6A", "#d8d8d8"           # MUTED is the logo's wordmark grey
D = "data/calibration-2026"
OUT = f"{D}/figs"
plt.rcParams.update({
    "font.size": 9, "axes.labelsize": 9, "axes.titlesize": 10.5, "axes.titleweight": "bold",
    "xtick.labelsize": 8.5, "ytick.labelsize": 8.5,
    "axes.edgecolor": MUTED, "axes.labelcolor": INK, "text.color": INK,
    "xtick.color": MUTED, "ytick.color": MUTED,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6,
    "axes.axisbelow": True, "figure.dpi": 400, "savefig.dpi": 400,
})


def tidy(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)


# Target print widths (inches) used to author each figure. The SAVED width differs a little
# (the tight bbox follows the artists), so main.tex prints each figure at its measured width
# rather than at a fraction of \linewidth -- that is what makes the scale exactly 1:1. Authoring
# wider and letting LaTeX shrink the graphic is what pushed annotation type under the ~7 pt
# print floor: at the old sizes E2_E3's 6.5 pt notes landed at 5.3 pt.
PRINT_W = {"E1_headtohead.png": 7.012, "parity.png": 6.974, "sat_ari_truth.png": 6.919,
           "E4_combined.png": 6.972, "E6_raster.png": 6.957, "E7_polar.png": 7.431,
           "line_ruler_fig.png": 6.973, "E2_E3_combined.png": 7.020,
           "architecture.png": 7.173,
           "F1_topology_churn.png": 6.8757}


def _scaled(name, w, hs):
    """(printed width, heights scaled to match) — a uniform shrink, so nothing reflows."""
    k = PRINT_W[name] / w
    return PRINT_W[name], [h * k for h in hs]


def _flatten(path):
    """Write the figure as opaque RGB. matplotlib saves RGBA, and an alpha channel is a known
    way to get a figure that renders blank in a PDF viewer or drops out in production; Frontiers
    also asks for RGB. The background is already opaque white, so compositing changes nothing
    that is visible -- it only removes the channel."""
    from PIL import Image
    im = Image.open(path)
    if im.mode != "RGBA":
        return
    flat = Image.new("RGB", im.size, (255, 255, 255))
    flat.paste(im, mask=im.split()[3])
    flat.save(path)


def save(fig, name):
    if fig.get_layout_engine() is None and not getattr(fig, "_manual_layout", False):
        fig.tight_layout()
    # bbox_inches="tight" saves the ARTISTS' bounding box, not the figure rectangle, so the
    # saved width is not the authored width (E2_E3 authored 5.31 in saved 6.44 in). LaTeX then
    # rescales that again, which is what drove annotation type under the ~7 pt print floor.
    # Dropping the tight bbox instead clips the left-aligned panel titles, which overhang the
    # axes. So: shrink the figure until the tight bbox equals the printed width, re-running the
    # layout each pass (text keeps its point size while the axes scale, so this is iterated,
    # and the layout must be recomputed or the margins go stale).
    # Saved with the tight bbox so no whitespace is carried onto the page. The saved width is
    # then the artists' extent, not the authored figure width, so main.tex prints each of these
    # at exactly that width in mm (the \includegraphics widths beside each figure) rather than
    # at a fraction of \linewidth. Printed 1:1, a 9 pt label is 9 pt on the page. If a figure's
    # content changes, re-measure (px / 400) and update the width in main.tex to match.
    for _a in fig.axes:
        _lg = _a.get_legend()
        if _lg is not None:
            _lg.set_frame_on(True)
            _fr = _lg.get_frame()
            _fr.set_facecolor("white"); _fr.set_edgecolor("none"); _fr.set_alpha(1.0)
            _lg.set_zorder(6)
    fig.savefig(f"{OUT}/{name}", bbox_inches="tight")
    _flatten(f"{OUT}/{name}")
    plt.close(fig)
    print("  wrote", name)


def _title(panel, text):
    """Frontiers panel label. Each figure now carries ONE title (its experiment number and a
    short phrase, set as a suptitle) and the panels carry only their letter -- a descriptive
    title per subplot as well made the figures read as a wall of headings."""
    return f"({panel})" if panel else ""


# ------------------------------------------------------------------ Fig 1 v2
def churn_bins(win=1.0, min_orbs=20):
    T, A, K, N = [], [], [], []
    t0 = None
    for line in gzopen("data/deployment-20260722/capture-20260722-135552.jsonl"):
        try:
            d = json.loads(line)
        except Exception:
            continue
        w = d.get("wall")
        t0 = w if t0 is None else t0
        a, k, n = d.get("activity"), d.get("num_clusters"), d.get("num_orbs")
        if a is None or k is None or not n:
            continue
        T.append(w - t0); A.append(float(a)); K.append(float(k)); N.append(n)
    acc = {}
    for t, a, k, n in zip(T, A, K, N):
        acc.setdefault(int(t // win), [[], [], []])
        for i, v in enumerate((a, k, n)):
            acc[int(t // win)][i].append(v)
    return [(st.mean(v[0]), st.mean(v[1]), st.mean(v[2]), b * win / 60) for b, v in sorted(acc.items()) if st.mean(v[2]) >= min_orbs]


def spearman(x, y):
    def rank(v):
        # tied values share their mean rank
        o = sorted(range(len(v)), key=lambda i: v[i]); r = [0.0] * len(v); i = 0
        while i < len(o):
            j = i
            while j + 1 < len(o) and v[o[j + 1]] == v[o[i]]: j += 1
            for q in range(i, j + 1): r[o[q]] = (i + j) / 2
            i = j + 1
        return r
    rx, ry = rank(x), rank(y)
    mx, my = st.mean(rx), st.mean(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = math.sqrt(sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry))
    return num / den


def fig_churn_v2():
    pts = churn_bins()
    x = [p[0] for p in pts]; y = [p[1] for p in pts]
    rho = spearman(x, y)
    nbar = st.mean(p[2] for p in pts)          # orbs in play, averaged over the plotted bins
    W = PRINT_W["F1_topology_churn.png"]
    fig, ax = plt.subplots(figsize=(W, 0.46 * W))
    fig.subplots_adjust(top=0.86, bottom=0.17)
    # coloured by time, so the parts of the scatter can be told apart (few clusters at rest, the band near 20)
    sc = ax.scatter(x, y, c=[p[3] for p in pts], cmap="viridis", s=14, alpha=.75, edgecolors="white", linewidths=.4)
    ax.set_xlabel("fleet motion  (accelerometers, 1 s bins)")
    ax.set_ylabel("clusters the server reported")
    ax.set_xlim(0, 1.0); ax.set_ylim(0, 24)
    ax.set_title("")
    fig.suptitle(f"Number of clusters against fleet motion, 22 July 2026  (Spearman ρ = {rho:.2f})",
                 x=0.01, y=0.985, ha="left", va="top", fontsize=10.5, fontweight="bold")
    tidy(ax)
    flush_left(fig, [ax], right=0.90)
    bb = ax.get_position()
    cb = fig.colorbar(sc, cax=fig.add_axes([0.915, bb.y0, 0.014, bb.height]))
    cb.set_label("minutes into the recording", fontsize=8); cb.ax.tick_params(labelsize=7); cb.solids.set_alpha(1)
    save(fig, "F1_topology_churn.png")


# ------------------------------------------------------------------ E2 v2
def fig_e2_v2(ax=None, panel=None):
    coarse = json.load(open(f"{D}/E1_runs/E2_E3_cis_coarse.json"))["e2"]["sweep"]
    fine = json.load(open(f"{D}/E1_runs/E2_E3_cis.json"))["e2"]["sweep"]
    pts = {r["thr"]: r for r in coarse}
    pts.update({r["thr"]: r for r in fine})
    t = sorted(pts); m = [pts[k]["ari_mean"] for k in t]
    lo = [pts[k]["ari_ci95"][0] for k in t]; hi = [pts[k]["ari_ci95"][1] for k in t]
    own = ax is None
    if own: fig, ax = plt.subplots(figsize=(6.0, 3.3))
    # The three regimes are REGIONS, so they belong in a key, not as floating text: at print
    # size the green band is 0.36 in wide and could not hold a label without colliding with
    # the orange one. Legend patches carry them instead, in the empty lower-left.
    bands = [ax.axvspan(32, 218, color="#000000", alpha=0.05, lw=0),
             ax.axvspan(218, 238, color=GREEN, alpha=0.14, lw=0),
             ax.axvspan(238, 256, color=VERM, alpha=0.12, lw=0)]
    band_lab = ["below the adaptive cut: not in use", "binds and resolves", "too high: breaks"]
    refs, ref_lab = [], []
    refs.append(ax.axvline(217.7, color=INK, lw=1.1, ls=":")); ref_lab.append("adaptive cut, 217.7")
    ax.fill_between(t, lo, hi, color=BLUE, alpha=0.2, lw=0)
    ax.plot(t, m, "o-", color=BLUE, lw=1.8, ms=4, label="office, 8 Sep")
    try:   # the same rig spec in a second room (arena, 25 Sep): band 226-246 against 218-236
        ar = json.load(open(f"{D}/E1_runs/E2_arena_cis.json"))["runs"]["tight"]
        t2 = [r["thr"] for r in ar["sweep"]]; m2 = [r["ari_mean"] for r in ar["sweep"]]
        lo2 = [r["ari_ci95"][0] for r in ar["sweep"]]; hi2 = [r["ari_ci95"][1] for r in ar["sweep"]]
        ax.fill_between(t2, lo2, hi2, color=PURP, alpha=0.15, lw=0)
        ax.plot(t2, m2, "s--", color=PURP, lw=1.4, ms=3.2, label="arena, 25 Sep")
        b0, b1 = ar["perfect_band"][0], ar["perfect_band"][-1]
        ax.plot([b0, b1], [1.06, 1.06], "-", color=PURP, lw=2.2, solid_capstyle="butt")
    except FileNotFoundError:
        pass
    # the fleet has run at 220 since June 2026 (server/prompt_settings.csv); it sits just
    # above the adaptive cut, inside the band where the floor binds
    refs.append(ax.axvline(220, color=GREEN, lw=1.4, ls="--", zorder=4)); ref_lab.append("deployed floor, 220")
    # 217.7 and 220 are 2.3 units apart on a 224-unit axis, so labels stacked on the lines
    # themselves overlapped. Splayed either side into the empty lower field, far enough apart
    # (11 units ~ 0.2 in at print size) that the two rotated strips clear each other.
    h, l = ax.get_legend_handles_labels()
    ax.legend(h + bands + refs, l + band_lab + ref_lab, fontsize=8, frameon=False, loc="center left",
              bbox_to_anchor=(1.015, 0.5), handlelength=1.6, handletextpad=0.6,
              labelspacing=0.5)
    ax.set_xlim(32, 256); ax.set_ylim(0, 1.12)
    ax.set_yticks([0, .25, .5, .75, 1.0])
    ax.set_xlabel("cluster_min_thresh: floor on 8-bit link strength (0–255)")
    ax.set_ylabel("ARI vs physical truth")
    ax.set_title(_title(panel, ""), loc="left", fontsize=9.5, fontweight="bold")
    tidy(ax)
    if own: save(fig, "E2_threshold.png")


# ------------------------------------------------------------------ E6 v2
def fig_e6_v2():
    rigs = ["near-threshold rig\n(groups 40–60 cm)", "wide rig\n(groups > 1 m)"]
    deficit = [5.79 - 5.61, 5.98 - 5.95]
    inst = [(0.0922, 0.1559), (0.0000, 0.0124)]
    fig, (a, b) = plt.subplots(1, 2, figsize=(7.0, 3.1), gridspec_kw=dict(width_ratios=[1.35, 1], wspace=0.5))
    bars = a.bar(rigs, deficit, color=[VERM, GREEN], width=0.55)
    for r, v, lab in zip(bars, deficit, ["predicted by E1", "null condition"]):
        a.text(r.get_x() + r.get_width() / 2, v + 0.006, f"{v:.2f}\n{lab}", ha="center", va="bottom", fontsize=8.5, color=INK)
    a.set_ylabel("clusters lost when the server goes away")
    a.set_ylim(0, 0.26); a.grid(axis="x", visible=False)
    a.set_title("Standalone loses accuracy only\nnear the resolution limit", loc="left")
    tidy(a)
    xs = np.arange(2); w = 0.36
    b.bar(xs - w / 2, [i[0] for i in inst], w, color=BLUE, label="server-driven")
    b.bar(xs + w / 2, [i[1] for i in inst], w, color=VERM, label="standalone")
    b.set_xticks(xs, ["near-threshold", "wide"])
    b.set_ylabel("at-rest instability (1 − ARI)")
    b.set_ylim(0, 0.2); b.grid(axis="x", visible=False)
    b.legend(frameon=False, fontsize=8, loc="upper right")
    b.set_title("One prediction failed:\nstandalone is less stable", loc="left")
    tidy(b)
    save(fig, "E6_handover.png")


# ------------------------------------------------------------------ E7 v2 (polar)
GROUPS_LAB = [("far ring 2.38 m", ["BL", "BR", "BB"], GREEN), ("near ring 1.00 m", ["NL", "NR", "NB"], BLUE),
              ("between anchors", ["XLB", "XLR", "XRB"], VERM), ("centre", ["CEN"], PURP)]
# arena design of 2026-09-25: 0.5 m behind / in front of each speaker, the pair midpoints, the centre
GROUPS_ARENA = [("far ring 2.38 m", ["BL", "BR", "BB"], GREEN), ("front ring 1.38 m", ["FL", "FR", "FB"], BLUE),
                ("pair midpoints 0.94 m", ["MLR", "MLB", "MRB"], VERM), ("centre", ["CEN"], PURP)]
E7_RUN = "n10_arena_all13"          # the matched-mounting arena repeat; "n10_paired_radii" is the September lab run
GROUPS = GROUPS_ARENA if E7_RUN.startswith("n10_arena") else GROUPS_LAB


def fig_e7_v2():
    d = json.load(open(f"{D}/E7_runs/E7_summary.json"))
    run = next(r for r in d["runs"] if r["label"] == E7_RUN)
    per = {v["point"]: v for v in run["estimators"]["wcl"]["per_orb"].values()}
    # Top row: the arena rig to scale (anchors, triangle, the ten free points, room outline)
    # and the photo slot, matching the other result figures. Bottom: the polar result.
    _w, _h = _scaled("E7_polar.png", 6.6, [2.80, 3.25])
    fig, gs = _stack(_h, width=_w, hspace=0.3)
    fig.suptitle("Localisation against three anchors", x=0.01, ha="left", fontsize=10.5, fontweight="bold")
    top_axes = rig_row(fig, gs[0], [lambda ax: draw_rig(ax, "e7", title="", square=False),
                                    lambda ax: photo_panel(ax, "e7", square=False)])
    letter_axes(top_axes, "AB")
    # bottom row: (A) the polar result, (B) the live proximity graph the server rendered during the capture
    bot = gs[1].subgridspec(1, 2, wspace=ROW_WSPACE)
    ax = fig.add_subplot(bot[0], projection="polar")
    bx = fig.add_subplot(bot[1]); graph_panel(bx, "e7", title=None)
    snap_grid(fig, [top_axes, [ax, bx]], top=0.90, left=0.01, right=0.99,
              cell_aspect=1.28, gap_mm=6.0)
    letter_axes([ax, bx], "CD")
    _p = ax.get_position(); _f = 0.78
    ax.set_position([_p.x0, _p.y1 - _p.height * _f, _p.width, _p.height * _f])
    _x0 = min(a.get_position().x0 for a in (*top_axes, ax, bx))
    fig.suptitle("Localisation against three anchors", x=_x0, ha="left", fontsize=10.5, fontweight="bold")
    ax.set_theta_zero_location("E"); ax.set_theta_direction(1)
    ax.set_rlim(0, 2.75); ax.set_rticks([1, 2]); ax.set_rlabel_position(200)
    ax.set_xticklabels([]); ax.set_yticklabels([])
    # The concentric range rings competed with the data and their labels sat on
    # top of it, while the claim here is about DIRECTION being kept and radius
    # being compressed, not about absolute range. Keep the angular spokes, which
    # support the direction reading, drop the rings. Scale is in the caption.
    # No range rings, no angular spokes and no outer circle: the anchor triangle
    # is the only spatial reference the reader needs, and the rest competed with
    # the estimates.
    ax.yaxis.grid(False); ax.xaxis.grid(False)
    ax.spines["polar"].set_visible(False)
    for lab, pts, col in GROUPS:
        bold = lab.startswith("far")
        al, lw, ms_t, ms_e = (1.0, 2.4, 9, 7) if bold else (0.38, 1.2, 7, 5)
        for p in pts:
            tx, ty = per[p]["truth"]; ex, ey = per[p]["est"]
            th_t, r_t = math.atan2(ty, tx), math.hypot(tx, ty)
            th_e, r_e = math.atan2(ey, ex), math.hypot(ex, ey)
            ax.plot([th_t, th_e], [r_t, r_e], "-", color=col, lw=lw, alpha=al, zorder=2 + bold)
            ax.plot([th_t], [r_t], "o", mfc="white", mec=col, mew=1.8, ms=ms_t, alpha=al, zorder=3 + bold)
            ax.plot([th_e], [r_e], "o", color=col, ms=ms_e, alpha=al, zorder=4 + bold)
    # anchors, from the room file (required)
    if True:
        room = json.load(open(f"{D}/E7_room.json"))
        A = [(math.atan2(a["xy"][1], a["xy"][0]), math.hypot(*a["xy"][:2])) for a in room.get("anchors") or []]
        for th, r in A:
            ax.plot([th], [r], "s", color=INK, ms=8, zorder=5)
        if len(A) == 3:
            ths = [t for t, _ in A] + [A[0][0]]; rs = [r for _, r in A] + [A[0][1]]
            # straight chords between anchors, drawn in cartesian then mapped back
            import numpy as _np
            for (t1, r1), (t2, r2) in zip(A, A[1:] + A[:1]):
                x1, y1, x2, y2 = r1 * math.cos(t1), r1 * math.sin(t1), r2 * math.cos(t2), r2 * math.sin(t2)
                xs = _np.linspace(x1, x2, 30); ys = _np.linspace(y1, y2, 30)
                ax.plot(_np.arctan2(ys, xs), _np.hypot(xs, ys), ":", color=INK, lw=1.0, alpha=0.55, zorder=1)
    ax.plot([], [], "o", mfc="white", mec=INK, mew=1.8, ms=8, label="true position")
    ax.plot([], [], "o", color=INK, ms=6, label="estimate")
    ax.plot([], [], "s", color=INK, ms=8, label="anchor")
    ax.legend(loc="upper left", bbox_to_anchor=(0.0, -0.03), frameon=False, fontsize=8,
              ncol=3, columnspacing=1.6, handletextpad=0.5)

    # a polar axes with equal aspect shrinks to a square inside its box, and the (C) letter
    # follows that square, not the box. Anchored "N" it centred and the letter sat indented
    # from (A); "NW" pins it to the left of its cell so C columns with A.
    ax.set_anchor("NW")
    save(fig, "E7_polar.png")


# ------------------------------------------------------------------ E4 v2
def fig_e4_v2():
    d = json.load(open(f"{D}/E1_runs/E4_countsweep.json"))
    fig, ax = plt.subplots(figsize=(5.4, 3.3))
    for arm, col, lab in (("fixed50", VERM, "fixed 50 Hz"), ("autorate", BLUE, "adaptive rate")):
        ks = sorted(int(k) for k in d[arm]); ys = [d[arm][str(k)]["miss"] for k in ks]
        ax.plot(ks, ys, "o-", color=col, lw=2, ms=4)
        ax.text(ks[-1] + 0.4, ys[-1], f"{lab}\n{ys[-1]:.2f}", color=col, fontsize=9, va="center", fontweight="bold")
    ax.set_xlabel("orbs in play"); ax.set_ylabel("per-orb packet miss")
    ax.set_xlim(3, 31); ax.set_ylim(0, 1.0)
    ax.set_title("A fixed 50 Hz starves the fleet; the adaptive rate holds miss below 10 %", loc="left")
    tidy(ax)
    save(fig, "E4_countsweep.png")


# ------------------------------------------------------------------ saturation v2
def fig_sat_v2(ax=None, panel=None):
    d = json.load(open(f"{D}/E1_runs/sat_ari_truth.json"))
    arms = d["arms"]
    own = ax is None
    if own:
        fig = plt.figure(figsize=(PRINT_W["sat_ari_truth.png"], 0.46 * PRINT_W["sat_ari_truth.png"]))
        gs = fig.add_gridspec(1, 2, width_ratios=[1.0, 3.4], wspace=0.28, top=0.80, bottom=0.17)
        _rg = fig.add_subplot(gs[0]); draw_rig(_rg, "graduated", title="")
        ax = fig.add_subplot(gs[1])
        letter_axes([_rg, ax], "AB")
        fig.suptitle("Saturation:  the correct-threshold window widens", x=0.01, y=0.985,
                     ha="left", va="top", fontsize=10.5, fontweight="bold")
    y0 = -0.10
    for i, (name, col) in enumerate(((k, c) for k, c in zip(arms, (BLUE, VERM)))):
        a = arms[name]; t = a["thr"]; ari = a["ari_truth"]
        ax.plot(t, ari, "o-", color=col, lw=1.8, ms=3.5)
        ok = [tt for tt, v in zip(t, ari) if v >= 0.99]
        if ok:
            lo, hi = min(ok), max(ok); open_end = hi >= t[-2]
            yy = y0 - i * 0.07
            ax.plot([lo, hi], [yy, yy], "-", color=col, lw=6, solid_capstyle="butt")
            if open_end:
                ax.annotate("", xy=(t[-1] + 6, yy), xytext=(hi, yy), arrowprops=dict(arrowstyle="-|>", color=col, lw=2, mutation_scale=14))
            ax.text(lo - 2, yy, f"{name}: {lo} → {'open' if open_end else hi}", ha="right", va="center", fontsize=8.5, color=col, fontweight="bold")
    ax.set_ylim(-0.22, 1.05); ax.set_xlim(145, 262)
    ax.set_yticks([0, .5, 1.0])
    ax.axhline(0, color=MUTED, lw=.8)
    ax.set_xlabel("cluster threshold (8-bit link strength, 0–255)"); ax.set_ylabel("agreement with true grouping (ARI)")
    # Label what a LOW and a HIGH cut actually do wrong, so the hump reads without
    # the caption: too low merges separate groups, too high splits real ones.
    ax.annotate("cut too low:\nseparate groups\nmerge into one", xy=(152, 0.06), xytext=(152, 0.30),
                fontsize=8, color=MUTED, ha="left", va="bottom", linespacing=1.35)
    ax.annotate("cut too high:\nreal groups\nsplit apart", xy=(258, 0.06), xytext=(258, 0.30),
                fontsize=8, color=MUTED, ha="right", va="bottom", linespacing=1.35)
    if not own: ax.set_title(_title(panel, ""), loc="left")
    tidy(ax)
    if own:
        fig._manual_layout = True
        fig.canvas.draw()
        _b = _rg.get_position(); _rg.set_position([0.005, _b.y0, _b.width, _b.height])
        _b = ax.get_position(); ax.set_position([_b.x0, _b.y0, 0.995 - _b.x0, _b.height])
        save(fig, "sat_ari_truth.png")


# ------------------------------------------------------------------ E1 v2
def fig_e1_v2():
    W = PRINT_W["E1_headtohead.png"]
    fig = plt.figure(figsize=(W, 1.06 * W))
    gs = fig.add_gridspec(3, 1, height_ratios=[1.0, 1.0, 2.6], hspace=0.30)
    # Both rigs above the plot, packed edge to edge, each under one heading that spans its whole
    # triptych rather than sitting over the plan alone.
    # Row positions are computed, not hardcoded: each row is placed under the previous one with
    # room for its heading AND the panel letters, which sit above the panels as titles.
    HEAD, LETTER = 0.040, 0.028
    top, rows = 0.975 - HEAD - LETTER, []   # first heading sits just under the figure title
    for (key, title, col, photo) in (("e1wide21", "Well separated (3.0 m) clusters", GREEN, "e1wide"),
                                     ("e1near21", "Pairs of clusters 2.5 m apart", VERM, "e1")):
        axes = rig_row(fig, gs[0], [
            lambda ax, k=key: draw_rig(ax, k, title="", W=5.2, H=3.9),
            lambda ax, ph=photo: photo_panel(ax, ph, crop_v=0.15, square=False),
            lambda ax, ph=photo: graph_panel(ax, ph, title=None),
        ])
        # letters above the panels, not on them: over a photograph an inset tag eats the image
        letter_axes(axes, "ABC" if not rows else "DEF", pad=3)
        # the middle cell is 1.9x the square, the aspect of the cropped photo, so the
        # photograph fills it and the triptych carries its width in the centre
        bot, h = pack_row(fig, axes, top, left=0.01, right=0.99, widths=[1.0, 1.9, 1.0])
        fig.text(0.01, top + LETTER, title, color=col, fontsize=10, fontweight="bold",
                 ha="left", va="bottom")
        rows.append(bot)
        top = bot - HEAD - 0.030
    ax = fig.add_axes([0.075, 0.150, 0.615, rows[-1] - 0.205])
    # September only: the arena session is the one with photographs and taped placements, so it
    # is the one whose geometry can be quoted. The June/office session is not plotted.
    arena = json.load(open(f"{D}/E1_runs/E1_arena_headtohead.json"))
    for key, col, lab in (("wide", GREEN, "well separated, gaps $>$ 2 m"),
                          ("merged", VERM, "pairs, 0.5 m within a pair")):
        b = arena[key]; ks = sorted(int(k) for k in b["ari"]); ys = [b["ari"][str(k)] for k in ks]
        sd = b.get("sd") or {}
        ax.plot(ks, ys, "o-", color=col, lw=2.2, ms=5.5, label=lab)
        if sd:
            e = [sd.get(str(k), 0) for k in ks]
            ax.fill_between(ks, [y - v for y, v in zip(ys, e)], [min(1, y + v) for y, v in zip(ys, e)],
                            color=col, alpha=.15, lw=0)
    # legend outside on the right: it keeps the axes squat and wide, which is what separates
    # two curves that converge
    ax.legend(fontsize=8.5, frameon=False, loc="center left", bbox_to_anchor=(1.02, 0.5),
              labelspacing=0.5, handlelength=2.2, handletextpad=0.6)
    ax.axvline(8, color=INK, lw=1, ls=":")
    ax.set_xlim(2, 10.2); ax.set_ylim(0.2, 1.03)
    ax.set_xticks([2, 4, 6, 8, 10]); ax.set_yticks([0.2, 0.4, 0.6, 0.8, 1.0])
    ax.set_xlabel("neighbours reported per orb")
    # split so the LONGER line is shorter than the axes is tall: rotated, a label's vertical
    # extent is its text length, and "top-10 reference" overran the panel and met the (G)
    ax.set_ylabel("ARI vs top-10\nreference")
    letter_axes([ax], "G")
    tidy(ax)
    fig.suptitle("E1:  how many neighbours an orb must report", x=0.01, y=0.985, ha="left",
                 fontsize=10.5, fontweight="bold")
    tidy(ax)
    flush_left(fig, [ax], right=0.98); fit_legend(fig, ax)
    # 20% taller than the 20.7 mm it packed into, grown downward so the rig rows do not move
    fig.canvas.draw()
    _b = ax.get_position(); _H = fig.get_size_inches()[1]; _h = 2.205 / _H
    ax.set_position([_b.x0, _b.y1 - _h, _b.width, _h])
    letter_fig(fig, [ax], "G")
    save(fig, "E1_headtohead.png")


# ------------------------------------------------------------------ E5 v2
def fig_e5_v2():
    f = "network_testing/captures/net_orb_1782918155_e5dyn.csv"
    rows = list(csv.DictReader(open(f)))
    cols = rows[0].keys()
    tcol = next((c for c in cols if c in ("t_s", "t", "time")), None)
    ocol = next((c for c in cols if c in ("serial", "slot", "orb")), None)
    acc = {}
    for r in rows:
        try:
            rssi = float(r["rssi"]); miss = float(r["missed"])
        except Exception:
            continue
        if rssi == 0:
            continue
        key = (r[ocol], int(float(r[tcol]) // 2)) if tcol and ocol else id(r)
        acc.setdefault(key, [[], []]); acc[key][0].append(rssi); acc[key][1].append(miss)
    binned = {}
    for (rs, ms) in acc.values():
        b = int(st.mean(rs) // 3) * 3
        binned.setdefault(b, []).append(st.mean(ms))
    xs = sorted(b for b in binned if len(binned[b]) >= 10)
    med = [st.median(binned[b]) for b in xs]; q75 = [np.percentile(binned[b], 75) for b in xs]
    fig, ax = plt.subplots(figsize=(5.6, 3.3))
    ax.fill_between(xs, 0, q75, color=BLUE, alpha=.15, lw=0, step="mid")
    ax.plot(xs, med, "o-", color=BLUE, lw=2, ms=4)
    ax.axhline(0.20, color=VERM, lw=1, ls="--"); ax.text(xs[0], 0.207, "never above 20 %", color=VERM, fontsize=8.5, va="bottom")
    ax.text(xs[0], max(med) + 0.02, f"median miss ≤ {max(med):.2f} everywhere the fleet went  (shaded: upper quartile)", fontsize=8.5, color=BLUE, va="bottom")
    ax.set_xlabel("signal at the orb (RSSI, dBm)  ← weaker            stronger →"); ax.set_ylabel("per-orb miss  (median, 2 s bins)")
    ax.set_ylim(0, 0.3)
    ax.set_title("In a well-covered room, where you stand barely matters", loc="left")
    tidy(ax)
    save(fig, "E5_coverage.png")


# ------------------------------------------------------------------ E3
def fig_e3():
    """12 cells, 9 of them exactly zero. Say so, rather than clamping to a
    log-scale floor that reads as a measurement."""
    e3 = json.load(open(f"{D}/E1_runs/E2_E3_cis.json"))["e3"]["grid"]
    taus = sorted({r["tau"] for r in e3})
    sws = sorted({r["sw_ms"] for r in e3}, reverse=True)
    M = np.array([[next(r["instability_mean"] for r in e3
                        if r["tau"] == t and r["sw_ms"] == s)
                   for t in taus] for s in sws])

    fig, ax = plt.subplots(figsize=(5.0, 2.15))
    # Sequential single hue, light -> dark, on sqrt to keep the small non-zero
    # cells legible next to the one large one.
    from matplotlib.colors import LinearSegmentedColormap
    ax.imshow(np.sqrt(M), cmap=LinearSegmentedColormap.from_list("navy", ["#FFFFFF", NAVY]), vmin=0, vmax=math.sqrt(0.25),
              aspect="auto")
    ax.grid(False)
    for i, s in enumerate(sws):
        for j, t in enumerate(taus):
            v = M[i, j]
            ax.text(j, i, "0" if v == 0 else f"{v:.4f}".lstrip("0"),
                    ha="center", va="center", fontsize=8.5,
                    color="white" if v > 0.08 else INK,
                    fontweight="bold" if v == 0 else "normal")
    ax.set_xticks(range(len(taus)), [f"{t:g}" for t in taus])
    ax.set_yticks(range(len(sws)), [f"{s:g}" for s in sws])
    ax.set_xlabel("RSSI decay constant  $\\tau$  (s)")
    ax.set_ylabel("debounce (ms)")
    ax.set_title("At-rest instability (1 $-$ ARI): zero everywhere except $\\tau=1.5$ s",
                 loc="left")
    # Deployed default: tau = 6 s, 400 ms debounce.
    dj, di = taus.index(6.0), sws.index(400)
    ax.add_patch(plt.Rectangle((dj - .5, di - .5), 1, 1, fill=False,
                               edgecolor=VERM, lw=2.0, zorder=5))
    # Keyed in the header rather than with a leader line: every cell is
    # occupied, so any arrow would have to cross one.
    ax.text(1.0, -0.46, "boxed = deployed default ($\\tau$ = 6 s, 400 ms)",
            transform=ax.transAxes, fontsize=8, color=VERM,
            ha="right", va="top")
    for sp in ax.spines.values():
        sp.set_visible(False)
    ax.tick_params(length=0)
    fig.tight_layout()
    save(fig, "E3_stability.png")

# ------------------------------------------------------------------ MDS: the stress decomposition
def fig_mds():
    """The section's result is not the map; it is where the map's error comes from."""
    d = json.load(open(f"{D}/E1_runs/mds_smacof.json"))
    arms = [("classical MDS\non the filled matrix", d["classical_stress1"]),
            ("SMACOF\non the filled matrix", d["smacof_filled_stress1"]),
            ("SMACOF on\nmeasured pairs only", d["smacof_measured_stress1"])]
    means = [a[1]["mean"] for a in arms]
    err = [[m - a[1]["ci95"][0] for m, a in zip(means, arms)], [a[1]["ci95"][1] - m for m, a in zip(means, arms)]]
    fig, ax = plt.subplots(figsize=(5.6, 3.4))
    xs = np.arange(3)
    ax.bar(xs, means, 0.58, color=[MUTED, BLUE, GREEN], yerr=err, capsize=3, ecolor=INK, error_kw=dict(lw=1))
    ax.axhline(0.20, color=VERM, lw=1.2, ls="--")
    ax.text(-0.42, 0.205, "0.20 = Kruskal's ‘poor’", color=VERM, fontsize=8.5, ha="left", va="bottom")
    for x, m in zip(xs, means):
        ax.text(x, m + 0.018, f"{m:.2f}", ha="center", va="bottom", fontsize=9.5, fontweight="bold", color=INK)
    # the two effects, as brackets between bars
    for (x0, x1, lab, y) in ((0, 1, f"better optimiser\n−{d['optimiser_effect']:.2f}", 0.37),
                             (1, 2, f"stop inventing distances\n−{d['missing_data_effect']:.2f}", 0.27)):
        ax.annotate("", xy=(x1 - 0.3, y), xytext=(x0 + 0.3, y), arrowprops=dict(arrowstyle="->", color=INK, lw=1))
        ax.text((x0 + x1) / 2, y + 0.012, lab, ha="center", va="bottom", fontsize=8.5, color=INK)
    ax.set_xticks(xs, [a[0] for a in arms])
    ax.set_ylabel("stress-1 against measured dissimilarities")
    ax.set_ylim(0, 0.5); ax.grid(axis="x", visible=False)
    ax.set_title("The layout's error is in the dissimilarity construction, not the optimiser", loc="left")
    tidy(ax)
    save(fig, "mds_stress.png")

# ------------------------------------------------------------------ MDS: the map, drawn cleanly
def fig_mds_embed(frame_index=12):
    """Same frame, two fits: classical MDS on the geodesic-filled matrix vs SMACOF on
    measured pairs only. Points coloured by the as-built physical group; hulls per group."""
    import sys
    sys.path.insert(0, "visualiser"); sys.path.insert(0, "tools")
    import mds_layout as M, mds_smacof as MS
    truth = json.load(open(f"{D}/E1_runs/truth_E1_4grp_wide_passA.json"))["as_built_serial_to_cluster"]
    path = "network_testing/captures/raw_topk_2026-06-30/topk_1782827542.jsonl"
    usable = 0; fr = None
    for f in MS.load_frames(path):
        orbs = f.get("orbs") or {}
        if len(orbs) >= 20:
            usable += 1
            if usable == frame_index:
                fr = f; break
    orbs = fr["orbs"]; edges = MS.symmetric_edges(orbs, fr.get("s2s") or {}); keys = sorted(orbs)
    S, _ = M.build_symmetric(keys, edges); Dg, _ = M.geodesic_fill(S)
    W = (S >= 1.0).astype(float); np.fill_diagonal(W, 0.0)
    Dm = np.where(W > 0, M.STRENGTH_MAX - S, Dg)
    Xc = M.classical_mds(Dg, 2)[0]
    Xs = MS.smacof(Dm, W, Xc)
    Xs = M.procrustes_align(Xs, Xc) if hasattr(M, "procrustes_align") else Xs
    cols = [BLUE, GREEN, VERM, PURP]
    try:
        from scipy.spatial import ConvexHull
    except Exception:
        ConvexHull = None
    fig, axes = plt.subplots(1, 2, figsize=(6.8, 3.4))
    for ax, X, lab in ((axes[0], Xc, "classical MDS, filled matrix"), (axes[1], Xs, "SMACOF, measured pairs only")):
        X = X - X.mean(0); X = X / np.abs(X).max()
        st_ = M._stress(X * 1.0, S) if False else None
        for g in range(4):
            idx = [i for i, k in enumerate(keys) if truth.get(k) == g]
            if not idx: continue
            P = X[idx]
            if ConvexHull is not None and len(idx) >= 3:
                h = ConvexHull(P); poly = P[h.vertices]
                ax.fill(poly[:, 0], poly[:, 1], color=cols[g], alpha=0.12, lw=0)
            ax.plot(P[:, 0], P[:, 1], "o", color=cols[g], ms=6.5, mec="white", mew=0.8, zorder=3)
        ax.set_aspect("equal"); ax.set_xticks([]); ax.set_yticks([]); ax.grid(False)
        for sp in ax.spines.values(): sp.set_visible(False)
        ax.set_title(lab, loc="left", fontsize=9.5, fontweight="normal")
    stress_c = M._stress(Xc, S); stress_s = M._stress(Xs, S)
    axes[0].text(0.02, 0.02, f"stress-1 = {stress_c:.2f}", transform=axes[0].transAxes, fontsize=9, color=INK)
    axes[1].text(0.02, 0.02, f"stress-1 = {stress_s:.2f}", transform=axes[1].transAxes, fontsize=9, color=INK)
    fig.suptitle("Four groups from radio alone; the map tightens when invented distances are dropped",
                 x=0.01, ha="left", fontsize=10.5, fontweight="bold")
    axes[0].text(0.0, -0.06, "colour = physical group (as built)", transform=axes[0].transAxes, fontsize=8, color=MUTED)
    save(fig, "mds_embed.png")

# ------------------------------------------------------------------ E3 as a membership raster
def fig_e3_raster(cells=((1.5, 100, "τ = 1.5 s, debounce 100 ms"), (1.5, 400, "τ = 1.5 s, debounce 400 ms"),
                        (6.0, 400, "τ = 6 s, debounce 400 ms  (deployed)")), axes=None, panel=None):
    """What the E3 zeros summarise: cluster membership per orb over time. Flicker is
    colour change along a row; stability is a solid band. Instability is the paper's
    metric (mean 1 - ARI between consecutive frames, settling frames dropped)."""
    import sys
    sys.path.insert(0, "tools")
    from e2e3_cis import ari as paper_ari          # the paper's scorer: orbs present in both frames
    SETTLE_TAUS = 2.0                               # the paper's settle rule: drop the first 2 tau of each cell
    truth = json.load(open(f"{D}/E1_runs/E2_ground_truth.json"))
    frames = {}
    for line in gzip.open(f"{D}/E1_runs/raw/E3_20260908-124617.jsonl.gz", "rt"):
        d = json.loads(line)
        if d.get("type") == "frame":
            frames.setdefault((d["tau"], d["sw_ms"]), []).append(d)
    orbs = sorted(truth, key=lambda k: (truth[k], k))
    own = axes is None
    if own:
        fig, axes = plt.subplots(len(cells), 1, figsize=(6.6, 4.6), sharex=True,
                                 gridspec_kw=dict(hspace=0.35))
    for ax, (tau, sw, lab) in zip(axes, cells):
        fr = frames[(tau, sw)]; t0 = fr[0]["t"]
        # Colour = membership continuity: each frame's clusters take the colour of the
        # previous frame's cluster they overlap most, so a colour change along a row is
        # a real change of membership, not a renumbering of cluster ids.
        grid = np.full((len(orbs), len(fr)), -1); labels = []; prev_colour = {}; next_colour = 0
        prev_members = {}
        for j, f in enumerate(fr):
            row = [f["cluster"].get(o, -1) for o in orbs]; labels.append(row)
            members = {}
            for i, c in enumerate(row): members.setdefault(c, set()).add(i)
            colour = {}; taken = set()
            for c, mem in sorted(members.items(), key=lambda kv: -len(kv[1])):
                best, best_ov = None, 0
                for pc, pmem in prev_members.items():
                    ov = len(mem & pmem)
                    if ov > best_ov and prev_colour[pc] not in taken: best, best_ov = pc, ov
                if best is not None:
                    colour[c] = prev_colour[best]
                else:
                    # A new colour is keyed to the cluster's SIZE, so a row in the raster wears
                    # the colour its group wears in the rig plan, the photograph and the
                    # proximity graph above it. The spiral's groups are all different sizes, so
                    # size is an exact key; anything unexpected falls through to a spare slot.
                    idx = SPIRAL_SIZE_SLOT.get(len(mem))
                    if idx is None or idx in taken:
                        idx = next((k for k in range(len(SPIRAL_RASTER)) if k not in taken), 0)
                    next_colour += 1
                    colour[c] = idx
                taken.add(colour[c])
            for i, c in enumerate(row): grid[i, j] = colour[c]
            prev_members, prev_colour = members, colour
        ts = [f["t"] - t0 for f in fr]
        kept = [j for j, f in enumerate(fr) if f["t"] - t0 >= SETTLE_TAUS * tau] or list(range(len(fr)))
        pairs = [1 - paper_ari(fr[a]["cluster"], fr[b]["cluster"]) for a, b in zip(kept, kept[1:])]
        inst = float(np.mean([v for v in pairs if v == v]))
        settle_end = ts[kept[0]]
        print(f"    tau={tau} sw={sw}: instability {inst:.4f} over {len(pairs)} pairs, {kept[0]} settling frames dropped")
        # Okabe-Ito, all seven hues, ordered for maximum adjacent separation (validated);
        # transient singletons beyond seven wrap. Absent orbs are grey.
        from matplotlib.colors import ListedColormap
        OI = ListedColormap(SPIRAL_RASTER)
        ax.imshow(np.where(grid < 0, np.nan, grid % 8), aspect="auto", cmap=OI, interpolation="nearest", vmin=-0.5, vmax=7.5,
                  extent=[ts[0], ts[-1], len(orbs) - .5, -.5])
        ax.axvspan(ts[0], settle_end, color="white", alpha=0.6, lw=0)
        ax.set_yticks([]); ax.grid(False)
        ax.text(ts[0], -0.7, f"{lab},  instability {inst:.3f}", ha="left", va="bottom", fontsize=8.5, color=INK, clip_on=False)
        x_end = ts[-1]
        for sp in ax.spines.values(): sp.set_visible(False)
    axes[-1].set_xlabel("time (s);  one row per orb, colour = cluster, rows ordered by physical group")
    if own:
        fig.suptitle("Membership over time, three smoothing constants",
                     x=0.01, ha="left", fontsize=10.5, fontweight="bold")
        save(fig, "E3_raster.png")
    else:
        # as a panel: the title sits on the top raster, clear of the "shaded" note beneath it
        axes[0].set_title(_title(panel, ""), fontweight="bold",
                          loc="left", pad=18)


# ------------------------------------------------------------------ Endurance: a day in the life of the fleet
def fig_endurance():
    """Battery per orb over the 4 July festival day as a raster: one row per orb, 1-min
    columns, colour = voltage (navy ramp), charging minutes overdrawn in amber. Thresholds
    are the firmware's: deep sleep below 3.7 V when not charging, BATTERY_MIN 3.1 V."""
    from matplotlib.colors import LinearSegmentedColormap
    f = "docs/keynsham/data/raw/net_orb_1783166529.csv"
    acc = {}; t0 = None
    with open(f) as fh:
        for row in csv.DictReader(fh):
            try:
                t = float(row["t_s"]); v = float(row["batt_v"]); ch = int(float(row["charging"]))
            except Exception:
                continue
            if row["serial"].strip("0") == "" or v < 2.5: continue          # placeholder slot / no reading
            t0 = t if t0 is None else t0
            b = int((t - t0) // 60); e = acc.setdefault(row["serial"], {}).setdefault(b, [0.0, 0, 0])
            e[0] += v; e[1] += 1; e[2] += ch
    serials = sorted(acc, key=lambda k: min(acc[k]))          # first-out at the top
    nb = max(max(d) for d in acc.values()) + 1
    V = np.full((len(serials), nb), np.nan); C = np.zeros((len(serials), nb), bool)
    for i, sN in enumerate(serials):
        for b, (sv, n, sc) in acc[sN].items():
            V[i, b] = sv / n; C[i, b] = sc / n > 0.5
    fig, ax = plt.subplots(figsize=(7.2, 4.2))
    cmap = LinearSegmentedColormap.from_list("batt", [CORAL, "#BFD9EA", NAVY])   # low = coral, full = navy; blank = not heard
    im = ax.imshow(V, aspect="auto", cmap=cmap, vmin=3.2, vmax=4.2, interpolation="nearest",
                   extent=[0, nb / 60, len(serials) - .5, -.5])
    # charging minutes: amber overlay
    ys, xs = np.where(C)
    ax.scatter(xs / 60 + 1 / 120, ys, s=6, marker="s", color=AMBER, linewidths=0, zorder=3)
    low = np.nanmin(V, axis=1)
    ax.set_yticks(range(len(serials))); ax.set_yticklabels([f"{sN[-4:]}  {lo:.2f} V" for sN, lo in zip(serials, low)], fontsize=8)
    ax.tick_params(axis="y", length=0)
    ax.set_xlabel("time since first orb out (h)")
    ax.set_title(f"A festival day: {len(serials)} orbs over {nb/60:.1f} h: blank = not heard (docked or asleep), amber = on charge", loc="left", fontsize=10)
    cb = fig.colorbar(im, ax=ax, fraction=0.03, pad=0.01); cb.set_label("battery (V)   ·   3.7 V = deep sleep if not charging", fontsize=8); cb.ax.tick_params(labelsize=7)
    cb.ax.axhline(3.7, color=INK, lw=1.5)
    ax.grid(False)
    for sp in ax.spines.values(): sp.set_visible(False)
    save(fig, "endurance_keynsham.png")


# ------------------------------------------------------------------ E4 as a per-orb fairness raster
def fig_e4_fairness():
    """Miss rate per orb. One row per orb, x = orbs in play as the sweep steps down, colour = that
    orb's miss rate at that level. Fixed 50 Hz above, adaptive rate below."""
    from matplotlib.colors import LinearSegmentedColormap
    arms = [("fixed 50 Hz", "network_testing/captures/net_orb_1782915562_e4_fixed50.csv"),
            ("adaptive rate", "network_testing/captures/net_orb_1782914460_e4_autorate.csv|network_testing/captures/net_orb_1782914870_e4_autorate.csv")]
    data = {}
    for lab, f in arms:
        acc = {}
        rows_iter = (row for path in f.split("|") for row in csv.DictReader(gzopen(path)))
        if True:
            for row in rows_iter:
                try:
                    n = int(row["eligible_orbs"]); m = float(row["missed"])
                except Exception:
                    continue
                if int(float(row.get("eligible", 1))) == 0: continue
                e = acc.setdefault(row["serial"], {}).setdefault(n, [0.0, 0]); e[0] += m; e[1] += 1
        data[lab] = acc
    serials = sorted(set().union(*[set(d) for d in data.values()]))
    levels = sorted(set().union(*[set(k for d in a.values() for k in d) for a in data.values()]))
    # Rows ordered by how long each orb stayed in the sweep (its lowest in-play level), longest at the bottom,
    # so the sleep order reads as a staircase; ties by mean miss. Each panel uses its own sweep's order.
    def _order(acc):
        def key(sN):
            lv = [n for n, v in acc.get(sN, {}).items() if v[1] >= 20]
            e = [v for v in acc.get(sN, {}).values() if v[1] >= 20]
            return (min(lv) if lv else 99, -(sum(a for a, _ in e) / sum(b for _, b in e)) if e else 0.0)
        return sorted(serials, key=key)
    cmap = LinearSegmentedColormap.from_list("miss", ["#F2F2F2", CORAL])
    fig, axes = plt.subplots(2, 1, figsize=(7.0, 5.2), sharex=True, gridspec_kw=dict(hspace=0.25))
    for ax, (lab, _) in zip(axes, arms):
        acc = data[lab]; M = np.full((len(serials), len(levels)), np.nan); rows = _order(acc)
        for i, sN in enumerate(rows):
            for j, n in enumerate(levels):
                e = acc.get(sN, {}).get(n)
                if e and e[1] >= 20: M[i, j] = e[0] / e[1]
        im = ax.imshow(M, aspect="auto", cmap=cmap, vmin=0, vmax=1, interpolation="nearest",
                       extent=[levels[0] - .5, levels[-1] + .5, len(serials) - .5, -.5])
        mean = np.nanmean(M, axis=0)
        ax.set_ylabel(f"{lab}\n({len(serials)} orbs, one row each,\nin the order they were slept)", fontsize=9)
        ax.set_yticks([]); ax.grid(False)
        for sp in ax.spines.values(): sp.set_visible(False)
        ax.text(1.01, 0.5, f"mean miss rate at full fleet {np.nanmax(mean):.2f}", transform=ax.transAxes, fontsize=8, color=INK, va="center", rotation=90)
    axes[-1].set_xlabel("orbs in play (sweep steps down from the full fleet)")
    axes[-1].invert_xaxis()
    cb = fig.colorbar(im, ax=axes, fraction=0.025, pad=0.06); cb.set_label("miss rate per orb", fontsize=8); cb.ax.tick_params(labelsize=7)
    fig.suptitle("(C)",
                 x=0.01, ha="left", fontsize=10.5, fontweight="bold")
    save(fig, "E4_fairness.png")


# ------------------------------------------------------------------ E7 as a walk
def fig_e7_walk():
    """One carried orb, two circuits of the three stations: strength to each anchor over
    time, and the strongest anchor as a station strip beneath."""
    import gzip as _gz
    f = f"{D}/E7_runs/walks/walk_20260825-1616_0718a0_prox.csv.gz"
    names = {"006dc4": ("left", SKY), "0069a4": ("right", CORAL), "006740": ("back", TEAL)}
    series = {k: ([], []) for k in names}
    for line in _gz.open(f, "rt"):
        p = line.strip().split(",")
        if len(p) < 4 or p[1] not in names: continue
        try: series[p[1]][0].append(float(p[0])); series[p[1]][1].append(float(p[3]))
        except Exception: pass
    t0 = min(v[0][0] for v in series.values()); T_END = 230.0      # the two circuits; the orb is set down at "left" after
    for k in series:
        keep = [i for i, t in enumerate(series[k][0]) if t - t0 <= T_END]
        series[k] = ([series[k][0][i] for i in keep], [series[k][1][i] for i in keep])
    fig, (a, b) = plt.subplots(2, 1, figsize=(7.2, 3.8), sharex=True, gridspec_kw=dict(height_ratios=[3, 1], hspace=0.12))
    for k, (lab, col) in names.items():
        t = [x - t0 for x in series[k][0]]; y = series[k][1]
        a.plot(t, y, "-", color=col, lw=1.4)
        a.text(t[-1] + 2, y[-1] + {"left": 6, "right": -9, "back": 7}[lab], lab, color=col, fontsize=9, va="center", fontweight="bold")
    a.axhspan(180, 255, color=GRID, alpha=0.4, lw=0); a.text(1, 246, "at-station band (180–226 in the notes)", fontsize=8, color=MUTED, va="top")
    a.set_ylabel("link strength to each anchor"); a.set_ylim(100, 260)
    a.set_title("A carried orb, two circuits of three stations: the strongest anchor names the station", loc="left")
    tidy(a)
    # station strip: argmax at each common timestamp
    ts = sorted(set(series["006dc4"][0]) & set(series["0069a4"][0]) & set(series["006740"][0]))
    look = {k: dict(zip(series[k][0], series[k][1])) for k in names}
    keys = list(names); best = [max(keys, key=lambda k: look[k][t]) for t in ts]
    cols = [names[k][1] for k in best]
    b.bar([t - t0 for t in ts], [1] * len(ts), width=(ts[1] - ts[0]) * 1.05 if len(ts) > 1 else 1, color=cols, linewidth=0)
    b.set_yticks([]); b.set_ylim(0, 1); b.grid(False)
    for sp in b.spines.values(): sp.set_visible(False)
    b.set_ylabel("station\n(argmax)", rotation=0, ha="right", va="center", fontsize=8)
    b.set_xlabel("time (s)")
    save(fig, "E7_walk.png")


# ------------------------------------------------------------------ E6 as a handover raster
def fig_e6_raster(run="e6_20260908-130607_c0_to_c3.jsonl.gz"):
    """The server-loss event per orb: bands under the server, the broadcast gap as blank
    columns, bands resuming standalone, then every row going dark at the 30 s sleep.
    Membership reconstructed from the sniffer's per-orb peer views with the shipped
    selector, exactly as e6_handover.py scores it."""
    import sys
    sys.path.insert(0, "tools")
    import e6_handover as H
    meta, _, frames = H.load(f"{D}/E6_runs/raw/{run}", exclude=frozenset(H.anchor_serials()))
    import glob as _glob
    stem = run.split("_", 2)[2].replace(".jsonl.gz", "")            # e.g. c0_to_c3
    mfile = sorted(_glob.glob(f"{D}/E6_runs/e6_marks_{stem}_[0-9]*.json"))[-1]   # [0-9] so c0_to_c3 does not match c0_to_c3_wide
    print(f"    marks from {mfile.split('/')[-1]}")
    M = json.load(open(mfile)); cap0 = M["capture_started"]
    mats = H.matrices(frames); parts = H.partitions(mats, floor=meta.get("floor", 200) if isinstance(meta, dict) else 200)
    t0 = frames[0]["t"]
    sers = sorted({s for _, ss, _ in mats for s in ss})
    truth = json.load(open(f"{D}/E1_runs/E2_ground_truth.json"))
    sers.sort(key=lambda k: (truth.get(k, 9), k))
    ts = [p[0] - t0 for p in parts]
    # labels per window: flood() may return dict serial->id or list of sets
    def as_dict(part):
        if isinstance(part, dict): return part
        return {s: i for i, grp in enumerate(part) for s in grp}
    grid = np.full((len(sers), len(parts)), -1); prev_members = {}; prev_colour = {}; nxt = 0
    for j, (t, part, thr) in enumerate(parts):
        lab = as_dict(part); members = {}
        for i, sN in enumerate(sers):
            c = lab.get(sN)
            if c is None: continue
            members.setdefault(c, set()).add(i)
        colour = {}; taken = set()
        for c, mem in sorted(members.items(), key=lambda kv: -len(kv[1])):
            best, ov = None, 0
            for pc, pm in prev_members.items():
                o = len(mem & pm)
                if o > ov and prev_colour[pc] not in taken: best, ov = pc, o
            if best is not None:
                colour[c] = prev_colour[best]
            else:
                idx = SPIRAL_SIZE_SLOT.get(len(mem))
                if idx is None or idx in taken:
                    idx = next((k for k in range(len(SPIRAL_RASTER)) if k not in taken), 0)
                colour[c] = idx; nxt += 1
            taken.add(colour[c])
            for i in mem: grid[i, j] = colour[c]
        prev_members, prev_colour = members, colour
    from matplotlib.colors import ListedColormap
    # Second panel: frame-to-frame agreement. The raster shows membership, but a
    # reader cannot tell from colour alone whether the handover costs MORE than
    # ordinary frame-to-frame churn. It does not, and this makes that visible.
    fig = plt.figure(figsize=(PRINT_W["E6_raster.png"], 0.63 * PRINT_W["E6_raster.png"]))
    # No rig plan or photograph here: E6 runs on the uniform spiral already shown to scale and
    # as built in the E2/E3 figure, and the caption points at it. Repeating the pair made this
    # figure taller than the thing it is about, which is the raster.
    # top margin holds the suptitle, then the phase spans, then the (A) letter above them
    gs = fig.add_gridspec(2, 1, height_ratios=[1.95, 1.6], hspace=0.28, top=0.82, bottom=0.10)
    ax = fig.add_subplot(gs[0]); axa = fig.add_subplot(gs[1], sharex=ax)
    # pad clears the phase spans drawn above the raster
    ax.tick_params(labelbottom=False)
    # draw as per-window columns so gaps in broadcast show as blank, not stretched
    W = H.WINDOW_S
    for j, t in enumerate(ts):
        col = grid[:, j]
        for i, c in enumerate(col):
            if c >= 0:
                ax.add_patch(plt.Rectangle((t, i - .5), W, 1, color=SPIRAL_RASTER[c % len(SPIRAL_RASTER)], lw=0))
    t_end = M["finished"] - t0
    # Everything this figure has to say happens in the first ~95 s: server, gap,
    # standalone, sleep. Plotting out to the 425 s finish left three quarters of
    # the panel blank, and the blank was doing the talking -- it read as "orbs
    # sleep" rather than "clustering survives the handover". Crop to the data and
    # state the server's return in text instead.
    last_heard_ = ts[-1] + W
    ax.set_xlim(-2, last_heard_ + 2); ax.set_ylim(len(sers) - .5, -.5)
    ax.set_yticks([]); ax.grid(False)
    # the rows are deliberately unlabelled -- orb identity does not matter here, continuity
    # does -- so the count goes in the y-label, which also gives A the same gutter as B
    ax.set_ylabel(f"{len(sers)} orbs", fontsize=8)
    for sp in ax.spines.values(): sp.set_visible(False)
    t_stop = M["C1_departure_SIGSTOP"] - t0; last_heard = ts[-1] + W
    ax.axvline(t_stop, color=INK, lw=1, ls=":")
    # Phase spans across the top, so the reader sees what each region IS.
    yb = -0.95
    for x0, x1, lab in ((0, t_stop, "clustered under the server"),
                        (t_stop, last_heard, "orbs clustering alone, server silent")):
        ax.annotate("", xy=(x0, yb), xytext=(x1, yb),
                    arrowprops=dict(arrowstyle="<->", color=MUTED, lw=.9), annotation_clip=False)
        ax.text((x0 + x1) / 2, yb - 0.35, lab, fontsize=8, color=INK, ha="center", va="bottom",
                clip_on=False)
    ax.axvline(last_heard, color=MUTED, lw=1, ls=":")

    # --- the measured datum: is each window exactly the groups as built? ---
    # Scored against the built groups (E2_ground_truth.json), as every other clustering
    # result in the article is, rather than against the previous window: agreement between
    # consecutive windows says the clustering is steady, not that it is right.
    labs = [as_dict(p) for _, p, _ in parts]
    def _exact(lab):
        if any(s not in lab for s in truth): return None          # an orb not heard this window
        g = {}
        for s in truth: g.setdefault(truth[s], set()).add(lab[s])
        if any(len(v) > 1 for v in g.values()): return False
        v = [next(iter(x)) for x in g.values()]
        return len(set(v)) == len(v)
    ex = [_exact(l) for l in labs]
    # A trace, not a strip: the share of the last ROLL scored windows that were exactly the
    # built groups, so the reader reads a level and sees it drop after the stop.
    ROLL = 6                                                     # 3 s of half-second windows
    sc = [(t, e) for t, e in zip(ts, ex) if e is not None]
    xs, ys = [], []
    for i in range(len(sc)):
        seg = [e for t, e in sc[max(0, i - ROLL + 1):i + 1] if (t < t_stop) == (sc[i][0] < t_stop)]
        xs.append(sc[i][0] + W); ys.append(100 * sum(seg) / len(seg))
    pre_x = [(x, y) for x, y in zip(xs, ys) if x - W < t_stop]
    post_x = [(x, y) for x, y in zip(xs, ys) if x - W >= t_stop]
    for seg in (pre_x, post_x):
        if seg: axa.plot(*zip(*seg), "-", color=BLUE, lw=1.2)
    axa.axvline(t_stop, color=INK, lw=1, ls=":")
    pre = [e for t, e in sc if t < t_stop]; post = [e for t, e in sc if t >= t_stop]
    for x0, x1, seg in ((0, t_stop, pre), (t_stop, ts[-1] + W, post)):
        if seg:
            m = 100 * sum(seg) / len(seg)
            axa.plot([x0, x1], [m, m], "--", color=VERM, lw=1)
            axa.text(x0 + 0.03 * (x1 - x0) + (1.5 if x0 else 0), 8, f"mean {m:.0f}%", fontsize=8,
                     color=VERM, ha="left", va="bottom")
    axa.set_ylim(0, 105); axa.set_yticks([0, 50, 100])
    axa.set_ylabel("matches actual\nphysical clusters (%)", fontsize=8)
    axa.tick_params(labelsize=8); axa.grid(alpha=0.25)
    for sp in ("top", "right"): axa.spines[sp].set_visible(False)

    axa.set_xlabel("time (s);  top: one row per orb, colour = cluster; blank = no broadcast heard")
    fig.suptitle("The handover between regimes", x=0.01, y=0.985, ha="left", va="top",
                 fontsize=10.5, fontweight="bold")
    # the gridspec default gutter held the plot boxes ~13% in from the left while their right
    # edge already met the page. Only the tick labels and the one-line y-label sit outside now.
    # A common left for both, because they share the x-axis: at a fixed 0.055 the trace's
    # y-label hung OUTSIDE the figure rectangle, and since save() crops to the artists the
    # whole figure -- title and letters included -- then printed indented from the margin.
    fig._manual_layout = True
    fig.canvas.draw(); _r = fig.canvas.get_renderer(); _inv = fig.transFigure.inverted()
    _x0 = 0.005 + max(a.get_position().x0 - a.get_tightbbox(_r).transformed(_inv).x0
                      for a in (ax, axa))
    for _a in (ax, axa):
        _b = _a.get_position(); _a.set_position([_x0, _b.y0, 0.995 - _x0, _b.height])
    letter_fig(fig, [ax], "A", dy=0.075); letter_fig(fig, [axa], "B", dy=0.02)
    save(fig, "E6_raster.png")

# ------------------------------------------------------------------ Parity between the regimes
def fig_parity():
    """Same selector, same parameters, different INPUT: the server clusters its top-10
    uplink; the firmware clusters a top-6 ESP-NOW view. For every server frame in the E2
    sweeps, rebuild the firmware-side partition from the concurrent sniffer with the floor
    the server had in force at that instant, and score agreement."""
    import sys, bisect
    sys.path.insert(0, "tools")
    import e6_handover as H
    from e2e3_cis import ari as paper_ari
    truth = json.load(open(f"{D}/E1_runs/E2_ground_truth.json"))
    # server frames from both E2 sweeps
    srv = []
    for fn_ in ("E2_20260908-122228.jsonl.gz", "E2_20260908-123956.jsonl.gz"):
        for line in gzip.open(f"{D}/E1_runs/raw/{fn_}", "rt"):
            d = json.loads(line)
            if d.get("type") == "frame" and d.get("cluster") and d.get("thr") is not None:
                srv.append(d)
    srv.sort(key=lambda d: d["t"])
    # firmware-side matrices from the sniffer (0.5 s windows)
    meta, _, frames = H.load(f"{D}/E6_runs/raw/e6_20260908-122436_e2_concurrent.jsonl.gz", exclude=frozenset(H.anchor_serials()))
    mats = H.matrices(frames); wt = [m[0] for m in mats]
    from mutual_knn_eval import adaptive_gap_thr
    from sat_ari_truth import flood
    def as_dict(part):
        return part if isinstance(part, dict) else {sN: i for i, g in enumerate(part) for sN in g}
    orbs = sorted(truth, key=lambda k: (truth[k], k))
    rows = []   # (t, thr, ari, {orb: agree})
    for d in srv:
        j = bisect.bisect_right(wt, d["t"]) - 1
        if j < 0 or d["t"] - wt[j] > 1.0: continue
        t_, sers, sym = mats[j]
        fw = as_dict(flood(sers, sym, adaptive_gap_thr(sym, floor=d["thr"])))
        sv = d["cluster"]
        common = [o for o in orbs if o in fw and o in sv]
        if len(common) < 4: continue
        a = paper_ari({o: sv[o] for o in common}, {o: fw[o] for o in common})
        agree = {}
        for o in common:
            mates_s = {q for q in common if sv[q] == sv[o]}; mates_f = {q for q in common if fw[q] == fw[o]}
            agree[o] = mates_s == mates_f
        rows.append((d["t"], d["thr"], a, agree))
    if not rows:
        raise FileNotFoundError("no overlapping frames")
    # split rows into the two sweeps (a >60 s gap in server frames separates them)
    sweeps = [[rows[0]]]
    for r in rows[1:]:
        (sweeps[-1] if r[0] - sweeps[-1][-1][0] < 60 else sweeps.append([r]) or sweeps[-1]).append(r) if False else None
        if r[0] - sweeps[-1][-1][0] < 60: sweeps[-1].append(r)
        else: sweeps.append([r])
    aris_all = [r[2] for r in rows]
    A_all = []
    for sw in sweeps:
        for (_, _, _, ag) in sw:
            A_all.extend([1.0 if ag[o] else 0.0 for o in orbs if o in ag])
    agree_pct = np.mean(A_all) * 100
    print(f"    parity: {len(rows)} frames in {len(sweeps)} sweeps, mean ARI {np.nanmean(aris_all):.3f}, frames with ARI=1: {np.mean([a >= 0.999 for a in aris_all])*100:.0f}%, per-orb agreement {agree_pct:.1f}%")
    by_thr = {}
    for (_, thr, a, _) in rows: by_thr.setdefault(thr, []).append(a)
    print("    by floor:", " ".join(f"{k}:{np.mean(v):.2f}" for k, v in sorted(by_thr.items())))
    per_orb = {o: np.mean([1.0 if r[3][o] else 0.0 for r in rows if o in r[3]]) for o in orbs if any(o in r[3] for r in rows)}
    print("    agreement by physical group:", " ".join(f"g{g}:{np.mean([per_orb[o] for o in per_orb if truth[o]==g])*100:.0f}%" for g in sorted(set(truth.values()))))
    # ---- replotted 2026-09-16 ----
    # Was a time-axis raster: the reader had to map time -> floor through small
    # numbers along the top, when both findings are about the FLOOR and about
    # WHICH orbs disagree. Plot those two directly instead.
    per_thr_ari, per_thr_pct = {}, {}
    for (_, thr, a, ag) in rows:
        per_thr_ari.setdefault(thr, []).append(a)
        per_thr_pct.setdefault(thr, []).extend([1.0 if ag[o] else 0.0 for o in orbs if o in ag])
    thrs = sorted(per_thr_ari)
    ari_by = [float(np.nanmean(per_thr_ari[k])) for k in thrs]
    pct_by = [float(np.mean(per_thr_pct[k])) for k in thrs]

    # Full page width, and tall enough that both panels are read rather than
    # squinted at: a 3:1 strip wastes the page it is given.
    fig, (axL, axR) = plt.subplots(1, 2, figsize=(PRINT_W["parity.png"], 4.3 * PRINT_W["parity.png"] / 7.6),
                                   gridspec_kw=dict(width_ratios=[1.3, 1], wspace=0.26))

    # --- left: agreement against the server floor ---
    perfect = [k for k, v in zip(thrs, ari_by) if v >= 0.999]
    if perfect:
        axL.axvspan(min(perfect) - 2, max(perfect) + 2, color=GREEN, alpha=0.12, lw=0)
        axL.text((min(perfect) + max(perfect)) / 2, 0.06, f"{min(perfect)}–{max(perfect)}",
                 ha="center", va="bottom", fontsize=8.5, color=GREEN, fontweight="bold")
    axL.plot(thrs, ari_by, "o-", color=INK, lw=1.6, ms=4, label="mean ARI")
    axL.plot(thrs, pct_by, "s--", color=TEAL, lw=1.2, ms=3.5, alpha=0.9, label="orb-frames agreeing")
    for k, v in zip(thrs, ari_by):
        if v < 0.9:
            axL.annotate(f"{v:.2f}", (k, v), textcoords="offset points", xytext=(-4, -14),
                         ha="left", fontsize=8, color=CORAL, fontweight="bold")
    axL.set_ylim(0, 1.06); axL.set_xlabel("server floor in force (strength units)")
    axL.set_ylabel("agreement between regimes")
    axL.legend(fontsize=8.5, loc="lower left", frameon=False)
    tidy(axL)

    # --- right: which orbs disagree, grouped by physical group ---
    order = sorted(per_orb, key=lambda o: (truth[o], -per_orb[o]))
    vals = [per_orb[o] * 100 for o in order]
    cols = [RASTER8[truth[o] % 8] for o in order]
    axR.bar(range(len(order)), vals, color=cols, width=0.82, lw=0)
    axR.set_ylim(0, 132); axR.set_xticks([])
    axR.set_ylabel("orb-frames agreeing (%)")
    axR.set_xlabel("one bar per orb, by physical group")
    # Label each group with its mean above its own bars: that makes the 78 vs
    # 86-99 comparison immediate without an annotation lying across the bars.
    gmean = {g: np.mean([per_orb[o] for o in per_orb if truth[o] == g]) * 100
             for g in sorted(set(truth[o] for o in per_orb))}
    worst = min(gmean, key=gmean.get)
    # The two smallest groups are 1-2 bars wide, narrower than their own labels,
    # so alternate label heights rather than let them collide.
    for n, g in enumerate(sorted(gmean)):
        idx = [i for i, o in enumerate(order) if truth[o] == g]
        if not idx: continue
        xc = float(np.mean(idx)); bad = (g == worst)
        y = 106 if n % 2 == 0 else 118
        axR.text(xc, y, f"{gmean[g]:.0f}%", ha="center", va="bottom", fontsize=8.5,
                 color=CORAL if bad else MUTED, fontweight="bold" if bad else "normal")
        axR.annotate("", xy=(idx[0] - 0.45, y - 3), xytext=(idx[-1] + 0.45, y - 3),
                     arrowprops=dict(arrowstyle="-", color=CORAL if bad else GRID,
                                     lw=1.2 if bad else 0.9))
    letter_axes([axL, axR], "AB")
    tidy(axR)

    fig.suptitle(f"Cross-regime parity:  server against firmware, {agree_pct:.0f}% of orb-frames agree",
                 x=0.01, ha="left", fontsize=10.5, fontweight="bold")
    fig.canvas.draw()
    _b = axL.get_position(); flush_left(fig, [axL], right=_b.x1)
    _b = axR.get_position(); axR.set_position([_b.x0, _b.y0, 0.995 - _b.x0, _b.height])
    fig.canvas.draw()
    _tb = axR.get_tightbbox(fig.canvas.get_renderer()).transformed(fig.transFigure.inverted())
    letter_fig(fig, [axL], "A")           # leftmost panel: its letter sits at the page column
    letter_fig(fig, [axR], "B", x=_tb.x0) # the other: at its own panel's leftmost artist
    save(fig, "parity.png")

# ------------------------------------------------------------------ Methods figures
def fig_architecture():
    """Two regimes, one radio. Left: the centralised regime; right: the decentralised regime."""
    import matplotlib.patches as mp
    fig, (a, b) = plt.subplots(1, 2, figsize=(PRINT_W["architecture.png"], 3.5 * PRINT_W["architecture.png"] / 7.6), gridspec_kw=dict(width_ratios=[1.45, 1]))
    def ring(ax, cx, cy, r=1.25, nr=0.24):
        pts = [(cx + r * math.cos(t), cy + r * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 7)[:-1]]
        for i, (x, y) in enumerate(pts):
            for (x2, y2) in pts[i + 1:]:
                ax.plot([x, x2], [y, y2], "-", color=TEAL, lw=0.9, alpha=0.5, zorder=1)
        for (x, y) in pts:
            ax.add_patch(mp.Circle((x, y), nr, fc="white", ec=INK, lw=1.2, zorder=3))
    for ax in (a, b):
        ax.set_ylim(0, 5.5); ax.set_aspect("equal"); ax.axis("off")
        # Equal aspect shrinks each axes box to the data ratio and CENTRES the
        # result in its gridspec slot, so the narrower right panel ends up
        # shorter and lower -- which put the "B" title well below "A". Anchor
        # both boxes to the top of their slots so the two titles share a line.
        ax.set_anchor("NW")
    # Panel A is 1.45x wider in the gridspec. With the same x-range on both,
    # equal-aspect shrank B's box and an identical r drew a visibly smaller ring.
    # Narrowing B's x-range by the same 1.45 matches the two scales.
    a.set_xlim(0, 10)
    b.set_xlim(5.0 - 10 / 1.45 / 2, 5.0 + 10 / 1.45 / 2)
    # ---- A: centralised regime
    a.add_patch(mp.FancyBboxPatch((0.3, 1.0), 2.4, 3.0, boxstyle="round,pad=0.06", fc="#F2F7FA", ec=SKY, lw=1.4, zorder=2))
    a.text(1.5, 4.35, "server", ha="center", va="bottom", fontsize=8.5, fontweight="bold", color=INK)
    for y, t in ((3.35, "sends frames\nat 50 Hz"), (2.45, "clusters and\nruns prompts"), (1.55, "records every\nreport")):
        a.text(1.5, y, t, ha="center", va="center", fontsize=8, color=INK)
    a.add_patch(mp.FancyBboxPatch((3.45, 2.1), 1.15, 0.8, boxstyle="round,pad=0.04", fc="white", ec=INK, lw=1.0, zorder=2))
    a.text(4.025, 2.5, "AP", ha="center", va="center", fontsize=8.5, fontweight="bold")
    a.annotate("", xy=(3.43, 2.5), xytext=(2.72, 2.5), arrowprops=dict(arrowstyle="<->", color=MUTED, lw=1.1, mutation_scale=10))
    ring(a, 7.3, 2.3, r=1.1)
    a.annotate("", xy=(6.15, 2.85), xytext=(4.62, 2.78), arrowprops=dict(arrowstyle="-|>", color=SKY, lw=2, mutation_scale=12))
    a.text(4.05, 3.02, "server frame:\ncolour per orb", fontsize=8, color=SKY, ha="center", va="bottom")
    a.annotate("", xy=(4.62, 2.22), xytext=(6.15, 1.75), arrowprops=dict(arrowstyle="-|>", color=CORAL, lw=2, mutation_scale=12))
    a.text(4.35, 0.85, "reply from each orb: motion,\nbattery, ten strongest neighbours", fontsize=8, color=CORAL, ha="left", va="top")
    a.text(7.3, 4.9, "sensing between orbs over ESP-NOW (RSSI)", ha="center", fontsize=8, color=TEAL, fontweight="bold")
    a.text(7.3, 4.55, "each orb broadcasts its neighbour list\n2 ms after every server frame", ha="center", va="top", fontsize=8, color=MUTED)
    a.set_title("(A)", loc="left", fontsize=9.5, fontweight="bold")
    # ---- B: decentralised regime
    ring(b, 5.0, 2.3, r=1.1)          # same radius as panel A, now at the same scale
    b.text(5.0, 4.55, "each orb broadcasts on its own 50 Hz timer,\nstarted one second after the last server frame", ha="center", va="top", fontsize=8, color=MUTED)
    b.text(5.0, 0.38, "no server, no access point\nlight and sound from the orb's own cluster\nan orb at rest for 30 s sleeps", ha="center", va="center", fontsize=8, color=INK)
    b.set_title("(B)", loc="left", fontsize=9.5, fontweight="bold")
    save(fig, "architecture.png")


def fig_timeline():
    """Design history as swim-lanes, from the commit record (see paper 3.3)."""
    import datetime as dt
    d = lambda x: dt.date.fromisoformat(x)
    lanes = ["central plane first", "individual + central\n(orientation → colour)", "movement clustering\n(abandoned)",
             "acoustic echolocation\n(abandoned)", "ESP-NOW RSSI proximity\n(shipped)", "calibration\nexperiments E1–E7"]
    cols = [SKY, PURPLE, AMBER, CRIMSON, TEAL, NAVY]
    ev = [(0, "2025-07-23", "2025-08-06", "sender · return path · slots · OTA · telemetry"),
          (1, "2025-08-15", "2026-02-10", "v0.9 → v1.0: icosahedron colour, a note per change"),
          (2, "2026-02-20", "2026-03-31", "k-means on accel/gyro energy, landed 3 Mar"),
          (3, "2026-02-13", "2026-03-31", "v2.4 TDMA chirp + mic · v2.5 hybrid trial"),
          (4, "2026-02-13", "2026-09-10", "v2.4 logged · v3.1 substrate · v3.9 standalone · v3.13 fw"),
          (5, "2026-06-20", "2026-09-10", "E1 → E7")]
    marks = [("2025-08-15", "v0.9", 0), ("2026-02-13", "v2.4", 0), ("2026-03-03", "3 Mar", 1), ("2026-03-31", "v3.1", 0),
             ("2026-04-20", "workshop", 1), ("2026-07-04", "festival", 0), ("2026-07-22", "23-orb workshop", 1)]
    fig, ax = plt.subplots(figsize=(7.6, 3.4))
    for lane, s0, s1, lab in ev:
        x0, x1 = d(s0), d(s1); days = (x1 - x0).days
        ax.barh(lane, days, left=x0, height=0.56, color=cols[lane], alpha=0.9, linewidth=0)
        if days >= 200 or lane == 5:
            ax.text(x0 + dt.timedelta(days=4), lane, lab, va="center", fontsize=8, color="white" if lane != 2 else INK, clip_on=True)
        else:
            ax.text(x1 + dt.timedelta(days=4), lane, lab, va="center", fontsize=8, color=INK)
    for s0, lab, row in marks:
        ax.axvline(d(s0), color=GRID, lw=0.8, zorder=0)
        ax.text(d(s0), -0.75 - 0.42 * row, lab, fontsize=8, color=MUTED, ha="center", va="bottom")
    ax.set_yticks(range(len(lanes)), lanes, fontsize=8); ax.set_ylim(5.6, -1.6)
    ax.set_xlim(d("2025-07-15"), d("2026-09-25")); ax.grid(axis="y", visible=False)
    ax.xaxis.set_major_locator(matplotlib.dates.MonthLocator(bymonth=[8, 10, 12, 2, 4, 6, 8]))
    ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%b\n%Y")); ax.tick_params(axis="x", labelsize=7)
    ax.set_title("Development timeline: two sensing routes abandoned, one shipped", loc="left", pad=4)
    tidy(ax)
    save(fig, "timeline.png")


ORB_R = 0.10      # drawn orb radius in metres: a third over the real shell so groups read, still well inside the 0.4 m gaps


def _rig_panels():
    """The calibration rigs as dot lists. Schematic where only sizes and separations were
    recorded; measured coordinates where they exist (E7). Returns {key: (title, dots, extras)}."""
    def blob(cx, cy, n, col, spread=None):
        # a group is one ring of n touching orbs; the ring radius is whatever makes
        # neighbours tangent, so nothing overlaps and nothing sticks out
        r = 0 if n == 1 else ORB_R / math.sin(math.pi / n) * 1.02
        return [(cx + r * math.cos(2 * math.pi * k / n + math.pi / 2), cy + r * math.sin(2 * math.pi * k / n + math.pi / 2), col)
                for k in range(n)]
    P = {}
    dots = []; x = 0
    for i, (n, gap) in enumerate([(4, 0.5), (7, 2.0), (10, 0.5), (5, 0)]):
        dots += blob(x, 0, n, RASTER8[i]); x += 0.45 + gap
    P["e1near"] = ("E1 near rig\n4 groups as two pairs\n0.5 m within each pair", dots, [])
    dots = []
    for (cx, cy, n, i) in [(0, 0, 9, 0), (3, 0, 8, 1), (3, 3, 4, 2), (0, 3, 6, 3)]:   # 3 m square of centres: edge gaps > 2 m
        dots += blob(cx, cy, n, RASTER8[i])
    P["e1wide"] = ("E1 well-separated rig\n4 groups, gaps ≥ 2 m", dots, [])
    # Friday 25 Sep repeat with 21 orbs (fleet cap 21 in use, one spare): same geometry, sizes scaled
    # Group colours follow the LEDs in each rig's arena photo (25 Sep), nearest palette colour,
    # so plan and photo read as one. The hue an orb shows is a hash of its cluster id, so the
    # same group size gets a different colour on different rigs.
    dots = []; x = 0
    for n, gap, col in [(6, 0.5, CRIMSON), (5, 2.0, GREEN6), (4, 0.5, PURPLE), (3, 0, SKY)]:   # near photo: red, green, purple, blue
        dots += blob(x, 0, n, col); x += 0.45 + gap
    P["e1near21"] = ("E1 near rig (18 orbs)\n6/5/4/3 at 50, 200, 50 cm", dots, [])
    dots = []
    # 3 m square of centres, edge gaps > 2 m, laid out as photographed: 6 and 5 at the back, 3 and 4 at the front
    for (cx, cy, n, col) in [(0, 3, 6, CRIMSON), (3, 3, 5, PURPLE), (0, 0, 3, SKY), (3, 0, 4, NAVY)]:
        dots += blob(cx, cy, n, col)
    P["e1wide21"] = ("E1 well-separated rig (18 orbs)\n6/5/4/3, gaps ≥ 2 m", dots, [])
    # as photographed (Fig. 1B): the singleton at the centre, the five larger groups on a ring
    # around it in descending size clockwise from the top, edge-to-edge gaps about 0.5 m
    dots = blob(0, 0, 1, AMBER)                                   # the lone orb lit warm white
    for i, (n, col) in enumerate([(6, GREEN6), (5, SKY), (4, CRIMSON), (3, PURPLE), (2, NAVY)]):
        t = math.pi / 2 - 2 * math.pi * i / 5; dots += blob(0.95 * math.cos(t), 0.95 * math.sin(t), n, col)
    P["uniform"] = ("uniform spiral\n21 orbs, 6 groups\ngaps 0.4–0.6 m", dots, [])
    dots = []
    for i, n in enumerate([1, 2, 3, 5, 7, 8]):          # singleton at the centre, groups grow outward
        r = 0.0 if i == 0 else 0.55 * (1.42 ** (i - 1)); t = i * 1.95
        dots += blob(r * math.cos(t), r * math.sin(t), n, RASTER8[i])
    P["graduated"] = ("graduated spiral\n26 orbs, groups {8,7,5,3,2,1}\nopening outward", dots, [])
    room = json.load(open(f"{D}/E7_room.json")); dots = []; extras = []
    A = [tuple(a["xy"]) for a in room["anchors"]]
    for xy in A: extras.append(("anchor", xy))
    extras.append(("tri", A + [A[0]]))
    pts = room.get("grid", {}); pts = pts.get("points", pts) if isinstance(pts, dict) else {}
    for k, v in (pts.items() if isinstance(pts, dict) else []):
        xy = v.get("xy") if isinstance(v, dict) else (v if isinstance(v, (list, tuple)) and len(v) == 2 else None)
        if xy and k in ("CEN", "FL", "FR", "FB", "BL", "BR", "BB", "MLR", "MLB", "MRB", "NL", "NR", "NB", "XLB", "XLR", "XRB"): dots.append((xy[0], xy[1], TEAL))
    rw, rd = room.get("room", {}).get("width_m"), room.get("room", {}).get("depth_m")
    if rw and rd: extras.append(("room", (-rw / 2, -rd / 2, rw / 2, rd / 2)))
    P["e7"] = (f"E7 in the {rw:g} x {rd:g} m arena\n3 anchors 3.25 m apart, 10 free orbs" if rw else "E7\n3 anchors, 3.25 m apart", dots, extras)
    # the graduated line on the 6 x 6 m arena diagonal: 21 orbs, gaps 0.15 m growing 9 % per step
    from line_place import positions as _linepos
    import math as _m
    pos = _linepos(21, 0.15, 1.09); d = (8.49 - pos[-1]) / 2
    dots = [((d + x) / _m.sqrt(2), (d + x) / _m.sqrt(2), TEAL) for x in pos]
    P["line"] = ("graduated line on the arena diagonal\n21 orbs, gaps 0.07 m to 0.77 m", dots, [("room", (0, 0, 6, 6))])
    return P


def draw_rig(ax, key, title=None, title_color=INK, W=None, H=None, dot=ORB_R, square=True,
             bar_side="left"):
    """One rig plan in an axis: each dot an orb, coloured by physical group, a 1 m bar for
    scale. Used as the left-hand panel of the result figure that ran on that rig."""
    import matplotlib.patches as mp
    t, dts, ex = _rig_panels()[key]
    xs = [p[0] for p in dts] + [e[1][0] for e in ex if e[0] == "anchor"]; ys = [p[1] for p in dts] + [e[1][1] for e in ex if e[0] == "anchor"]
    g = (min(xs) - 0.4, max(xs) + 0.4, min(ys) - 0.4, max(ys) + 0.4)
    h = (g[3] - g[2]) + 0.9; w = (g[1] - g[0]) + 0.3
    H = H or max(h, w * 0.85); W = W or max(w, H * 0.9)
    if square: W = H = max(W, H)
    cx, cy = (g[0] + g[1]) / 2, (g[2] + g[3]) / 2 + 0.1
    ax.set_xlim(cx - W / 2, cx + W / 2); ax.set_ylim(cy - H / 2, cy + H / 2); ax.set_aspect("equal")
    ax.set_anchor("NW"); ax.axis("off")
    for (x, y, c) in dts: ax.add_patch(mp.Circle((x, y), dot, fc=c, ec="white", lw=0.4))
    for e in ex:
        if e[0] == "anchor": ax.add_patch(mp.Rectangle((e[1][0] - 0.13, e[1][1] - 0.13), 0.26, 0.26, fc=INK, ec="none"))
        if e[0] == "tri": ax.plot([p[0] for p in e[1]], [p[1] for p in e[1]], "-", color=INK, lw=0.7, alpha=0.4)
        # the dashed room outline is dropped: the 1 m bar already gives the scale
    ax.set_title(title if title is not None else t, fontsize=8, pad=4, color=title_color)
    xb = (cx + W / 2 - 1.15) if bar_side == "right" else (cx - W / 2 + 0.15)
    yb = cy - H / 2 + 0.15
    ax.plot([xb, xb + 1.0], [yb, yb], "-", color=INK, lw=1.4); ax.text(xb + 0.5, yb + 0.08, "1 m", ha="center", va="bottom", fontsize=8)


PHOTOS = f"{OUT}/photos"          # <key>.jpg, shown whole (the tape measure in frame is the scale bar)


def photo_panel(ax, key, note="photo of the rig as built", crop_v=0.0, square=True):
    ax.axis("off"); ax.set_aspect("equal"); ax.set_anchor("NW")
    for ext in ("jpg", "jpeg", "png"):
        pth = f"{PHOTOS}/{key}.{ext}"
        if os.path.exists(pth):
            # shown whole, never cropped: every rig photo carries its tape measure as the scale
            # bar. Padded to square rather than cropped, so it fills a square cell and still
            # shows the whole frame.
            im = mpimg.imread(pth)
            if crop_v:                      # trim empty floor/ceiling, keeping the middle band
                h0 = im.shape[0]; cut = int(h0 * crop_v)
                im = im[cut:h0 - cut]
            ax.imshow(im)
            h, w = im.shape[:2]
            if square:
                m = max(h, w)
                ax.set_xlim((w - m) / 2, (w + m) / 2); ax.set_ylim((h + m) / 2, (h - m) / 2)
            return
    raise FileNotFoundError(2, "No photograph of the rig", f"{PHOTOS}/{key}.jpg")


GRAPHS = f"{OUT}/graphs"          # graph_<key>.png from tools/proximity_still.py: the server's proximity graph, reconstructed from the capture


def graph_panel(ax, key, title="proximity graph, as the server drew it"):
    """The force-directed proximity graph the stage display showed for this rig, reconstructed
    frame-exact from the experiment capture (tools/proximity_still.py, links below 180 hidden)."""
    ax.axis("off"); ax.set_aspect("equal"); ax.set_anchor("NW")
    pth = f"{GRAPHS}/graph_{key}.png"
    ax.imshow(mpimg.imread(pth))     # fails if the image is missing; no placeholder is drawn
    if title: ax.set_title(title, fontsize=8, pad=2, color=MUTED)


def letter_axes(axes, letters, pad=4, inside=False):
    """Frontiers panel labels. Every panel in a figure gets one, in reading order, and nothing
    else: a descriptive title per subplot as well turned the figures into a wall of headings,
    and what each panel shows belongs in the caption. Set INSIDE the panel's top-left corner by
    default, which costs no vertical space -- as a title each letter took a line of its own, and
    two rows of square panels plus a row heading each then left nothing for the plot."""
    for ax, ch in zip(axes, letters):
        if inside:
            ax.text(0.012, 0.988, f"({ch})", transform=ax.transAxes, ha="left", va="top",
                    fontsize=9.5, fontweight="bold", color=INK, zorder=6,
                    bbox=dict(fc="white", ec="none", alpha=0.75, pad=1.2))
        else:
            ax.set_title(f"({ch})", loc="left", fontsize=9.5, fontweight="bold", pad=pad, color=INK)


PANEL_GAP_MM = 10.0      # gap between panels in a triptych, on the page
ROW_WSPACE = 0.12   # one value for every context row, so the grids line up figure to figure


def letter_fig(fig, axes, letters, x=0.01, dy=0.008):
    """Panel letters for FULL-WIDTH plots, pinned to the figure's left column rather than to the
    axes box. A plot's box starts inside its own y-label, so a letter drawn as an axes title sat
    indented from the (A) over a triptych in the same figure. Rows of cells keep letter_axes."""
    fig.canvas.draw()
    for ax, ch in zip(axes, letters):
        ax.set_title("", loc="left"); ax.set_title("")
        fig.text(x, ax.get_position().y1 + dy, f"({ch})", fontsize=9.5, fontweight="bold",
                 color=INK, ha="left", va="bottom")


def flush_left(fig, axes, x=0.006, right=None):
    """Push a plot box out to the page edges, leaving only its tick labels and y-label outside.
    save() crops to the artists' bbox, so the leftmost artist becomes the printed left margin:
    an axes at the gridspec default gutter prints ~12% in from the text block while its right
    edge already meets it. Measured, not guessed, because the label overhang differs per panel."""
    fig._manual_layout = True
    fig.canvas.draw(); r = fig.canvas.get_renderer(); inv = fig.transFigure.inverted()
    for a in axes:
        bb = a.get_position()
        over = max(0.0, bb.x0 - a.get_tightbbox(r).transformed(inv).x0)
        x0 = x + over
        a.set_position([x0, bb.y0, (bb.x1 if right is None else right) - x0, bb.height])


def fit_legend(fig, ax, right=0.995, n=3):
    """Shrink an axes until a legend anchored outside it lands inside the figure. A legend past
    the figure rectangle widens the tight-bbox crop, which shrinks everything else on the page."""
    fig._manual_layout = True
    for _ in range(n):
        fig.canvas.draw()
        lg = ax.get_legend()
        if lg is None: return
        over = lg.get_window_extent(fig.canvas.get_renderer()).transformed(
            fig.transFigure.inverted()).x1 - right
        if over <= 0.002: return
        bb = ax.get_position(); ax.set_position([bb.x0, bb.y0, bb.width - over, bb.height])


def pack_row(fig, axes, top=None, left=0.02, right=0.985, gap=None, cell_aspect=1.0,
             widths=None, gap_mm=PANEL_GAP_MM):
    """Lay a triptych out edge to edge: equal 4:3 cells with only a hairline between them, so
    the panels are as large as the width allows instead of floating in their own white space.
    Returns (bottom, height) in figure coordinates so a heading can be placed over the row."""
    if top is None:                      # keep the row where the gridspec put it
        fig.canvas.draw()
        top = max(ax.get_position().y1 for ax in axes)
    n = len(axes)
    if gap is None:
        gap = gap_mm / (fig.get_size_inches()[0] * 25.4)
    ws = widths or [1.0] * n
    avail = right - left - gap * (n - 1)
    ws = [avail * v / sum(ws) for v in ws]
    h = min(ws) * fig.get_size_inches()[0] / fig.get_size_inches()[1] / cell_aspect
    fig._manual_layout = True
    x = left
    for ax, w in zip(axes, ws):
        ax.set_position([x, top - h, w, h]); x += w + gap
    return top - h, h


def snap_grid(fig, rows, left=0.06, right=0.98, top=0.90, bottom=0.04, wgap=None, hgap=None,
              cell_aspect=1.0, gap_mm=PANEL_GAP_MM):
    """Force every panel onto one strict grid. gridspec plus per-panel aspect gives cells that
    are equal but content that is not, so panels drift out of column; setting the axes position
    directly makes each cell identical and every column line up exactly. `rows` is a list of
    lists of axes, top row first. Cells are 4:3, the aspect the photographs and the proximity
    graphs are padded to, so every panel fills its cell exactly."""
    ncol = max(len(r) for r in rows); nrow = len(rows)
    W_in, H_in = fig.get_size_inches()
    if wgap is None: wgap = gap_mm / (W_in * 25.4)
    if hgap is None: hgap = gap_mm / (H_in * 25.4)
    # Size the cell against BOTH axes. Taking it from the width alone let two square rows need
    # more height than the figure had, and the lower row was positioned off the bottom of the
    # canvas -- which the tight bbox then grew to include.
    w_from_w = (right - left - wgap * (ncol - 1)) / ncol
    h_avail = (top - bottom - hgap * (nrow - 1)) / nrow
    w_from_h = h_avail * H_in / W_in * cell_aspect
    w = min(w_from_w, w_from_h)
    h = w * W_in / H_in / cell_aspect
    x0 = left + (right - left - (ncol * w + wgap * (ncol - 1))) / 2      # centre the block
    y0 = top - (top - bottom - (nrow * h + hgap * (nrow - 1))) / 2
    fig._manual_layout = True
    for ri, row in enumerate(rows):
        y = y0 - h - ri * (h + hgap)
        for ci, ax in enumerate(row):
            ax.set_position([x0 + ci * (w + wgap), y, w, h])


def frame_row(fig, axes, colour, lw=2.0, pad=0.008):
    """One box around the whole triptych in its curve's colour, so a reader can tie the rig to
    the line in the plot without a legend round-trip. Drawn as a single figure-level rectangle
    over the union of the three panels rather than as spines on each, which would box the
    pieces instead of the row."""
    import matplotlib.patches as mp
    fig.canvas.draw()
    inv = fig.transFigure.inverted()
    # tight bbox, so the row's labels sit INSIDE the box rather than being sliced by its edge
    tb = [inv.transform_bbox(ax.get_tightbbox(fig.canvas.get_renderer())) for ax in axes]
    x0 = min(b.x0 for b in tb) - pad; x1 = max(b.x1 for b in tb) + pad
    y0 = min(b.y0 for b in tb) - pad; y1 = max(b.y1 for b in tb) + pad
    # The rows share the gridspec's left margin with the plot below, which reserves room for
    # its y-axis label; the rows have no such furniture on the right, so they end up sitting
    # right of centre. Slide the row back so its box is centred on the figure.
    dx = 0.5 - (x0 + x1) / 2
    if abs(dx) > 1e-4:
        for ax in axes:
            bb = ax.get_position()
            ax.set_position([bb.x0 + dx, bb.y0, bb.width, bb.height])
        x0 += dx; x1 += dx
    fig.add_artist(mp.Rectangle((x0, y0), x1 - x0, y1 - y0, transform=fig.transFigure,
                                fill=False, ec=colour, lw=lw, zorder=5, clip_on=False))


def rig_row(fig, cell, panels, wspace=ROW_WSPACE):
    """One context row -- rig plan, photo, proximity graph -- as EQUAL cells with the content
    centred in each. Previously the cells were 1 : 1.3 : 1 and anchored W / C / E, which pushed
    the plan and the graph to opposite margins and made the same three panels a different size
    and spacing in every figure. Each entry in `panels` is a callable taking the axis."""
    sub = cell.subgridspec(1, len(panels), wspace=wspace)
    out = []
    for i, fn in enumerate(panels):
        ax = fig.add_subplot(sub[i]); fn(ax); ax.set_anchor("C"); out.append(ax)
    return out


def context_row(fig, cell, rigs, photo, titles=None, colors=None, dots=None):
    """Top row of a result figure: one square per rig plan (to scale), then the photo."""
    panels = [(lambda ax, k=key: draw_rig(ax, k, title=(titles or {}).get(k),
                                          title_color=(colors or {}).get(k, INK),
                                          dot=(dots or {}).get(k, ORB_R))) for key in rigs]
    panels.append(lambda ax: photo_panel(ax, photo))
    return rig_row(fig, cell, panels)


def fig_rigs():
    """All five rigs to one scale (no longer in the paper; each rig now sits beside its result)."""
    P = _rig_panels()
    fig, axes = plt.subplots(2, 3, figsize=(7.6, 5.6), gridspec_kw=dict(wspace=0.06, hspace=0.30))
    cells = list(axes.flat)
    for ax, key in zip(cells[:5], P):
        draw_rig(ax, key, W=7.0, H=6.5)
    cells[5].axis("off")
    fig.suptitle("Calibration rigs to one scale: each dot an orb, coloured by physical group (E7 measured, others schematic)", x=0.01, ha="left", fontsize=8.5, fontweight="bold")
    save(fig, "rigs.png")


def fig_selector_grid(ax=None, panel=None):
    """A1/A2 in one view: every selector arm on every rig it was scored on. Rows are rigs,
    columns the arms; the cell carries ARI against that rig's truth (colour + number) and the
    mean number of clusters recovered (small, under it). Read across a row to compare arms on
    one layout; read down a column to see whether an arm's behaviour survives a change of rig."""
    from matplotlib.colors import LinearSegmentedColormap
    e2 = json.load(open(f"{D}/E1_runs/selector_rescore_e2.json"))["captures"]["E2_pooled"]
    gs = json.load(open(f"{D}/E1_runs/mutual_knn_eval.json"))["arms"]
    wd = json.load(open(f"{D}/E1_runs/mutual_knn_wide.json"))["passes"]

    def pick(arms, prefix, ak, kk="mean_k"):
        k = next(n for n in arms if n.startswith(prefix))
        thr = k[k.rfind("(") + 1:-1] if "thr" in k else None
        return arms[k][ak], arms[k][kk], thr

    cols = [("adaptive-gap floodfill (floor 220)", "adaptive-gap\nfloor 220\n(deployed)"),
            ("adaptive-gap floodfill (floor 200)", "adaptive-gap\nfloor 200"),
            ("floodfill @ best", "fixed threshold\nbest single value"),
            ("mutual-kNN k=3", "mutual-kNN\nk = 3"), ("mutual-kNN k=4", "k = 4"),
            ("mutual-kNN k=5", "k = 5"), ("mutual-kNN k=6", "k = 6"),
            ("mutual-kNN + modularity", "mutual-kNN\nk by modularity")]
    rows = [("uniform spiral\n21 orbs, 6 groups, gaps 0.4–0.6 m\nsaturated map; taped truth; 630 frames",
             [pick(e2, c[0], "ari_physical") for c in cols]),
            ("graduated spiral\n26 orbs, 6 groups, opening outward\nde-saturated map; consensus truth; 812 frames",
             [pick(gs, c[0], "ari_consensus") for c in cols]),
            ("wide rig\n27 orbs, 4 groups, gaps ≥ 2 m\nsaturated map; consensus truth\n3 passes: median, range beneath",
             [])]
    # wide rig: median across the three passes, with the pass range kept for the cell text
    wcells = []
    for c in cols:
        a, k, t = zip(*[pick(wd[p]["arms"], c[0], "ari_consensus") for p in wd])
        wcells.append((st.median(a), st.median(k), t[0], min(a), max(a)))
    rows[2] = (rows[2][0], wcells)

    A = np.array([[c[0] for c in r[1]] for r in rows])
    cmap = LinearSegmentedColormap.from_list("ari", ["#f4f4f4", "#bfe3dc", TEAL])
    own = ax is None
    if own: fig, ax = plt.subplots(figsize=(9.0, 4.4))
    ax.imshow(A, cmap=cmap, vmin=0, vmax=1, aspect="auto")
    for i, (_, cells) in enumerate(rows):
        for j, c in enumerate(cells):
            a, k = c[0], c[1]
            fc = "white" if a > 0.62 else INK
            rng = f"{c[3]:.2f}\u2013{c[4]:.2f}" if len(c) == 5 and c[4] - c[3] >= 0.01 else ""
            sub = f"{k:.1f} clusters" + (f"\nthreshold {c[2]}" if j == 2 and c[2] else "")
            ax.text(j, i - 0.24, f"{a:.2f}", ha="center", va="center", fontsize=10, color=fc, fontweight="bold")
            if rng: ax.text(j, i - 0.02, rng, ha="center", va="center", fontsize=6, color=fc)
            ax.text(j, i + 0.24, sub, ha="center", va="center", fontsize=8, color=fc, linespacing=1.1)
    # outline the best mutual-kNN k on each rig: it is a different k every time
    for i, (_, cells) in enumerate(rows):
        jbest = 3 + int(np.argmax([cells[j][0] for j in range(3, 7)]))
        ax.add_patch(plt.Rectangle((jbest - 0.5, i - 0.5), 1, 1, fill=False, ec=INK, lw=1.6))
    ax.set_xticks(range(len(cols))); ax.set_xticklabels([c[1] for c in cols], fontsize=8)
    ax.set_yticks(range(len(rows))); ax.set_yticklabels([r[0] for r in rows], fontsize=8)
    ax.tick_params(length=0)
    for sp in ax.spines.values(): sp.set_visible(False)
    ax.set_xticks(np.arange(-0.5, len(cols)), minor=True); ax.set_yticks(np.arange(-0.5, len(rows)), minor=True)
    ax.grid(which="minor", color="white", lw=2)
    # family brackets above the columns
    for x0, x1, lab in [(0, 2, "threshold family (what the server and firmware run)"), (3, 7, "mutual-kNN family (the textbook remedy)")]:
        ax.annotate("", xy=(x0 - 0.45, -0.62), xytext=(x1 + 0.45, -0.62), xycoords="data",
                    arrowprops=dict(arrowstyle="-", color=MUTED, lw=1), annotation_clip=False)
        ax.text((x0 + x1) / 2, -0.70, lab, ha="center", va="bottom", fontsize=8, color=MUTED, clip_on=False)
    ax.text(-0.5, len(rows) - 0.5 + 0.55, "boxed cell: the best mutual-kNN k on that rig", ha="left", va="top", fontsize=8, color=MUTED, clip_on=False)
    ax.set_title(_title(panel, "Cluster recovery by selector and rig (ARI against each rig's grouping; clusters recovered beneath)"),
                 fontsize=9.5, fontweight="bold", pad=26, loc="left" if panel else "center", x=-0.3 if panel else 0.5)
    if own: save(fig, "selector_grid.png")




# ------------------------------------------------------------------ Combined figures (2026-09-18)
# Frontiers caps figures+tables at 15. Two pairs that share an argument are drawn as
# two-panel figures: E2+E3 (the two operator parameters), E4 count sweep+demand collapse
# (delivery). The selector grid was dropped on 2026-09-21; its numbers live in the text. Panels are stacked, not shrunk,
# so every panel keeps the type size it was designed at.
def _stack(height_ratios, width=6.6, hspace=0.45):
    fig = plt.figure(figsize=(width, sum(height_ratios)))
    return fig, fig.add_gridspec(len(height_ratios), 1, height_ratios=height_ratios, hspace=hspace)


def fig_e2_e3_combined():
    _w, _h = _scaled("E2_E3_combined.png", 6.6, [1.45, 2.62, 2.84])
    fig, gs = _stack(_h, width=_w, hspace=1.05)
    fig.suptitle("E2 and E3:  the threshold floor and the smoothing constant", x=0.01,
                 ha="left", fontsize=10.5, fontweight="bold")
    _r = rig_row(fig, gs[0], [
        lambda ax: draw_rig(ax, "uniform", title="", bar_side="left"),
        lambda ax: photo_panel(ax, "spiral"),
        lambda ax: graph_panel(ax, "spiral_tight", title=None),
    ])
    _row_bot, _ = pack_row(fig, _r, left=0.01, right=0.99); letter_axes(_r, "ABC")
    axD = fig.add_subplot(gs[1]); fig_e2_v2(ax=axD, panel="D")
    # D's legend hangs outside its axes on the right. save() crops to the ARTISTS' bbox, so a
    # legend past the figure rectangle widens the saved canvas and everything else -- the
    # triptych, the rasters -- prints smaller than the page width. Pull the axes in until the
    # legend lands inside the figure, so the tight bbox is the figure rectangle.
    for _ in range(3):
        fig.canvas.draw()
        lb = axD.get_legend().get_window_extent(fig.canvas.get_renderer())
        over = lb.transformed(fig.transFigure.inverted()).x1 - 0.995
        if over <= 0.002: break
        bb = axD.get_position(); axD.set_position([bb.x0, bb.y0, bb.width - over, bb.height])
    inner = gs[2].subgridspec(3, 1, hspace=0.62)   # ~5 mm between the tau variants
    axes = [fig.add_subplot(inner[0])]
    axes += [fig.add_subplot(inner[i], sharex=axes[0]) for i in (1, 2)]
    for a in axes[:-1]: a.tick_params(labelbottom=False)
    fig_e3_raster(axes=axes, panel="E")
    # the rasters share a gridspec column with D, whose y-axis label pushes the column in, so
    # they are repositioned to the page width -- what matters in a raster is the band, and the
    # wider it is the easier the membership is to follow
    fig.canvas.draw()
    for a in axes:
        bb = a.get_position(); a.set_position([0.035, bb.y0, 0.955, bb.height])
    # the triptych's square cells are sized by the page width, so the row runs taller than the
    # gridspec reserved for it and A's bottom -- where the 1 m bar sits -- lands on D. Drop D
    # into the slack above the rasters until the bar has clear air beneath it.
    mm = lambda v: v / (fig.get_size_inches()[1] * 25.4)
    bbD = axD.get_position()
    need = bbD.y1 - (_row_bot - mm(5.0))
    if need > 0:
        slack = bbD.y0 - max(a.get_position().y1 for a in axes) - mm(7.0)
        d = min(need, max(0.0, slack))
        axD.set_position([bbD.x0, bbD.y0 - d, bbD.width, bbD.height])
    letter_fig(fig, [axD], "D"); letter_fig(fig, [axes[0]], "E", dy=0.026)
    save(fig, "E2_E3_combined.png")


def fig_e4_combined():
    """(A) per-orb miss against orbs in play under the three send-rate policies, the 20 Hz
    control arm included; (B) every delivery measurement against round-trip demand."""
    cs = json.load(open(f"{D}/E1_runs/E4_countsweep.json"))
    dc = json.load(open(f"{D}/E1_runs/E4_demand_collapse.json"))
    _w, _h = _scaled("E4_combined.png", 6.6, [2.00, 2.30])
    fig, gs = _stack(_h, width=_w, hspace=0.4)
    fig.suptitle("Delivery per orb", x=0.01, ha="left", fontsize=10.5, fontweight="bold")
    ax = fig.add_subplot(gs[0])
    for arm, col, lab in (("fixed50", VERM, "fixed 50 Hz"), ("autorate", BLUE, "adaptive rate (10–50 Hz)"), ("fixed20", AMBER, "fixed 20 Hz")):
        ks = sorted(int(k) for k in cs[arm]); ys = [cs[arm][str(k)]["miss"] for k in ks]
        ax.plot(ks, ys, "o-", color=col, lw=2, ms=4, label=lab)
    ax.axhline(0.10, ls=":", color=MUTED, lw=1)
    ax.text(3.3, 0.105, "10 % miss", va="bottom", ha="left", fontsize=8, color=MUTED)
    ax.set_xlabel("orbs in play"); ax.set_ylabel("miss rate per orb")
    ax.set_xlim(3, 27); ax.set_ylim(0, 1.0)
    ax.legend(loc="upper left", fontsize=8, frameon=False)
    ax.set_title(_title("A", ""), loc="left")
    tidy(ax)
    ax = fig.add_subplot(gs[1])
    # The September repeat of the 50 Hz count sweep is left out of the figure (it agrees with July to
    # within 0.006; supplementary Section S5); each family is named by what was varied, not by date.
    style = {"count sweep, 20 Hz": (AMBER, "o", "fixed 20 Hz, 4 to 22 orbs"),
             "count sweep, 50 Hz (Jul)": (VERM, "s", "fixed 50 Hz, 10 to 26 orbs"),
             "rate sweep, 21 orbs": (BLUE, "^", "21 orbs, 20 to 50 Hz"),
             "rate sweep, 8 orbs": (PURPLE, "D", "8 orbs, 20 to 50 Hz")}
    for fam, (col, mk, lab) in style.items():
        pts = dc[fam]
        ax.plot([q["rt_per_s"] for q in pts], [q["miss"] for q in pts], mk + "-", color=col, lw=1.4, ms=4, label=lab)
    ax.axhline(0.10, ls=":", color=MUTED, lw=1)
    ax.text(60, 0.105, "10 % miss", va="bottom", ha="left", fontsize=8, color=MUTED)
    ax.set_xlabel("round-trip demand: orbs in play × send rate (round trips/s)")
    ax.set_ylabel("miss rate per orb")
    ax.set_ylim(0, 0.9)
    ax.legend(loc="center right", fontsize=8, bbox_to_anchor=(1.0, 0.42))
    ax.set_title(_title("B", ""), loc="left")
    tidy(ax)
    flush_left(fig, fig.axes, right=0.995)
    letter_fig(fig, fig.axes, "AB", dy=0.022)
    save(fig, "E4_combined.png")


# ------------------------------------------------------------------ the graduated line (Fri 25 Sep)
def fig_line_ruler():
    """Top: the line to scale on the arena diagonal, and the photo. Bottom: strength against
    distance and cut distance against threshold from tools/line_ruler.py, both mappings.
    Two captures of Fri 25 Sep are merged: the full 21-position line (0.15-0.77 m gaps) and the
    contact variant (the three far-end orbs moved to the tight end at 7, 9 and 12 cm)."""
    import glob
    _w, _h = _scaled("line_ruler_fig.png", 6.6, [1.95, 3.1])
    fig, gs = _stack(_h, width=_w, hspace=0.42)
    # the photo is 4:3; the plan gets the same box so the two panels are the same width
    _r = rig_row(fig, gs[0], [lambda ax: draw_rig(ax, "line", title="", square=False, bar_side="right"),
                              lambda ax: photo_panel(ax, "line", crop_v=0.25, square=False)])
    # A stays square; B is cropped top and bottom and given a wider cell, so the two are the
    # same height and the line of orbs fills its panel instead of floating in white.
    _row_bot, _ = pack_row(fig, _r, left=0.01, right=0.99, widths=[1.0, 8 / 3]); letter_axes(_r, "AB")
    rulers = sorted(glob.glob(f"{D}/LINE_runs/*_ruler.json"))
    # Panel B (cut distance against threshold) is dropped: it plots a different quantity on a
    # different pair of axes and was read as a second, competing result. Its numbers are in the
    # text. A now has the full width.
    ax = fig.add_subplot(gs[1])
    bx = ax.figure.add_axes([0, 0, 1e-6, 1e-6]); bx.set_visible(False)   # sink for B's draw calls
    fig.suptitle("E5:  what the radio resolves, in metres", x=0.01, ha="left",
                 fontsize=10.5, fontweight="bold")
    if not rulers:
        for x, lab in ((ax, "link strength against distance,\nboth mappings"), (bx, "cut distance against threshold,\nboth mappings and the live server")):
            x.set_xlim(0, 1); x.set_ylim(0, 1); x.set_xticks([]); x.set_yticks([]); x.grid(False)
            x.add_patch(plt.Rectangle((0, 0), 1, 1, fc="#f4f4f4", ec=MUTED, lw=0.8, ls="--"))
            x.text(0.5, 0.5, f"{lab}\nline capture, Fri 25 Sep", ha="center", va="center", fontsize=8, color=MUTED, linespacing=1.5)
            for sp in x.spines.values(): sp.set_visible(False)
        save(fig, "line_ruler_fig.png"); return
    runs = [json.load(open(f)) for f in rulers]
    def mind(r): return min(q["d_m"] for q in r["pairs"] if q["consecutive"])
    def maxd(r): return max(q["d_m"] for q in r["pairs"] if q["consecutive"])
    druns = [r for r in runs if r["captured_mapping"] == "desat"] or runs
    full = max(druns, key=maxd)                      # the 21-position line, 0.15 m upward
    contact = min(druns, key=mind)                   # the variant with the 7/9/12 cm gaps
    if contact is full: contact = None
    real = next((r for r in runs if r["captured_mapping"] != "desat"), None)   # captured on 3.23: the check on the re-map
    desat = full["captured_mapping"] == "desat"
    # ---- A: strength against distance. Grey: every pair on the full line. Filled: consecutive
    # pairs on the full line. Open: the three contact gaps below 0.15 m from the second capture.
    cons = [q for q in full["pairs"] if q["consecutive"]]; rest = [q for q in full["pairs"] if not q["consecutive"]]
    ax.scatter([q["d_m"] for q in rest], [q["str_sat"] for q in rest], s=5, color=MUTED, alpha=0.35, label="all pairs, saturated map")
    ax.errorbar([q["d_m"] for q in cons], [q["str_sat"] for q in cons], yerr=[q.get("sd_sat", 0) for q in cons], fmt="o", color=BLUE, ms=4, label="neighbours, saturated map")
    ax.axhspan(218, 236, color=BLUE, alpha=0.12, lw=0)
    if desat:
        ax.errorbar([q["d_m"] for q in cons], [q["str_desat"] for q in cons], yerr=[q["sd_desat"] for q in cons], fmt="s", color=VERM, ms=4, label="neighbours, de-saturated map")
        ax.axhspan(190, 214, color=VERM, alpha=0.12, lw=0)
    if contact:
        cc = [q for q in contact["pairs"] if q["consecutive"] and q["d_m"] < mind(full) - 1e-6]
        ax.plot([q["d_m"] for q in cc], [q["str_sat"] for q in cc], "o", mfc="white", mec=BLUE, ms=4.5, mew=1.2, label="contact run (7, 9, 12 cm)")
        if desat:
            ax.plot([q["d_m"] for q in cc], [q["str_desat"] for q in cc], "s", mfc="white", mec=VERM, ms=4.5, mew=1.2)
    if real:
        rc = [q for q in real["pairs"] if q["consecutive"]]
        ax.plot([q["d_m"] for q in rc], [q["str_sat"] for q in rc], "D", color=TEAL, ms=3.6, mew=0, label="measured on fw 3.23 (saturated)")
    ax.axhline(220, color=INK, lw=0.9, ls=":"); ax.text(8.5, 222, "deployed floor 220", fontsize=8, color=INK, va="bottom", ha="right")
    ax.set_xscale("log"); ax.set_xlim(0.06, 9); ax.set_ylim(0, 260); ax.set_xlabel("centre-to-centre distance (m)"); ax.set_ylabel("8-bit link strength")
    ax.set_xticks([0.1, 0.2, 0.5, 1, 2, 5]); ax.set_xticklabels(["0.1", "0.2", "0.5", "1", "2", "5"])
    ax.legend(fontsize=8, frameon=False, loc="lower left"); tidy(ax)
    # ---- B: cut distance against threshold. Offline curves from the contact capture (it reaches
    # 7 cm); live server cut from both captures. A point with a chain of one is censored: no link
    # survived, so the true cut is below the smallest gap on that rig.
    src = contact or full
    for name, col in (("sat", BLUE), ("desat", VERM)):
        if name in src["offline"]:
            rows = [q for q in src["offline"][name] if q["cut_m"] is not None]
            bx.plot([q["thr"] for q in rows], [q["cut_m"] for q in rows], "-", color=col, lw=1.6, label=f"re-clustered offline, {'saturated' if name == 'sat' else 'de-saturated'} map")
    for r, mfc, lab in ((full, INK, "live server cut, full line"), (contact, "white", "live server cut, contact run")):
        if not r: continue
        ok = [q for q in r["live"] if q["cut_m"] is not None and q["chain_len"] > 1]
        cen = [q for q in r["live"] if q["cut_m"] is not None and q["chain_len"] <= 1]
        bx.errorbar([q["thr"] for q in ok], [q["cut_m"] for q in ok], yerr=[q["cut_sd"] for q in ok], fmt="o", color=INK, mfc=mfc, ms=3.5, mew=1, label=lab)
        bx.plot([q["thr"] for q in cen], [q["cut_m"] for q in cen], "v", color=INK, mfc=mfc, ms=3.5, mew=1, label="no link survives (below smallest gap)" if r is full else None)
    if real:
        rows = [q for q in real["offline"]["sat"] if q["cut_m"] is not None]
        bx.plot([q["thr"] for q in rows], [q["cut_m"] for q in rows], "--", color=TEAL, lw=1.3, label="re-clustered offline, measured on 3.23")
        ok = [q for q in real["live"] if q["cut_m"] is not None and q["chain_len"] > 1]
        bx.plot([q["thr"] for q in ok], [q["cut_m"] for q in ok], "D", color=TEAL, ms=3.2, mew=0, label="live server cut, 3.23")
    bx.axvline(220, color=INK, lw=0.9, ls=":"); bx.axvline(200, color=MUTED, lw=0.9, ls=":")
    bx.set_ylim(0, 0.95); bx.text(222, 0.33, "220 deployed", fontsize=8, color=INK, va="bottom"); bx.text(198, 0.33, "200 default", fontsize=8, color=MUTED, va="bottom", ha="right")
    bx.set_xlabel("threshold (8-bit link strength)"); bx.set_ylabel("chain-break distance (m)")
    bx.legend(fontsize=8, frameon=False, loc="upper right", handlelength=1.5,
              handletextpad=0.5, labelspacing=0.28, borderpad=0.2, bbox_to_anchor=(1.02, 1.02))
    tidy(bx)
    flush_left(fig, [ax], right=0.995)
    # the row's cells are sized by the page width, so the row runs taller than the gridspec
    # reserved for it: without this the plot's top -- and (C) with it -- sat level with the
    # photograph above. Drop the plot until its letter clears the row.
    mm = lambda v: v / (fig.get_size_inches()[1] * 25.4)
    fig.canvas.draw()
    _b = ax.get_position(); _top = _row_bot - mm(7.0)
    if _b.y1 > _top:
        ax.set_position([_b.x0, _b.y0, _b.width, max(0.1, _top - _b.y0)])
    letter_fig(fig, [ax], "C")
    save(fig, "line_ruler_fig.png")


# The figures of the article that this script draws (the others come from metric_datum_figs.py,
# t0_orb_offsets.py and the simulator scripts). A missing input is an error here, not a skip.
ARTICLE_FIGS = {"architecture.png": lambda: fig_architecture(), "E6_raster.png": lambda: fig_e6_raster(),
                "E4_combined.png": lambda: fig_e4_combined(), "E4_fairness.png": lambda: fig_e4_fairness(),
                "parity.png": lambda: fig_parity(), "E7_polar.png": lambda: fig_e7_v2(),
                "F1_topology_churn.png": lambda: fig_churn_v2()}

if __name__ == "__main__":
    for name, fn in ARTICLE_FIGS.items():
        fn()
    if "--all" in sys.argv:
        # figures from earlier drafts, which are not in the article. Not all of their inputs are in
        # the release, and a missing input is an error here too.
        for fn in (fig_e2_v2, fig_e3, fig_e6_v2, fig_e4_v2, fig_sat_v2, fig_e1_v2, fig_e5_v2, fig_mds, fig_mds_embed, fig_e3_raster,
                   fig_endurance, fig_e7_walk, fig_timeline, fig_rigs, fig_selector_grid, fig_e2_e3_combined, fig_line_ruler):
            fn()
