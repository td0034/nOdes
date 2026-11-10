# Captures, measured positions, results and figures of the article

Everything the article's numbers and figures are computed from is in this directory, in
`network_testing/captures/` and in `data/deployment-20260722/`. The top-level README maps
each figure and table to its script and input. `python3 tools/reproduce_paper.py --list`
prints the same map from the code.

Large captures are gzip-compressed. The scripts read `.gz` files directly.

## The captures of 25 September 2026 (arena, 6 m by 6 m)

| Rig in the article | Capture | Orbs | Firmware |
|---|---|---|---|
| Close pairs, passes A, B, C | `E1_runs/raw/topk_1790345279`, `_1790345522`, `_1790345736` `.jsonl.gz` | 18 | 3.23 |
| 3 m square, passes A, B, C | `E1_runs/raw/topk_1790346052`, `_1790346245`, `_1790346429` `.jsonl.gz` | 18 | 3.23 |
| Tight spiral | `E1_runs/raw/E2A_20260925-142641.jsonl.gz` | 21 | 3.23 |
| Wide spiral | `E1_runs/raw/E2A_20260925-141002.jsonl.gz` | 21 | 3.23 |
| Graduated line | `LINE_runs/raw/LINE_20260925-104404.jsonl.gz` | 21 | 3.24 |
| Graduated line, one end touching | `LINE_runs/raw/LINE_20260925-111106.jsonl.gz` | 21 | 3.24 |
| Graduated line, one end touching | `LINE_runs/raw/LINE23_20260925-154238.jsonl.gz` | 21 | 3.23 |
| Anchor rig | `E7_runs/raw/e7_20260925-121453_n10_arena_all13.jsonl.gz` | 13 | 3.24 |

The first eight rows are the eight group captures of Table 3. Each `topk_*.jsonl.meta.json`
describes its capture.

Measured positions:

- Groups (close pairs, 3 m square, spirals): the centre of each group was measured with a
  tape. The orbs of a group touch. The geometry is in `tools/metric_datum_rigs.py`.
- Graduated line: one measured position per orb, in `LINE_runs/placements_*.json`.
- Anchor rig: one measured position per orb, in `E7_room_arena.json` and
  `E7_runs/placements_arena_20260925-1158.json`.
- Photographs of the six rigs: `photos/`.

## Record formats

- `topk_*.jsonl.gz`: one line per server frame. `s2s` maps slot to serial. `orbs` holds, for
  each orb, its ten strongest neighbours with their reported strengths, and the cluster the
  live server assigned.
- `E2A_*`, `LINE*_*`, `E2_*`, `E3_*`: a `meta` line, then one `frame` line per sample. `rp`
  is the neighbour list of each orb, `cluster` the live server's cluster for each orb, `thr`
  the floor set for that part of the sweep and `thr_eff` the cut the server used.
- `e7_*`: an `e7_header` line with the anchor positions and the measured position of each
  free orb, then one `snap` line per sample with the matrix of pair strengths.
- `E6_runs/raw/e6_*`: the log of the sniffer, an independent ESP-NOW receiver. One line per
  broadcast heard: the sending orb, its neighbour list and the time.

## Other captures

| Directory | What | Used in |
|---|---|---|
| `E6_runs/` | sniffer logs with the server stopped and resumed, office (8 September) and arena (25 September); `e6_marks_*.json` hold the stop and resume times | Section 4.7, Figure 9, S7 |
| `E1_runs/raw/E2_20260908-*.jsonl.gz` with `E6_runs/raw/e6_20260908-122436_e2_concurrent.jsonl.gz` | server capture and sniffer log of the same minutes, office spiral | agreement between the firmware's clustering and the server's, S7 |
| `E7_runs/raw/e7_20260825-*`, `E7_runs/walks/` | office session of 25 August, firmware 3.23: seven orbs at measured positions, and one orb carried round three anchors | S8 |
| `network_testing/captures/net_agg_*`, `net_orb_*`, `rate_knee_*` | frames sent and missed, for the fleet and for each orb, under three send-rate policies | Section 4.8, Figure 10, S6 |
| `data/deployment-20260722/` | the recording of the 22 July session | S9 |

Captures in `E1_runs/raw/`, `E7_runs/raw/` and `E6_runs/raw/` that the article does not use
are included because the analysis scripts read whole directories.

## Results

| File | Written by | Holds |
|---|---|---|
| `METRIC_DATUM/datum.json` | `tools/metric_datum.py` | every score against the reference clustering: Table 3 and Sections 4.1 to 4.5 |
| `METRIC_DATUM/compare.json` | `tools/metric_datum_compare.py` | the ten standard methods on the eight group captures |
| `METRIC_DATUM/method_table.json` | `tools/method_table.py` | every fixed cut, and k-means |
| `METRIC_DATUM/t0_offsets.json` | `tools/t0_orb_offsets.py` | the per-orb calibration |
| `METRIC_DATUM/sim.json`, `sim_k22.json`, `sim_k100.json` | `tools/orb_sim.py`, `orb_sim_k22.py`, `orb_sim_k100.py` | the simulator runs |
| `METRIC_DATUM/extra_v5.json` | `tools/paper_v5_numbers.py` | miss rate per orb, Jain index, and the correlation in the 22 July recording |
| `E1_runs/E4_countsweep.json`, `E4_demand_collapse.json` | `tools/e4_plot.py`, `tools/e4_demand_collapse.py` | delivery against fleet size and against round-trip demand |
| `E6_runs/E6_summary.json` | `tools/e6_handover.py analyse` | the handover, per sniffer log |
| `E7_runs/E7_summary.json`, `E7_numbers.json` | `tools/e7_localisation.py analyse`, `tools/e7_numbers.py` | anchored localisation |

Other `.json` and `.png` files in `E1_runs/`, `LINE_runs/` and `figs/` are results and
figures of earlier analyses. The article does not use them. They are kept because earlier
releases of this repository included them.

## Figures

`METRIC_DATUM/figs/` holds Figures 4 to 8 and the figures of S3 and S5. `figs/` holds
Figures 2, 3, 9 and 10 and the figures of S7, S8 and S9. The file name of each is in the
top-level README.
