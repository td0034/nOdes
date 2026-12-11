# Captures, measured positions, results and figures of the article

Everything the article's numbers and figures are computed from is in this directory, in
`network_testing/captures/` and in `data/deployment-20260722/`. The top-level README maps
each figure and table to its script and input. `python3 tools/reproduce_paper.py --list`
prints the same map from the code.

Large captures are gzip-compressed. The scripts read `.gz` files directly.

One file is an incomplete gzip stream: `E6_runs/raw/e6_20260908-122436_e2_concurrent.jsonl.gz`.
The capture was interrupted on 8 September 2026, so the file has no gzip end marker, and
`gzip -t` and `zcat` report an unexpected end of file after printing its contents. The
original is the same. Every record before the end is complete (737,333 lines), and
`tools/e6_handover.py`, `tools/make_paper_figs.py` and `tools/cluster_parity_host.py` read
them all and print a note. The file is kept as it was recorded, so that its checksum is that
of the original. Beside it, `complete_e6_20260908-122436_e2_concurrent.jsonl.gz` holds the
same 737,333 complete lines (2,393 s) as a properly closed gzip file, without the 272 bytes
of the unfinished last line. No script reads this copy; reading it gives the same records
and the same results.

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

The first four rows hold the eight group captures of Section 6 and Figure 7. Each `topk_*.jsonl.meta.json`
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
  the floor set for that part of the sweep and `thr_eff` the threshold the server used.
- `e7_*`: an `e7_header` line with the anchor positions and the measured position of each
  free orb, then one `snap` line per sample with the matrix of pair strengths.
- `E6_runs/raw/e6_*`: the log of the sniffer, an independent ESP-NOW receiver. One line per
  broadcast heard: the sending orb, its neighbour list and the time.

## Other captures

| Directory | What | Used in |
|---|---|---|
| `E6_runs/` | sniffer logs with the server stopped and resumed, office (8 September) and arena (25 September); `e6_marks_*.json` hold the stop and resume times | Section 3.2, Figure 3, S6 |
| `E1_runs/raw/E2_20260908-*.jsonl.gz` with `E6_runs/raw/e6_20260908-122436_e2_concurrent.jsonl.gz` | server capture and sniffer log of the same minutes, office spiral | agreement between the firmware's clustering and the server's, Section 5.4 and S6 |
| `E7_runs/raw/e7_20260825-*`, `E7_runs/walks/` | office session of 25 August, firmware 3.23: seven orbs at measured positions, and one orb carried round three anchors | S7 |
| `network_testing/captures/net_agg_*`, `net_orb_*`, `rate_knee_*` | frames sent and missed, for the fleet and for each orb, under three send-rate policies | Section 5.3, Figure 5, S5 |
| `data/deployment-20260722/` | the recording of the 22 July session, and the list of intervals between label changes on that day | the per-orb table of S5 reads it; the fast-path check |
| `ROTATION_runs/` | the heading test of 24 September 2026: two orbs on firmware 3.24, 0.5 m apart on a floor, one turned in steps of 45°, 20 s at each heading; `raw/` holds the samples and each `ROT_*_summary.json` the median at each heading and the spread (`spread_units`, `spread_db`). Runs `135314` and `141310` are the two full turns, `142039` two set placements and `143007` the same pair at 1 m. Recorded with `tools/rotation_test.py`. The free-text note of each run is as recorded, except that the place is given as "indoor floor" | Section 6, the table of constraints |

Captures in `E1_runs/raw/`, `E7_runs/raw/` and `E6_runs/raw/` that the article does not use
are included because the analysis scripts read whole directories.

## Results

| File | Written by | Holds |
|---|---|---|
| `METRIC_DATUM/datum.json` | `tools/metric_datum.py` | every score against the reference clustering: Section 6 and Figure 7 |
| `METRIC_DATUM/fit_ci.json` | `tools/metric_datum_fit_ci.py` | 95 % intervals for the break distance and the two slopes of the fit of strength against distance: Section 6.1 and the table in S3 |
| `METRIC_DATUM/compare.json` | `tools/metric_datum_compare.py` | the ten standard methods on the eight group captures |
| `METRIC_DATUM/method_table.json` | `tools/method_table.py` | every fixed threshold, and k-means |
| `METRIC_DATUM/t0_offsets.json` | `tools/t0_orb_offsets.py` | the per-orb calibration |
| `METRIC_DATUM/sim.json`, `sim_k22.json`, `sim_k100.json` | `tools/orb_sim.py`, `orb_sim_k22.py`, `orb_sim_k100.py` | the simulator runs (first submission only) |
| `METRIC_DATUM/sim_gain.json` | `tools/orb_sim_gain.py` | the simulated tight spiral at gains from 2.55 to 4, and at gain 2.55 with the floor at 187 (first submission only) |
| `E1_runs/cluster_parity_host.json` | `tools/cluster_parity_host.py` | the firmware's clustering routine, compiled for a PC, against the server's on the same input (Section 5.4, S6) |
| `METRIC_DATUM/extra_v5.json` | `tools/paper_v5_numbers.py` | miss rate per orb, Jain index, and the correlation in the 22 July recording |
| `E1_runs/E4_countsweep.json`, `E4_demand_collapse.json` | `tools/e4_plot.py`, `tools/e4_demand_collapse.py` | delivery against fleet size and against round-trip demand |
| `E6_runs/E6_summary.json` | `tools/e6_handover.py analyse` | the handover, per sniffer log |
| `E6_runs/E6_built_groups.json` | `tools/e6_built_groups.py` | the handover scored against the groups as built (Section 3.2, Figure 3B, S6) |
| `E7_runs/E7_summary.json`, `E7_numbers.json` | `tools/e7_localisation.py analyse`, `tools/e7_numbers.py` | anchored localisation |

Other `.json` and `.png` files in `E1_runs/`, `LINE_runs/` and `figs/` are results and
figures of earlier analyses. The article does not use them. They are kept because earlier
releases of this repository included them.

## Figures

`METRIC_DATUM/figs/` holds Figures 4, 6 and 7 and the figure of S3. `figs/` holds
Figures 2, 3 and 5 and the figure of S7. Other figures in both directories belong to the
first submission. The file name of each is in the
top-level README.
