#!/usr/bin/env python3
"""reproduce_paper.py -- regenerate every computed figure, table and number of the article
from the released captures, in order, and stop on the first step that cannot run.

    python3 tools/reproduce_paper.py              # all steps; simulator figures drawn from the stored results
    python3 tools/reproduce_paper.py --simulate   # also rerun the simulations (seeded; about 17 minutes in all)
    python3 tools/reproduce_paper.py --compile    # also compile the firmware's clustering routine for this
                                                  # machine and compare it with the server's (needs a C compiler)
    python3 tools/reproduce_paper.py --list       # print the map of steps, inputs and outputs, run nothing
    python3 tools/reproduce_paper.py --only tables

Run from the repository root. A step fails, and the run stops with a non-zero exit code, if an
input file is missing, if the script returns an error, or if an output file is not written.
No step skips. Article Figure 1 is a photograph and Figure 8 a frame of the server's display; neither is computed.
The simulator is not part of the revised article; its steps run only with --simulate.
"""
import glob, os, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from metric_datum_lib import D

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.normpath(D)
NET = os.path.join(REPO, "network_testing", "captures")
DEPLOY = os.path.join(REPO, "data/deployment-20260722/capture-20260722-135552.jsonl")
FIGS = os.path.join(DATA, "figs")
MD = os.path.join(DATA, "METRIC_DATUM")
T = os.path.join(REPO, "tools")

RIGS = ["E1_runs/raw/topk_1790345279.jsonl", "E1_runs/raw/topk_1790345522.jsonl", "E1_runs/raw/topk_1790345736.jsonl",
        "E1_runs/raw/topk_1790346052.jsonl", "E1_runs/raw/topk_1790346245.jsonl", "E1_runs/raw/topk_1790346429.jsonl",
        "E1_runs/raw/E2A_20260925-142641.jsonl.gz", "E1_runs/raw/E2A_20260925-141002.jsonl.gz",
        "LINE_runs/raw/LINE_20260925-104404.jsonl.gz", "LINE_runs/raw/LINE_20260925-111106.jsonl.gz",
        "LINE_runs/raw/LINE23_20260925-154238.jsonl.gz", "E7_runs/raw/e7_20260925-121453_n10_arena_all13.jsonl.gz",
        "E7_runs/placements_arena_20260925-1158.json", "E7_room_arena.json", "LINE_runs/placements_*.json"]
E4_AGG = [f"{NET}/net_agg_*_e4_autorate.csv", f"{NET}/net_agg_*_e4_fixed50.csv", f"{NET}/net_agg_*_e4_fixed20.csv"]
E4_ORB = [f"{NET}/net_orb_1782915562_e4_fixed50.csv", f"{NET}/net_orb_1789562372_e4_fixed20.csv",
          f"{NET}/net_orb_1782914460_e4_autorate.csv", f"{NET}/net_orb_1782914870_e4_autorate.csv"]
PY = lambda code: ["-c", f"import sys; sys.path.insert(0, {T!r}); {code}"]

LAYOUT = os.path.join(REPO, "sound", "71surround", "speaker_layout.json")   # serial numbers of the anchor orbs
INTERVALS = os.path.join(REPO, "data/deployment-20260722/label_change_intervals.csv")

# (id, what it gives the article, arguments after the interpreter, inputs, outputs, option that enables it)
# Inputs and outputs are relative to the data directory unless absolute. An input may be a glob.
# A step whose last field is False always runs; otherwise it runs only when that option is given.
STEPS = [
    ("scores", "Section 6: every number on the rigs (windows, thresholds, frames correct); built groups for Fig. 3B",
     [f"{T}/metric_datum.py"], RIGS + ["E1_runs/raw/E3_20260908-124617.jsonl.gz", "E1_runs/E2_ground_truth.json"],
     ["METRIC_DATUM/datum.json"], False),
    ("fit-intervals", "Section 6.1 and supplementary S3: intervals for the two-slope fit of strength against distance",
     [f"{T}/metric_datum_fit_ci.py"], RIGS[8:], ["METRIC_DATUM/fit_ci.json"], False),
    ("methods", "Supplementary S2: ten standard methods",
     [f"{T}/metric_datum_compare.py"], RIGS[:8], ["METRIC_DATUM/compare.json"], False),
    ("fixed-cuts", "Supplementary S2 and Section 6.2: every fixed threshold, and k-means",
     [f"{T}/method_table.py"], RIGS[:8], ["METRIC_DATUM/method_table.json"], False),
    ("tables", "The rig results, printed",
     [f"{T}/paper_tables.py"], ["METRIC_DATUM/datum.json", "METRIC_DATUM/compare.json", "METRIC_DATUM/method_table.json"], [], False),
    ("table-s2", "Supplementary table S2, printed as LaTeX",
     [f"{T}/s2_table.py"], ["METRIC_DATUM/datum.json", "METRIC_DATUM/compare.json", "METRIC_DATUM/method_table.json"], [], False),
    ("rig-figures", "Figures 4, 6 and 7 and the figure of supplementary S3",
     [f"{T}/metric_datum_figs.py"], RIGS + ["photos/*.jpeg"],
     [f"METRIC_DATUM/figs/{f}.png" for f in ("fig_gap_rule", "fig3_proxy", "fig4b_window_rigs", "fig6_continuum")], False),
    ("per-orb-offsets", "Supplementary S4: per-orb calibration",
     [f"{T}/t0_orb_offsets.py"], RIGS, ["METRIC_DATUM/t0_offsets.json"], False),
    ("simulate", "Simulator runs (first release; not in the revised article)",
     [f"{T}/orb_sim.py"], RIGS, ["METRIC_DATUM/sim.json"], "--simulate"),
    ("simulate-gain", "Simulator: the tight spiral at gains from 2.55 to 4 (first release; not in the revised article)",
     [f"{T}/orb_sim_gain.py"], ["METRIC_DATUM/datum.json"], ["METRIC_DATUM/sim_gain.json"], "--simulate"),
    ("simulate-neighbours", "Simulator: 22 orbs, number of neighbours reported (first release)",
     [f"{T}/orb_sim_k22.py", "--rerun"], [], ["METRIC_DATUM/sim_k22.json"], "--simulate"),
    ("simulate-100", "Simulator: 100 orbs (first release)",
     [f"{T}/orb_sim_k100.py", "--rerun", "--frames", "300", "--seeds", "3"], [], ["METRIC_DATUM/sim_k100.json"], "--simulate"),
    ("simulator-figures", "Simulator figures (first release; not in the revised article)",
     PY("import orb_sim_report, orb_sim_k100; orb_sim_report.fig_calibration(); orb_sim_k100.main()"),
     ["METRIC_DATUM/sim.json", "METRIC_DATUM/sim_k100.json"],
     ["METRIC_DATUM/figs/sim1_calibration.png", "METRIC_DATUM/figs/sim6_k100.png"], "--simulate"),
    ("delivery", "Section 5.3 and supplementary S5: miss rate against the number of orbs",
     [f"{T}/e4_plot.py", "autorate", "fixed50", "fixed20"], E4_AGG, ["E1_runs/E4_countsweep.json"], False),
    ("delivery-demand", "Section 5.3 and supplementary S5: count sweeps and rate sweeps on one demand axis",
     [f"{T}/e4_demand_collapse.py"], E4_AGG + [f"{NET}/net_agg_*_e4_fixed50_sep.csv", f"{NET}/rate_knee_fleet21.csv", f"{NET}/rate_knee_fleet8_p1.csv"],
     ["E1_runs/E4_demand_collapse.json"], False),
    ("per-orb-delivery", "Section 5.3 (the worst orb under each policy) and the table of supplementary S5",
     [f"{T}/paper_v5_numbers.py"], E4_ORB + [DEPLOY], ["METRIC_DATUM/extra_v5.json"], False),
    ("handover", "Section 3.2 and supplementary S6: when the orbs start broadcasting on their own",
     [f"{T}/e6_handover.py", "analyse"], ["E6_runs/raw/e6_2026*.jsonl.gz", LAYOUT], ["E6_runs/E6_summary.json"], False),
    ("handover-groups", "Section 3.2, Fig. 3B and supplementary S6: the handover scored against the groups as built",
     [f"{T}/e6_built_groups.py"], ["E6_runs/raw/e6_2026*.jsonl.gz", "E1_runs/E2_ground_truth.json", "METRIC_DATUM/datum.json", LAYOUT],
     ["E6_runs/E6_built_groups.json"], False),
    ("parity-host", "Section 5.4 and supplementary S6: the firmware's clustering routine, compiled for this machine, against the server's",
     [f"{T}/cluster_parity_host.py"], ["E6_runs/raw/e6_20260908-122436_e2_concurrent.jsonl.gz", f"{T}/fw_cluster_host/fw_cluster.c"],
     ["E1_runs/cluster_parity_host.json"], "--compile"),
    ("localisation", "Section 6.3 and supplementary S7: weighted-centroid localisation against three anchors",
     [f"{T}/e7_localisation.py", "analyse"], ["E7_runs/raw/e7_2026*.jsonl.gz", "E7_room.json"],
     ["E7_runs/E7_summary.json"], False),
    ("localisation-numbers", "Supplementary S7: every number of the section",
     [f"{T}/e7_numbers.py"],
     ["E7_runs/E7_summary.json", "E7_runs/raw/e7_20260925-121453_n10_arena_all13.jsonl.gz",
      "E7_runs/raw/e7_20260825-160320_triangle_r1.jsonl.gz", "E7_runs/walks/walk_20260825-1616_0718a0_prox.csv.gz"],
     ["E7_runs/E7_numbers.json"], False),
    ("article-figures", "Figures 2, 3 and 5; the figure of supplementary S7",
     [f"{T}/make_paper_figs.py"],
     ["E1_runs/E4_countsweep.json", "E1_runs/E4_demand_collapse.json", "E6_runs/raw/e6_20260908-130607_c0_to_c3.jsonl.gz",
      "E6_runs/e6_marks_c0_to_c3_*.json", "E1_runs/E2_ground_truth.json", "E1_runs/raw/E2_20260908-122228.jsonl.gz",
      "E1_runs/raw/E2_20260908-123956.jsonl.gz", "E6_runs/raw/e6_20260908-122436_e2_concurrent.jsonl.gz",
      "E7_runs/E7_summary.json", "E7_room.json", DEPLOY, LAYOUT] + E4_ORB,
     [f"{FIGS}/{f}.png" for f in ("architecture", "E6_raster", "E4_combined", "E4_fairness", "parity", "E7_polar", "F1_topology_churn")], False),
    ("fast-path-labels", "The motion fast-path was off: no label changed twice within less than 400 ms on 22 July 2026",
     [f"{T}/fastpath_check.py", "intervals", INTERVALS], [INTERVALS], [], False),
    ("fast-path-rest", "The motion fast-path was off: orbs at rest stay below its accelerometer trigger",
     [f"{T}/fastpath_check.py", "rest", os.path.join(DATA, "E7_runs", "raw")], ["E7_runs/raw/e7_2026*.jsonl.gz"], [], False),
]


def full(p): return p if os.path.isabs(p) else os.path.join(DATA, p)
def found(p): return glob.glob(full(p)) or glob.glob(full(p) + ".gz")
def rel(p): return os.path.relpath(full(p), REPO)


def main():
    args = sys.argv[1:]
    only = args[args.index("--only") + 1] if "--only" in args else None
    steps = [s for s in STEPS if (only is None or s[0] == only) and (not s[5] or s[5] in args or only == s[0])]
    if only and not steps: sys.exit(f"no step called {only}; steps are: " + ", ".join(s[0] for s in STEPS))
    if "--list" in args:
        for sid, what, cmd, ins, outs, opt in STEPS:
            script = os.path.relpath(cmd[0], REPO) if cmd[0] != "-c" else "tools/orb_sim_report.py, tools/orb_sim_k100.py"
            print(f"\n[{sid}] {what}{f'   (only with {opt})' if opt else ''}\n  script : {script} {' '.join(cmd[1:]) if cmd[0] != '-c' else ''}")
            for p in ins: print(f"  input  : {rel(p)}")
            for p in outs: print(f"  output : {rel(p)}")
        return 0
    os.chdir(REPO); t_all = time.time()
    for sid, what, cmd, ins, outs, opt in steps:
        print(f"\n=== [{sid}] {what}", flush=True)
        missing = [rel(p) for p in ins if not found(p)]
        if missing: sys.exit(f"FAILED [{sid}]: missing input(s):\n  " + "\n  ".join(missing))
        t0 = time.time()
        r = subprocess.run([sys.executable] + cmd)
        if r.returncode: sys.exit(f"FAILED [{sid}]: the script returned {r.returncode}")
        stale = [rel(p) for p in outs if not os.path.exists(full(p)) or os.path.getmtime(full(p)) < t0 - 1]
        if stale: sys.exit(f"FAILED [{sid}]: output(s) not written:\n  " + "\n  ".join(stale))
        print(f"--- [{sid}] done in {time.time() - t0:.0f} s; wrote {len(outs)} file(s)", flush=True)
    print(f"\nAll {len(steps)} steps ran in {time.time() - t_all:.0f} s. No step was skipped.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
