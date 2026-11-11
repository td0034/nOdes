#!/usr/bin/env python3
"""cluster_parity_host.py -- the firmware's clustering routine and the server's, given the same input.

The comparison between the regimes in the article (supplementary S7) is made on different inputs:
the firmware clusters the six strongest neighbours each orb broadcasts, the server the ten each
orb reports to it. A disagreement there can come from the input or from the code. Here both
routines are given the same matrix, which is the firmware's own matrix after its smoothing. What
is left to differ is the code of the gap rule and the flood-fill, and the server's floor on the cut.

The firmware side is the C of compute_cluster_ids() from client/main/hello_world_main.c,
compiled for this machine (tools/fw_cluster_host/fw_cluster.c). It is not a Python copy, because
a copy would hide differences in integer arithmetic. The script compiles it with the C compiler
named by the environment variable CC, or cc.

The server side is run at three floors: 220 (deployed, server/prompt_settings.csv), 200 (the
default in the code) and 0, which shows how much of the disagreement is the floor.

Input: the sniffer capture e6_20260908-122436_e2_concurrent, an independent record of the orbs'
ESP-NOW broadcasts on the office spiral. The file ends without a gzip end marker because the
capture was interrupted; the records before that point are complete and are all used.

    python3 tools/cluster_parity_host.py     # writes E1_runs/cluster_parity_host.json
"""
import gzip, json, os, subprocess, statistics as st, sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sat_ari_truth import ari                      # noqa: E402
from mutual_knn_eval import adaptive_gap_thr       # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CAP = os.path.join(REPO, "data/calibration-2026/E6_runs/raw/e6_20260908-122436_e2_concurrent.jsonl.gz")
SRC = os.path.join(REPO, "tools/fw_cluster_host/fw_cluster.c")
BIN = os.path.join(REPO, "tools/fw_cluster_host/fw_cluster")
OUT = os.path.join(REPO, "data/calibration-2026/E1_runs")
WINDOW = 0.5
FLOORS = [220, 200, 0]   # deployed (prompt_settings.csv), code default, and removed

def server_flood(n, sym, thr):
    adj = defaultdict(list)
    for a in range(n):
        for b in range(a + 1, n):
            if sym[a][b] >= thr: adj[a].append(b); adj[b].append(a)
    lab, cid = {}, 0
    for s in range(n):
        if s in lab: continue
        stk = [s]
        while stk:
            x = stk.pop()
            if x in lab: continue
            lab[x] = cid
            for y in adj[x]:
                if y not in lab: stk.append(y)
        cid += 1
    return lab

def frames_from_sniffer(path, window=WINDOW):
    rows, t0, out, nread, truncated = {}, None, [], 0, False
    try:
        for line in gzip.open(path, "rt"):
            try: d = json.loads(line)
            except json.JSONDecodeError: truncated = True; break
            if d.get("type") != "frame": continue
            nread += 1
            t = d["t"]
            if t0 is None: t0 = t
            if t - t0 >= window:
                if len(rows) >= 4: out.append(dict(rows))
                rows, t0 = {}, t
            rows[int(d["slot"])] = {int(p["slot"]): int(p["strength"]) for p in d["peers"]}
    except EOFError:
        truncated = True
    if len(rows) >= 4: out.append(dict(rows))
    if truncated:
        print(f"NOTE: capture truncated (no gzip end-of-stream marker); used the "
              f"{nread} broadcast records that decoded cleanly.")
    return out

def main():
    if not os.path.exists(BIN) or os.path.getmtime(BIN) < os.path.getmtime(SRC):
        cc = os.environ.get("CC", "cc")
        try: subprocess.run([cc, "-O2", "-o", BIN, SRC], check=True)
        except (OSError, subprocess.CalledProcessError) as e: sys.exit(f"could not compile {SRC} with {cc}: {e}")
    fr = frames_from_sniffer(CAP)
    slots = sorted({s for f in fr for s in f}); idx = {s: i for i, s in enumerate(slots)}
    n = len(slots)
    print(f"{len(fr)} reconstructed frames, {n} slots, {WINDOW}s window\n")

    stdin_lines = []
    for f in fr:
        m = [[0]*n for _ in range(n)]
        for a, peers in f.items():
            for b, s in peers.items():
                if b not in idx: continue
                ia, ib = idx[a], idx[b]
                prev = max(m[ia][ib], m[ib][ia])
                m[ia][ib] = m[ib][ia] = ((prev + s)//2) if prev else s
        stdin_lines.append(str(n) + " " + " ".join(str(v) for row in m for v in row))

    res = subprocess.run([BIN], input="\n".join(stdin_lines), capture_output=True, text=True)
    fw_out = [l.split() for l in res.stdout.strip().split("\n") if l.strip()]
    assert len(fw_out) == len(stdin_lines), f"{len(fw_out)} vs {len(stdin_lines)}"

    # decode once: firmware labels, firmware threshold, and the post-EWMA matrix
    decoded = []
    for row in fw_out:
        thr_fw = int(row[0])
        fw = {i: int(v) for i, v in enumerate(row[1:1+n])}
        tri = [int(v) for v in row[1+n:]]
        sm = [[0]*n for _ in range(n)]; k = 0
        for a in range(n):
            for b in range(a+1, n):
                sm[a][b] = sm[b][a] = tri[k]; k += 1
        decoded.append((thr_fw, fw, sm))

    results = {}
    for floor in FLOORS:
        agree, ident, aris, tfw, tsv, kfw, ksv = [], 0, [], [], [], [], []
        for thr_fw, fw, sm in decoded:
            sym = {(a, b): sm[a][b] for a in range(n) for b in range(a+1, n) if sm[a][b] > 0}
            thr_sv = adaptive_gap_thr(sym, floor)
            sv = server_flood(n, sm, thr_sv)
            tfw.append(thr_fw); tsv.append(thr_sv)
            kfw.append(len(set(fw.values()))); ksv.append(len(set(sv.values())))
            same = tot = 0
            for a in range(n):
                for b in range(a+1, n):
                    tot += 1
                    if (fw[a] == fw[b]) == (sv[a] == sv[b]): same += 1
            agree.append(same/tot)
            if same == tot: ident += 1
            aris.append(ari(fw, sv))
        results[floor] = {"pair_agreement": round(st.mean(agree), 4),
                          "identical_pct": round(100*ident/len(decoded), 1),
                          "ari": round(st.mean(aris), 4),
                          "mean_k_firmware": round(st.mean(kfw), 2),
                          "mean_k_server": round(st.mean(ksv), 2),
                          "mean_thr_firmware": round(st.mean(tfw), 1),
                          "mean_thr_server": round(st.mean(tsv), 1),
                          "fw_below_200_pct": round(100*sum(1 for x in tfw if x < 200)/len(tfw), 1)}

    a, m, b = results[220], results[200], results[0]
    print(f"{'metric':36} {'floor 220':>10} {'floor 200':>10} {'floor 0':>10}")
    print("-"*70)
    for k, lbl in [("pair_agreement","co-membership pair agreement"),
                   ("identical_pct","identical partitions (%)"),
                   ("ari","mean ARI(firmware, server)"),
                   ("mean_k_firmware","mean clusters, firmware"),
                   ("mean_k_server","mean clusters, server"),
                   ("mean_thr_firmware","mean threshold, firmware"),
                   ("mean_thr_server","mean threshold, server")]:
        print(f"{lbl:36} {a[k]:>10} {m[k]:>10} {b[k]:>10}")
    print(f"\n{'firmware frames picking below 200':36} {a['fw_below_200_pct']}%")
    print("deployed floor is 220 per server/prompt_settings.csv, not the 200 code default")
    json.dump({"input": os.path.basename(CAP), "frames": len(decoded), "slots": n,
               "window_s": WINDOW,
               "note": "both sides driven by the firmware's post-EWMA matrix; the only "
                       "remaining differences are the gap+flood code and the server floor",
               "by_server_floor": {str(k): v for k, v in results.items()}},
              open(os.path.join(OUT, "cluster_parity_host.json"), "w"), indent=1)
    print(f"\nsaved {os.path.relpath(OUT, REPO)}/cluster_parity_host.json")

if __name__ == "__main__":
    main()
