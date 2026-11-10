#!/usr/bin/env python3
"""paper_v5_numbers.py -- the numbers the v5 revision adds beyond METRIC_DATUM: the per-orb delivery
distribution for the delivery sweeps (miss rate per orb, Jain index) and a block-bootstrap interval
on the correlation in the 22 July deployment recording. Writes METRIC_DATUM/extra_v5.json.

    python3 tools/paper_v5_numbers.py
"""
import csv, json, os, random, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gzopen import gzopen
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
D = os.path.join(ROOT, "data", "calibration-2026"); CAP = os.path.join(ROOT, "network_testing", "captures")
out = {}

# ---- E4: per-orb miss at each in-play level, three arms
ARMS = {"fixed50": ["net_orb_1782915562_e4_fixed50.csv"], "fixed20": ["net_orb_1789562372_e4_fixed20.csv"],
        "adaptive": ["net_orb_1782914460_e4_autorate.csv", "net_orb_1782914870_e4_autorate.csv"]}
def jain(x): x = np.asarray(x, float); return float(x.sum() ** 2 / (len(x) * (x ** 2).sum())) if (x ** 2).sum() > 0 else 1.0
e4 = {}
for arm, files in ARMS.items():
    acc = {}
    for f in files:
        for row in csv.DictReader(gzopen(os.path.join(CAP, f))):
            try: n = int(row["eligible_orbs"]); m = float(row["missed"])
            except Exception: continue
            if int(float(row.get("eligible", 1))) == 0: continue
            e = acc.setdefault(n, {}).setdefault(row["serial"], [0.0, 0]); e[0] += m; e[1] += 1
    levels = {}
    for n, orbs in acc.items():
        miss = {s: v[0] / v[1] for s, v in orbs.items() if v[1] >= 20}
        if len(miss) < 4: continue
        m = np.array(list(miss.values()))
        levels[n] = dict(n_orbs=len(m), mean=float(m.mean()), median=float(np.median(m)), worst=float(m.max()), best=float(m.min()),
                         sd=float(m.std()), iqr=float(np.percentile(m, 75) - np.percentile(m, 25)), jain_delivered=jain(1 - m))
    e4[arm] = {str(k): levels[k] for k in sorted(levels)}
    top = max(levels); e4[arm]["full_fleet"] = dict(level=top, **levels[top])
out["e4"] = e4

# ---- deployment recording: Spearman rho with a block bootstrap (blocks of 10 s, the EWMA time constant)
f = os.path.join(D, "..", "deployment-20260722", "capture-20260722-135552.jsonl")
rows = [json.loads(l) for l in gzopen(f)]
t = np.array([r["t"] for r in rows]); act = np.array([r["activity"] for r in rows], float)
ncl = np.array([r["num_clusters"] for r in rows], float); norb = np.array([r["num_orbs"] for r in rows], float)
b = np.floor(t - t[0]).astype(int)
bins = {}
for i, k in enumerate(b): bins.setdefault(k, []).append(i)
A, C, M = [], [], []
for k in sorted(bins):
    idx = bins[k]
    if norb[idx].mean() < 20: continue
    A.append(act[idx].mean()); C.append(ncl[idx].mean()); M.append(k / 60)
A = np.array(A); C = np.array(C); M = np.array(M)          # M: minutes into the recording
def avgrank(x):
    # tied values share their mean rank; ordinal ranks would order the many tied cluster counts arbitrarily
    x = np.asarray(x, float); o = np.argsort(x, kind="stable"); xs = x[o]; r = np.empty(len(x)); i = 0
    while i < len(x):
        j = i
        while j + 1 < len(x) and xs[j + 1] == xs[i]: j += 1
        r[o[i:j + 1]] = (i + j) / 2; i = j + 1
    return r
def spearman(x, y):
    return float(np.corrcoef(avgrank(x), avgrank(y))[0, 1])
rho = spearman(A, C); rng = random.Random(1); L = 10; N = len(A); nb = N // L + 1; boots = []
for _ in range(2000):
    idx = np.concatenate([np.arange(s, s + L) % N for s in (rng.randrange(N) for _ in range(nb))])[:N]
    boots.append(spearman(A[idx], C[idx]))
# effective sample size from the lag-1 autocorrelation of the ranks
def ac1(x): x = x - x.mean(); return float((x[:-1] * x[1:]).sum() / (x * x).sum())
r1 = max(ac1(avgrank(A)), ac1(avgrank(C)))
out["deployment"] = dict(bins_1s=int(N), rho=rho, ci_lo=float(np.percentile(boots, 2.5)), ci_hi=float(np.percentile(boots, 97.5)), block_s=L,
                         lag1_autocorr=r1, n_eff=float(N * (1 - r1) / (1 + r1)), minutes=float((t[-1] - t[0]) / 60), orbs_mean=float(norb[norb >= 20].mean()))
# the three parts of the scatter (supplementary S9): few clusters, the band near one cluster per orb, and the rest
few, band = C <= 5, C >= 19.5; mid = ~few & ~band; slow = band & (A < 0.25)
def part(m): return dict(bins=int(m.sum()), minutes=sorted(set(int(v) for v in np.floor(M[m]))),
                         motion_min=float(A[m].min()), motion_max=float(A[m].max()), motion_median=float(np.median(A[m])))
out["deployment"]["phases"] = dict(first_minute=float(M.min()), last_minute=float(M.max()), few_clusters_le5=part(few),
                                   band_ge19p5=part(band), between=part(mid), band_motion_below_0p25=part(slow),
                                   band_within_27_to_40=int((band & (M >= 27) & (M < 41)).sum()),
                                   band_slow_within_29_to_39=int((slow & (M >= 29) & (M < 40)).sum()))
json.dump(out, open(os.path.join(D, "METRIC_DATUM", "extra_v5.json"), "w"), indent=1)
print(json.dumps({k: (v["full_fleet"] if k != "deployment" else v) for k, v in [(a, e4[a]) for a in e4] + [("deployment", out["deployment"])]}, indent=1))
