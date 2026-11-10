#!/usr/bin/env python3
"""orb_sim_report.py -- figures and the report for the simulation (METRIC_DATUM/SIMULATION.html/.pdf)."""
import base64, json, math, os, statistics as st, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from collections import Counter
from metric_datum_lib import D

OUT = os.path.join(D, "METRIC_DATUM"); FIG = os.path.join(OUT, "figs")
S = json.load(open(os.path.join(OUT, "sim.json"))); R = json.load(open(os.path.join(OUT, "datum.json")))
INK, INK2, GRID, NEUTRAL = "#0b0b0b", "#52514e", "#e6e5e0", "#c9c8c2"; BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8, "axes.edgecolor": NEUTRAL, "axes.linewidth": 0.6, "axes.labelcolor": INK2,
                     "xtick.color": INK2, "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False, "text.color": INK,
                     "axes.titlesize": 8.5, "axes.titleweight": "bold", "axes.titlelocation": "left", "figure.dpi": 200, "savefig.dpi": 200,
                     "savefig.bbox": "tight", "savefig.facecolor": "white", "legend.frameon": False})
def grid(ax, axis="y"): ax.grid(axis=axis, color=GRID, lw=0.6); ax.set_axisbelow(True)
KEYS = ["e1_wide_A", "e1_wide_B", "e1_wide_C", "spiral_wide", "e1_near_A", "e1_near_B", "e1_near_C", "spiral_tight"]
NAME = {"e1_wide_A": "3 m square A", "e1_wide_B": "3 m square B", "e1_wide_C": "3 m square C", "spiral_wide": "Wide spiral",
        "e1_near_A": "Close pairs A", "e1_near_B": "Close pairs B", "e1_near_C": "Close pairs C", "spiral_tight": "Tight spiral"}
BINS = [0, 0.15, 0.3, 0.5, 0.75, 1.0, 1.5]; BLAB = ["<0.15", "0.15–0.3", "0.3–0.5", "0.5–0.75", "0.75–1", "1–1.5"]
SW = ["0.07", "0.1", "0.15", "0.2", "0.3"]


def fig_calibration():
    fig, axs = plt.subplots(1, 2, figsize=(7.1, 2.8), gridspec_kw={"width_ratios": [1, 1.3]})
    ax = axs[0]; labels = ["1–1.1", "1.1–1.25", "1.25–1.5", "1.5–2", "2–3", "3–5", "5–10", ">10"]; x = range(8)
    ax.plot(x, [b["correct_pct"] for b in S["ordering"]["real"]["near"]], color=BLUE, lw=2, marker="o", ms=4, mec="white", label="measured (measured rigs)")
    ax.plot(x, S["ordering"]["sim"]["near"], color=ORANGE, lw=2, marker="o", ms=4, mec="white", label="simulated")
    ax.set_xticks(list(x)); ax.set_xticklabels(labels, rotation=40, ha="right"); ax.set_ylim(45, 102); ax.axhline(50, color=NEUTRAL, lw=0.8)
    ax.set_xlabel("how many times farther the farther pair is"); ax.set_ylabel("ranked the right way round (%)"); ax.set_title("Ranking two pairs, nearer one under 0.56 m")
    ax.legend(loc="lower right", fontsize=7); grid(ax)
    ax = axs[1]; y = range(len(KEYS))
    for i, k in enumerate(KEYS):
        v = S["validate"]["1"][k]; v15 = S["validate"]["1.5"][k]
        ax.plot([v["real"]["window"]], [i + 0.0], "o", color=BLUE, ms=5, mec="white")
        ax.plot([v["sim"]["window"]], [i + 0.22], "s", color=ORANGE, ms=4.5, mec="white"); ax.plot([v15["sim"]["window"]], [i - 0.22], "D", color=AQUA, ms=4, mec="white")
    ax.set_yticks(list(y)); ax.set_yticklabels([NAME[k] for k in KEYS]); ax.tick_params(axis="y", length=0, labelcolor=INK); ax.invert_yaxis()
    ax.set_xlabel("width of the correct-cut window (strength units)"); ax.set_title("The real rigs, simulated"); grid(ax, "x")
    h = [plt.Line2D([], [], marker="o", color=BLUE, lw=0, mec="white", ms=5), plt.Line2D([], [], marker="s", color=ORANGE, lw=0, mec="white", ms=4.5), plt.Line2D([], [], marker="D", color=AQUA, lw=0, mec="white", ms=4)]
    ax.legend(h, ["measured", "simulated, calibrated noise", "simulated, noise × 1.5"], loc="lower right", fontsize=7)
    fig.tight_layout(w_pad=1.5); fig.savefig(os.path.join(FIG, "sim1_calibration.png")); plt.close(fig)


def fig_walkers():
    fig, axs = plt.subplots(1, 2, figsize=(7.1, 2.7), gridspec_kw={"width_ratios": [1.5, 1]})
    ax = axs[0]; W = S["walkers"]
    s = W["server k10 floor220"]["series"]; ax.plot([r["t"] for r in s], [r["datum_clusters"] for r in s], color=INK, lw=1.2, label="algorithm on true distances")
    ax.plot([r["t"] for r in s], [r["clusters"] for r in s], color=BLUE, lw=1.6, label="server (floor 220)")
    s = W["orb k6 no floor"]["series"]; ax.plot([r["t"] for r in s], [r["clusters"] for r in s], color=ORANGE, lw=1.6, label="orb alone (no floor)")
    ax.set_ylim(0, 105); ax.set_xlabel("time (s)"); ax.set_ylabel("clusters returned"); ax.set_title("100 orbs walking at random in 8 × 8 m"); ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.22), fontsize=7, ncol=3); grid(ax)
    ax = axs[1]; sz = {int(k): v for k, v in W["orb k6 no floor"]["sizes"].items()}; tot = sum(k * v for k, v in sz.items())
    ks = sorted(k for k in sz if k >= 2); ax.bar(ks, [100 * k * sz[k] / tot for k in ks], color=ORANGE, width=0.8)
    ax.set_xlabel("cluster size"); ax.set_ylabel("share of orbs (%)"); ax.set_title(f"Orb alone: {100 * sz.get(1, 0) / tot:.0f}% of orbs single, the rest in one blob"); ax.set_xlim(0, max(ks) + 3); grid(ax)
    fig.tight_layout(w_pad=1.5); fig.savefig(os.path.join(FIG, "sim2_walkers.png")); plt.close(fig)


def cell(rows, lo, hi, key):
    rr = [r for r in rows if lo <= r["sep_between_m"] < hi]
    if len(rr) < 20: return None
    if key == "window": return 100 * sum(r["win_hi"] > r["win_lo"] for r in rr) / len(rr)
    return 100 * sum(r[key] for r in rr) / len(rr)


def fig_resolution():
    panels = [("1", "window", "Any cut could"), ("1", "exact_truth", "Server does"), ("1", "orb_exact", "Orb alone does"), ("1.5", "exact_truth", "Server, noise × 1.5")]
    fig, axs = plt.subplots(1, 4, figsize=(7.1, 2.55), sharey=True)
    cmap = matplotlib.colors.LinearSegmentedColormap.from_list("b", ["#f3f7fc", "#cde2fb", "#6da7ec", "#2a78d6", "#104281"])
    real = {"Close pairs": (0.381, 100), "Tight spiral": (0.529, 0), "Wide spiral": (0.879, 100), "3 m square": (2.88, 100)}
    for ax, (scale, key, title) in zip(axs, panels):
        M = [[cell(S["resolution"][scale][sw], lo, hi, key) for lo, hi in zip(BINS, BINS[1:])] for sw in SW]
        A = [[(-1 if v is None else v) for v in row] for row in M]
        im = ax.imshow(A, cmap=cmap, vmin=0, vmax=100, aspect="auto", origin="lower")
        for i, row in enumerate(M):
            for j, v in enumerate(row):
                ax.text(j, i, "–" if v is None else f"{v:.0f}", ha="center", va="center", fontsize=6.5, color="white" if (v or 0) > 60 else INK)
        ax.set_xticks(range(len(BLAB))); ax.set_xticklabels(BLAB, rotation=40, ha="right", fontsize=6.5); ax.set_title(title, fontsize=7.5)
        ax.set_xlabel("nearest gap between groups (m)", fontsize=7)
        if key == "exact_truth" and scale == "1":
            for name, (gap, ok) in real.items():
                j = next((jj for jj, (lo, hi) in enumerate(zip(BINS, BINS[1:])) if lo <= gap < hi), len(BLAB) - 1)
                ax.plot(j + 0.3, 0.3, marker="o" if ok else "x", color=ORANGE, ms=5, mew=1.5)
    axs[0].set_yticks(range(len(SW))); axs[0].set_yticklabels(SW); axs[0].set_ylabel("spacing inside a group (m)")
    fig.text(0.5, -0.06, "100 orbs in 12 moving groups, 1,800 frames per row. Orange marks on the server panel: the real rigs at their spacing and gap (circle recovered live, cross not; the 3 m square sits in the last column).", ha="center", fontsize=7, color=INK2)
    fig.tight_layout(w_pad=0.6); fig.savefig(os.path.join(FIG, "sim3_resolution.png")); plt.close(fig)


def fig_sweeps():
    rows = [("noise_scale", "noise relative to calibrated", 1.0), ("neighbours_k", "neighbours reported", 10), ("floor", "floor", 220), ("gain", "gain", 3.0),
            ("n_orbs", "orbs in play (groups of about 8)", 100), ("n_groups_of_100", "groups among 100 orbs", 12), ("hold_s", "server hold on links (s)", 6.0)]
    fig, axs = plt.subplots(2, 4, figsize=(7.1, 4.0)); axs = axs.flat
    for ax, (key, xl, dep) in zip(axs, rows):
        s = S["sweeps"][key]; x = [r["value"] for r in s]
        ax.plot(x, [r["window_pct"] for r in s], color=AQUA, lw=1.6, marker="o", ms=3.5, mec="white", label="a correct cut exists")
        ax.plot(x, [r["exact_truth"] for r in s], color=BLUE, lw=1.6, marker="o", ms=3.5, mec="white", label="server exactly right")
        ax.plot(x, [100 * r["ari_truth"] for r in s], color=INK2, lw=1.0, ls=(0, (3, 2)), label="server ARI × 100")
        ax.axvline(dep, color=NEUTRAL, lw=0.8); ax.set_ylim(-3, 104); ax.set_xlabel(xl, fontsize=7); ax.tick_params(labelsize=7); grid(ax)
        if key == "floor": ax.set_xticks([0, 200, 220, 235]); ax.set_xticklabels(["none", "200", "220", "235"], rotation=40, ha="right")
    axs[7].axis("off"); h, l = axs[0].get_legend_handles_labels(); axs[7].legend(h, l, loc="center left", fontsize=7.5)
    axs[0].set_ylabel("frames (%)"); axs[4].set_ylabel("frames (%)")
    fig.suptitle("Parameter sweeps: 100 orbs, 12 moving groups of touching orbs, 300 frames each", x=0.01, ha="left", fontsize=8.5, fontweight="bold")
    fig.tight_layout(h_pad=1.2, w_pad=0.8); fig.savefig(os.path.join(FIG, "sim4_sweeps.png")); plt.close(fig)


def k22_text():
    p = os.path.join(OUT, "sim_k22.json")
    if not os.path.exists(p): return ""
    K = json.load(open(p)); a = {r["k"]: r for r in K["s_w 0.07, noise x1"]}; b = {r["k"]: r for r in K["s_w 0.07, noise x1.5"]}; c = {r["k"]: r for r in K["s_w 0.1, noise x1"]}
    return f"""<ul>
<li><b>Below four neighbours the clustering has no chance.</b> At two reports per orb the server is right on {a[2]['server']:.0f}% of frames and at three on {a[3]['server']:.0f}%, although a correct cut exists on {a[2]['window']:.0f}% and {a[3]['window']:.0f}%: the needed links are reported, but the gap rule has too few values to find its jump in.</li>
<li><b>The knee is at five to six.</b> Touching groups, calibrated noise: {a[4]['server']:.0f}% at four, {a[5]['server']:.0f}% at five, {a[6]['server']:.0f}% at six, {a[10]['server']:.0f}% at ten, {a[21]['server']:.0f}% with every pair. The orb's six is one step past the knee, the server's ten is on the plateau, and reporting everything adds under a point.</li>
<li><b>The gap rule alone is not monotone in the count.</b> It peaks at five ({a[5]['gap_alone']:.0f}%), falls to about {min(a[k]['gap_alone'] for k in range(8, 15)):.0f}% between eight and fourteen, and recovers to {a[21]['gap_alone']:.0f}% once every pair is reported. In between, some pairs carry one report and others two, and the mean-or-single rule puts single reports on a different footing from averaged ones; the floor and the cut smoothing hide this on the server.</li>
<li><b>At 1.5 × noise the shape holds</b> with every curve lower: {b[6]['server']:.0f}% at six, {b[10]['server']:.0f}% at ten, {b[21]['server']:.0f}% with every pair.</li>
<li><b>At 0.10 m spacing the plateau is lower,</b> {c[10]['server']:.0f}% at ten, and no count repairs it: the limit is the spacing, not the report.</li>
<li><b>Against the real rigs.</b> The measured server curves on the close pairs and the 3 m square rise from about 0 at two to 95 to 100% from seven, as the simulation does. The measured gap rule alone sits at 50 to 60% where the simulation gives 75 to 85%, the same optimism as in Section 2.</li>
</ul>"""


def img(name):
    return f'<img src="data:image/png;base64,{base64.b64encode(open(os.path.join(FIG, name), "rb").read()).decode()}" alt="{name}">'


def main():
    fig_calibration(); fig_walkers(); fig_resolution(); fig_sweeps()
    N = S["noise"]; V = S["validate"]
    def vrow(k):
        a, b = V["1"][k], V["1.5"][k]
        return (f"<tr><td class='l'>{NAME[k]}</td><td>{a['real']['window']:.0f}</td><td>{a['sim']['window']:.0f}</td><td>{b['sim']['window']:.0f}</td>"
                f"<td>{a['real']['gap_alone']:.0f}</td><td>{a['sim']['gap_alone']:.0f}</td><td>{b['sim']['gap_alone']:.0f}</td>"
                f"<td>{a['real']['server']:.0f}</td><td>{a['sim']['server']:.0f}</td><td>{b['sim']['server']:.0f}</td>"
                f"<td>{a['real']['orb']:.0f}</td><td>{a['sim']['orb']:.0f}</td><td>{b['sim']['orb']:.0f}</td></tr>")
    vt = ("<table><thead><tr><th rowspan=2 class='l'>Rig</th><th colspan=3>Window width (units)</th><th colspan=3>Gap rule alone, exact %</th><th colspan=3>Server, exact %</th><th colspan=3>Orb alone, exact %</th></tr>"
          "<tr>" + "<th>real</th><th>sim</th><th>sim ×1.5</th>" * 4 + "</tr></thead><tbody>" + "".join(vrow(k) for k in KEYS) + "</tbody></table>")
    sw = S["sweeps"]; W = S["walkers"]
    res1 = S["resolution"]["1"]
    def rec(sw_, key): rows = res1[sw_]; return 100 * sum((r["win_hi"] > r["win_lo"]) if key == "window" else r[key] for r in rows) / len(rows)
    html = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Simulating the proximity clusterer</title>
<style>
:root {{ --ink:#0b0b0b; --ink2:#52514e; --rule:#dddcd6; --soft:#f5f4f0; }} * {{ box-sizing:border-box; }}
body {{ margin:0; color:var(--ink); background:#fff; font:10.5pt/1.5 "Helvetica Neue", Helvetica, Arial, sans-serif; }}
main {{ max-width:185mm; margin:0 auto; padding:14mm 16px 20mm; }} h1 {{ font-size:20pt; line-height:1.2; margin:0 0 4px; }}
h2 {{ font-size:13pt; margin:24px 0 6px; padding-top:8px; border-top:1px solid var(--rule); break-after:avoid; }} p {{ margin:6px 0; }} .sub {{ color:var(--ink2); margin:0 0 12px; }}
ul, ol {{ margin:6px 0; padding-left:20px; }} li {{ margin:3px 0; }} figure {{ margin:12px 0; break-inside:avoid; }} figure img {{ width:100%; display:block; }}
figcaption {{ color:var(--ink2); font-size:9pt; margin-top:4px; }} .box {{ background:var(--soft); border-radius:6px; padding:10px 14px; margin:10px 0; }}
table {{ border-collapse:collapse; width:100%; font-size:8.6pt; margin:8px 0; break-inside:avoid; }} th, td {{ padding:4px 6px; border-bottom:1px solid var(--rule); text-align:right; vertical-align:top; font-variant-numeric:tabular-nums; }}
th {{ font-weight:600; color:var(--ink2); border-bottom:1px solid var(--ink2); }} .l {{ text-align:left; }} code {{ font:9pt ui-monospace, monospace; background:var(--soft); padding:0 3px; }}
@page {{ size:A4; margin:14mm 13mm; }} @media print {{ main {{ padding:0; max-width:none; }} }}
</style></head><body><main>
<h1>Simulating the proximity clusterer</h1>
<p class="sub">nOdes. 100 orbs moving in 2-D, RSSI as a calibrated noisy function of true distance, the deployed pipeline run on it. 5 October 2026.</p>
<p><b>The short version.</b> The simulator reproduces the measured ranking behaviour of the radio and the measured order of the correct-cut windows, but with a Gaussian noise model it is optimistic: the measured windows are mostly narrower than the simulated ones (0.3 to 1.2 of them), and the gap-rule failures seen in the arena do not occur in simulation at calibrated noise. Scaling the noise by 1.5 matches the window widths. With that in mind, the 100-orb runs say three things. Random motion produces no clusters, and without the floor the gap rule flips between all singletons and one blob of 90 orbs. Groups are recoverable only when the orbs inside them are within about 0.10 m of each other, whatever the gap between groups. And the window closes as the fleet grows, because the strongest spurious link between groups is a maximum over more and more pairs.</p>

<h2>1. The model</h2>
<div class="box"><b>Radio.</b> strength = f(d) + a<sub>i</sub> + a<sub>j</sub> + u<sub>ij</sub> + e<sub>ij</sub> + v<sub>ij</sub>(t), then × 3/2.55 and clipped at 255. f is the two-slope curve fitted to the measured rigs (break at {S['model']['d_break_m']:.2f} m). The terms are fitted to the 25 September captures: a per-orb offset (SD {N['orb']} units), a per-pair static offset (SD {N['pair']}), a per-direction static offset (SD {N['dirn']}, the two reports of one link disagree by this much), and a per-frame wander after the orb's own smoothing (SD {N['frame']}, correlation time {N['tau_frame']} s). 2.55 units are 1 dB. Each orb reports its 10 strongest links; the server takes the mean of the two reports, holds each link with a 6 s time constant, applies the gap rule, smooths the cut, and floors it at 220. The orb reports 6, has no hold, no smoothing and no floor.</div>
<div class="box"><b>Motion.</b> Walkers: velocity is an Ornstein-Uhlenbeck process (0.3 m/s, 4 s), walls reflect. Groups: rigid rings of orbs with neighbours s<sub>w</sub> apart (0.07 m is shells touching), group sizes drawn so that singletons and pairs occur, ring centres walking at 0.2 m/s in a 10 × 10 m arena. 5 frames per second.</div>
<p>Every result is scored as the captures were: against the clustering the algorithm returns from true distances, or against the built groups, as frames exactly right and ARI.</p>

<h2>2. Does the simulator match the captures?</h2>
<figure>{img("sim1_calibration.png")}<figcaption>Figure 1. Left: the ranking test of the datum report, measured and simulated. Right: the eight clump captures rebuilt in the simulator at their measured positions, with the measured width of the correct-cut window beside the simulated one at calibrated noise and at 1.5 × noise.</figcaption></figure>
{vt}
<ul>
<li><b>Ranking matches.</b> The simulated curve is within a few points of the measured one at every distance ratio.</li>
<li><b>Windows are too wide at calibrated noise,</b> by a factor 1.2 to 2, and every selector succeeds on every frame where the real ones failed (close pairs C, the tight spiral). At 1.5 × noise the window widths match to within 10 units on six of eight rigs.</li>
<li><b>What the model lacks</b> is heavy tails: in the arena one within-group link in the tight spiral read 174 where the model puts 255, and the real within-group links are both weaker and more spread than a Gaussian around the curve. The within-group geometry on the clump rigs is also modelled, not measured. A capture with each orb's position measured inside its group would fix both.</li>
</ul>

<h2>3. 100 orbs moving at random</h2>
<figure>{img("sim2_walkers.png")}<figcaption>Figure 2. Left: clusters returned over two minutes by the algorithm on true distances, by the server, and by the orb alone. Right: how the orbs are spread over the clusters the orb alone returns, sizes two and up.</figcaption></figure>
<p>With no built structure, the true-distance algorithm returns {W['server k10 floor220']['summary']['datum_clusters']:.0f} clusters on average among 100 orbs, nearly all singletons, and the server returns {W['server k10 floor220']['summary']['clusters']:.0f}. The orb, with no floor, returns {W['orb k6 no floor']['summary']['clusters']:.0f}: the gap rule always finds a jump somewhere and cuts there, so it flips between nearly all singletons and one blob of about 90 orbs (the median fallback, which links the closer half of all pairs), and the answer changes from frame to frame (frame-to-frame ARI {W['orb k6 no floor']['summary']['stability']:.2f} against {W['server k10 floor220']['summary']['stability']:.2f} for the server). The floor is what stops this. It is also what fails on the tight spiral. The two facts are the same parameter.</p>

<h2>4. The resolution map</h2>
<figure>{img("sim3_resolution.png")}<figcaption>Figure 3. For 100 orbs in 12 moving groups: the share of frames on which the built groups are recovered, by the spacing of orbs inside a group and the nearest gap between groups.</figcaption></figure>
<ul>
<li><b>Spacing inside a group decides it.</b> With orbs touching (0.07 m) a correct cut exists on {rec('0.07', 'window'):.0f}% of frames and the server finds it on {rec('0.07', 'exact_truth'):.0f}%. At 0.10 m the window is as common but the server drops to {rec('0.1', 'exact_truth'):.0f}%. At 0.15 m no cut works on {100 - rec('0.15', 'window'):.0f}% of frames and the server never recovers the groups. At 0.20 m and beyond nothing works at any gap.</li>
<li><b>The gap between groups matters much less,</b> once it exceeds about 0.3 m. The deployed cut corresponds to 0.16 m, and the flat region of the radio begins at 0.56 m, so a group whose members are more than 0.15 m apart reads as a set of singletons and a group 0.5 m or 3 m from its neighbour reads the same.</li>
<li><b>The real rigs sit where the map says they should.</b> All four were built touching, and the three that were recovered live have gaps of 0.38, 0.88 and 2.88 m. The tight spiral, at 0.53 m, failed for a reason the map does not contain: the floor sitting below that capture's window.</li>
<li><b>At 1.5 × noise the map empties.</b> Touching groups are recovered on 5 to 19% of frames. The real system is somewhere between the two panels.</li>
</ul>

<h2>5. Parameter sweeps at 100 orbs</h2>
<figure>{img("sim4_sweeps.png")}<figcaption>Figure 4. Twelve moving groups of touching orbs, 300 frames per point. Green: a correct cut exists. Blue: the server returns the built groups exactly. Grey: the server's ARI.</figcaption></figure>
<ul>
<li><b>Fleet size closes the window.</b> A correct cut exists on {sw['n_orbs'][0]['window_pct']:.0f}% of frames with 20 orbs, {sw['n_orbs'][1]['window_pct']:.0f}% with 50 and {sw['n_orbs'][2]['window_pct']:.0f}% with 100, at the same density of groups. The strongest between-group link is a maximum over thousands of pairs, and extremes grow with the count.</li>
<li><b>Neighbours reported.</b> Six reports per orb, the orb's setting, leaves the server exactly right on {sw['neighbours_k'][1]['exact_truth']:.0f}% of frames against {sw['neighbours_k'][2]['exact_truth']:.0f}% at ten and {sw['neighbours_k'][3]['exact_truth']:.0f}% at fifteen. With 100 orbs the top-6 view hides links the gap rule needs; on the 21-orb rigs it did not.</li>
<li><b>Floor.</b> None or 200: {sw['floor'][0]['exact_truth']:.0f}%. 220: {sw['floor'][2]['exact_truth']:.0f}%. 235: {sw['floor'][3]['exact_truth']:.0f}%. The right floor is a narrow band, as in the arena.</li>
<li><b>Gain.</b> Unclipped (2.55) fails outright at 100 orbs: {sw['gain'][0]['exact_truth']:.0f}%. 3.0: {sw['gain'][1]['exact_truth']:.0f}%, 3.5: {sw['gain'][2]['exact_truth']:.0f}%, 4.0: {sw['gain'][3]['exact_truth']:.0f}%. In simulation the clip helps, because it ties all touching links at 255 and lifts them clear of the between-group maximum. This is the one place the simulation disagrees with the arena, where more gain only narrowed the window; the arena captures could not test gain below 3.</li>
<li><b>Noise.</b> Exact recovery falls from {sw['noise_scale'][0]['exact_truth']:.0f}% with no noise to {sw['noise_scale'][2]['exact_truth']:.0f}% at calibrated noise and {sw['noise_scale'][3]['exact_truth']:.0f}% at 1.5 ×. Even with no noise the server is not always right, because the gap rule is.</li>
<li><b>Hold time</b> between 0 and 12 s changes nothing here, because the groups move slowly. It would matter for handled orbs.</li>
</ul>

<h2>6. 22 orbs: neighbours reported from 2 to 21</h2>
<figure>{img("sim5_k22.png")}<figcaption>Figure 5. 22 orbs in six moving groups in a 6 × 6 m arena, three seeds × 300 frames per point. Markers on the first panel are the real 18- and 21-orb rigs from the datum report, re-clustered at 2 to 10 neighbours, averaged over passes.</figcaption></figure>
{k22_text()}
<h2>7. Simulation against reality</h2>
<table><thead><tr><th class="l">Claim</th><th class="l">Arena captures</th><th class="l">Simulation</th></tr></thead><tbody>
<tr><td class="l">RSSI ranks distance only under 0.56 m and only at a threefold difference</td><td class="l">measured</td><td class="l">reproduced</td></tr>
<tr><td class="l">A correct cut exists on every frame for touching groups 0.38 m or more apart</td><td class="l">8 of 8 captures</td><td class="l">yes at 21 orbs; 72% of frames at 100 orbs</td></tr>
<tr><td class="l">The gap rule fails where the window is narrow</td><td class="l">close pairs C, tight spiral</td><td class="l">not at calibrated noise; yes at 1.5 ×</td></tr>
<tr><td class="l">The floor rescues and breaks in equal measure</td><td class="l">tight spiral broken by it</td><td class="l">without it, a 90-orb blob on half the frames</td></tr>
<tr><td class="l">Neighbour count is not a radio limit</td><td class="l">true at 18 to 21 orbs</td><td class="l">false at 100 orbs: six reports hide needed links</td></tr>
<tr><td class="l">More gain never helps</td><td class="l">true from 3 upward</td><td class="l">clipping helps between 2.55 and 3; agrees from 3 upward</td></tr>
</tbody></table>
<p><b>What the simulation adds</b> that the captures could not: the fleet-size effect, the within-group spacing limit, the behaviour under random motion, and the case for the clip. <b>What it needs</b> before it can be trusted on the hard cases: a heavy-tailed within-group link model, which means one capture with every orb's position measured inside a touching group and the raw per-pair strengths kept.</p>
<p class="sub" style="margin-top:16px">Regenerate with <code>python3 tools/orb_sim.py && python3 tools/orb_sim_report.py</code>. Numbers in <code>METRIC_DATUM/sim.json</code>.</p>
</main></body></html>"""
    path = os.path.join(OUT, "SIMULATION.html"); open(path, "w").write(html)
    subprocess.run(["google-chrome", "--headless=new", "--no-sandbox", "--disable-gpu", "--no-pdf-header-footer", f"--print-to-pdf={os.path.join(OUT, 'SIMULATION.pdf')}", "file://" + path], check=True, capture_output=True, timeout=120)
    print("wrote", path, "and SIMULATION.pdf")


if __name__ == "__main__":
    main()
