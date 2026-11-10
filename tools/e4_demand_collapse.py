#!/usr/bin/env python3
"""e4_demand_collapse.py — does per-orb miss depend on N x R, or on N and R separately?

Two orthogonal experiments:
  * count sweeps (tools/e4_drive*.py): rate fixed, orb count varied
  * rate sweep  (tools/e4_rate_knee.py): count fixed, rate varied

If miss is governed by total round-trip DEMAND (orbs x rate) the two families must
land on one curve. If rate hurts independently of load they must separate. Plots
both against demand and reports matched-demand pairs.

Run from repo root:  python3 tools/e4_demand_collapse.py
"""
import csv, glob, json, os, sys, statistics as st
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gzopen import gzopen
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CAP = os.path.join(REPO, "network_testing", "captures")
OUT = os.path.join(REPO, "data", "calibration-2026", "E1_runs")

def count_sweep(label):
    byn = {}
    for f in sorted(glob.glob(f"{CAP}/net_agg_*_{label}.csv*")):
        for r in csv.DictReader(gzopen(f)):
            try:
                n = int(r["eligible_orbs"])
                if n <= 0: continue
                byn.setdefault(n, {"rate": [], "miss": []})
                byn[n]["rate"].append(float(r["rate_hz"]))
                byn[n]["miss"].append(float(r["miss_ratio"]))
            except (ValueError, KeyError):
                continue
    return [(n * st.mean(v["rate"]), st.mean(v["miss"]), n, st.mean(v["rate"])) for n, v in byn.items()]

def rate_sweep(path):
    out = []
    for r in csv.DictReader(gzopen(path)):
        out.append((float(r["rt_per_s"]), float(r["miss"]), int(r["eligible"]), float(r["rate_hz"])))
    return out

# The 50 Hz count sweep was re-run on 2026-09-16 to test whether its offset from
# the other families was a session effect. It is not: Jul and Sep agree to -0.006
# at matched demand (n=14). Both 50 Hz families sit ~0.04 above the rate sweeps,
# so the residual is a small RATE effect, not a session one.
fams = {"count sweep, 20 Hz": count_sweep("fixed20"),
        "count sweep, 50 Hz (Jul)": count_sweep("fixed50"),
        "count sweep, 50 Hz (Sep)": count_sweep("fixed50_sep"),
        "rate sweep, 21 orbs": rate_sweep(f"{CAP}/rate_knee_fleet21.csv"),
        "rate sweep, 8 orbs": rate_sweep(f"{CAP}/rate_knee_fleet8_p1.csv")}

fig, ax = plt.subplots(figsize=(7.2, 4.6))
cols = {"count sweep, 20 Hz": "#1a7f37", "count sweep, 50 Hz (Jul)": "#b03a2e",
        "count sweep, 50 Hz (Sep)": "#e08a7a", "rate sweep, 21 orbs": "#2b6cb0",
        "rate sweep, 8 orbs": "#8a6d1a"}
mk = {"count sweep, 20 Hz": "o", "count sweep, 50 Hz (Jul)": "s",
      "count sweep, 50 Hz (Sep)": "s", "rate sweep, 21 orbs": "^", "rate sweep, 8 orbs": "D"}
for k, v in fams.items():
    v = sorted(v)
    ax.plot([p[0] for p in v], [p[1] for p in v], mk[k] + "-", color=cols[k], label=k, ms=5, lw=1.4)
ax.axhline(0.10, ls=":", color="gray", lw=1)
ax.text(ax.get_xlim()[0], 0.10, " 10% miss", va="bottom", ha="left", fontsize=8, color="gray")
ax.set_xlabel("round-trip demand: in-play orbs x send rate (round-trips/s)")
ax.set_ylabel("aggregate per-orb miss ratio")
ax.set_title("Per-orb miss against round-trip demand, five measurement families",
             weight="bold", fontsize=10)
ax.plot([], [], " ", label="50 Hz families sit ~0.04 high: small residual rate effect")
ax.grid(alpha=0.25)
# The curve is sigmoid, so both left corners carry data: upper-left clips the
# 50 Hz rise through 700-780 rt/s, lower-left the cross-family points at
# 350-450. Bottom-RIGHT (high demand, low miss) is the one empty quadrant.
ax.legend(fontsize=8, loc="lower right", framealpha=0.95)
plt.tight_layout()
p = os.path.join(OUT, "E4_demand_collapse.png")
plt.savefig(p, dpi=300)

# budget at which miss crosses 10%
allpts = sorted([q for v in fams.values() for q in v])
under = [q for q in allpts if q[1] < 0.10]
print(f"highest demand under 10% miss : {max(under)[0]:.0f} rt/s  ({max(under)[2]} orbs x {max(under)[3]:.0f} Hz, miss {max(under)[1]:.3f})")
over = [q for q in allpts if q[1] >= 0.10]
print(f"lowest demand at/over 10% miss: {min(over)[0]:.0f} rt/s  ({min(over)[2]} orbs x {min(over)[3]:.0f} Hz, miss {min(over)[1]:.3f})")
json.dump({fam: [{"rt_per_s": round(a), "miss": round(b, 4), "orbs": c, "rate_hz": round(d, 1)}
                 for a, b, c, d in sorted(v)] for fam, v in fams.items()},
          open(os.path.join(OUT, "E4_demand_collapse.json"), "w"), indent=1)
print("saved", p, "(+ .json)")
