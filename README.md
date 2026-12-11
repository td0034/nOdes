# nOdes, a human-hybrid swarm

nOdes is a swarm of 27 handheld wireless orbs built for group music-making. Each orb
measures the Wi-Fi signal strength (RSSI) of the orbs around it. The swarm groups nearby
orbs into clusters and shows each cluster to the people holding the orbs as a colour and a
sound. The orbs cannot move themselves. The people who carry them supply the movement.

This repository is a curated release. It holds what is needed to build the hardware, flash
and update the firmware, run the server, run the fleet with no server, and regenerate every
computed figure and table of the article from the captures. It is not a mirror of the
development repository. Study material, ethics documents, drafts and video are left out.

If you use it, please cite the work listed under [Citation](#citation).

---

## Contents

```
client/                     ESP32-S3 firmware (ESP-IDF 5.4)
  main/                       source of firmware 3.23, the fleet firmware
  firmware-3.23/              the 3.23 binary the fleet ran, with checksums
  firmware-3.24/              source and binary of 3.24, the build that does not clip
  firmware-stable/            earlier known-good binaries
server/                     the server: 50 Hz multicast sender, clustering, recording (C++17)
visualiser/                 live proximity graph and cluster visualiser (Python)
sound/                      SuperCollider synthesis and sound sets
tools/                      scoring code, simulator, figure scripts, experiment drivers
  reproduce_paper.py          regenerates every computed figure and table of the article
  requirements.txt            the three Python packages the scripts need, pinned
data/calibration-2026/      captures, measured positions, results and figures of the article
data/deployment-20260722/   the recording of the 22 July 2026 session
network_testing/captures/   delivery measurements behind Figure 5
touchdesigner/              audio-visual bridge scripts
docs/                       setup and session runbooks, firmware history, hardware figures
```

---

## The system in one paragraph

Each orb is an ESP32-S3 in a sealed 70 mm shell with 12 LEDs, an accelerometer, a
loudspeaker, a microphone and a battery. There is no USB access once an orb is built, so
every update is over the air. Each orb broadcasts over ESP-NOW and records the RSSI of the
broadcasts it hears. It converts each RSSI to a one-byte reported strength and keeps a list
of its strongest neighbours. Single-linkage clustering at a threshold chosen on every frame turns
those lists into clusters. The same clustering procedure runs in two regimes. In the
centralised regime a Linux server sends a frame 50 times a second through an access point,
each orb replies with its neighbour list, and the server clusters, drives light and sound,
and records every reply. In the decentralised regime there is no server and no access
point: each orb clusters on what it hears and lights itself. The two regimes share one
radio. An orb broadcasts 2 ms after each server frame, and when the server falls silent the
orbs start broadcasting on their own timer after about one second.

Architecture diagram: `docs/hardware/SystemDiagram_nOdes.drawio.pdf`.

---

## Reproducing the article

The article is *nOdes: a human-hybrid swarm for building group experiences with light,
sound and Wi-Fi proximity clustering* (revised for Frontiers in Robotics and AI; release
v1.2.2). The first submission, under the title *nOdes, a human-hybrid swarm: characterising
its proximity clustering from Wi-Fi signal strength against measured positions*, corresponds
to release v1.0.0. Every computed figure, table and number of the revised article can be
regenerated from the files in this repository.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r tools/requirements.txt      # numpy, matplotlib, pillow; Python 3.12
python3 tools/reproduce_paper.py           # about 8 minutes on a desktop PC
```

`tools/reproduce_paper.py` runs the steps below in order from the repository root. Before
each step it checks that every input file exists. It stops with an error if an input is
missing, if a script fails, or if an expected output is not written. No step is skipped
and no figure is drawn with a placeholder. Other options:

```bash
python3 tools/reproduce_paper.py --list            # every step, its script, inputs and outputs
python3 tools/reproduce_paper.py --only scores     # one step
python3 tools/reproduce_paper.py --simulate        # also run the simulator of the first submission (seeded; about 17 minutes)
python3 tools/reproduce_paper.py --compile         # also compile the firmware's clustering routine for
                                                   # this machine and compare it with the server's
```

The simulator belonged to the first submission and is not part of the revised article. Its
steps run only with `--simulate`; its stored results are in
`data/calibration-2026/METRIC_DATUM/sim*.json`. Every result of the revised article is
recomputed from the captures. On a clean clone the recomputed result files are identical to the ones committed
here, apart from the timestamp fields.

### Figure and table map

Paths in the input column are under `data/calibration-2026/` unless a longer path is given.

| Article item | Step | Script | Input | Output |
|---|---|---|---|---|
| Section 6 (every number on the rigs); built groups of the arena spirals used for Fig. 3B | `scores` | `tools/metric_datum.py` | the eight group captures (`E1_runs/raw/topk_17903*.jsonl.gz`, `E1_runs/raw/E2A_20260925-14*.jsonl.gz`); the graduated line (`LINE_runs/raw/*.jsonl.gz`); the anchor rig (`E7_runs/raw/e7_20260925-121453_n10_arena_all13.jsonl.gz`); measured positions (`LINE_runs/placements_*.json`, `E7_runs/placements_arena_20260925-1158.json`, `E7_room_arena.json`); for the link hold varied live on the office spiral, `E1_runs/raw/E3_20260908-124617.jsonl.gz` and `E1_runs/E2_ground_truth.json` | `METRIC_DATUM/datum.json` |
| Intervals for the fit of strength against distance, Section 6.1; table in S3 | `fit-intervals` | `tools/metric_datum_fit_ci.py` | the graduated line and the anchor rig captures and their measured positions, as for `scores` | `METRIC_DATUM/fit_ci.json` |
| Section 6.2 (fixed thresholds); table in S2 | `methods`, `fixed-cuts`, `tables`, `table-s2` | `tools/metric_datum_compare.py`, `tools/method_table.py`, `tools/paper_tables.py`, `tools/s2_table.py` | the eight group captures | `METRIC_DATUM/compare.json`, `METRIC_DATUM/method_table.json`; tables printed |
| Figures 4, 6 and 7; figure in S3 | `rig-figures` | `tools/metric_datum_figs.py` | the captures and positions of `scores`; rig photographs in `photos/` | `METRIC_DATUM/figs/fig_gap_rule.png` (Fig. 4), `fig3_proxy.png` (Fig. 6), `fig4b_window_rigs.png` (Fig. 7), `fig6_continuum.png` (S3) |
| Per-orb calibration, S4 | `per-orb-offsets` | `tools/t0_orb_offsets.py` | the graduated line and anchor rig captures | `METRIC_DATUM/t0_offsets.json` |
| Figure 5; Section 5.3 and S5 | `delivery`, `delivery-demand` | `tools/e4_plot.py`, `tools/e4_demand_collapse.py` | `network_testing/captures/net_agg_*_e4_*.csv.gz`, `network_testing/captures/rate_knee_*.csv` | `E1_runs/E4_countsweep.json`, `E1_runs/E4_demand_collapse.json` |
| The worst orb under each policy, Section 5.3; table in S5 | `per-orb-delivery` | `tools/paper_v5_numbers.py` | `network_testing/captures/net_orb_*_e4_*.csv.gz`; `data/deployment-20260722/capture-20260722-135552.jsonl.gz` | `METRIC_DATUM/extra_v5.json` |
| Handover latency, Section 3.2 and S6 | `handover` | `tools/e6_handover.py analyse` | `E6_runs/raw/e6_2026*.jsonl.gz`, `E6_runs/e6_marks_*.json`; the serial numbers of the anchor orbs in `sound/71surround/speaker_layout.json` | `E6_runs/E6_summary.json` |
| Handover against the groups as built, Section 3.2, Fig. 3B and S6 | `handover-groups` | `tools/e6_built_groups.py` | `E6_runs/raw/e6_2026*.jsonl.gz`; built groups in `E1_runs/E2_ground_truth.json` (office) and `METRIC_DATUM/datum.json` (arena) | `E6_runs/E6_built_groups.json` |
| The firmware's clustering routine against the server's, Section 5.4 and S6 | `parity-host` (with `--compile`; needs a C compiler) | `tools/cluster_parity_host.py`, `tools/fw_cluster_host/fw_cluster.c` | `E6_runs/raw/e6_20260908-122436_e2_concurrent.jsonl.gz` | `E1_runs/cluster_parity_host.json` |
| Anchored localisation, Section 6.3 and S7 | `localisation`, `localisation-numbers` | `tools/e7_localisation.py analyse`, `tools/e7_numbers.py` | `E7_runs/raw/e7_2026*.jsonl.gz`, `E7_runs/walks/walk_20260825-1616_0718a0_prox.csv.gz`, `E7_room.json` | `E7_runs/E7_summary.json`, `E7_runs/E7_numbers.json` |
| Figures 2, 3 and 5; figure in S7 | `article-figures` | `tools/make_paper_figs.py` | the result files above; `E6_runs/raw/e6_20260908-130607_c0_to_c3.jsonl.gz` and `E1_runs/E2_ground_truth.json` (Fig. 3); `figs/photos/e7.jpg` and `figs/graphs/graph_e7.png` (S7) | `figs/architecture.png` (Fig. 2), `E6_raster.png` (Fig. 3), `E4_combined.png` (Fig. 5), `E7_polar.png` (S7); it also redraws figures of the first submission (`E4_fairness.png`, `parity.png`, `F1_topology_churn.png`) |
| The motion fast-path was off for every result | `fast-path-labels`, `fast-path-rest` | `tools/fastpath_check.py` | `data/deployment-20260722/label_change_intervals.csv`; `E7_runs/raw/e7_2026*.jsonl.gz` | printed |
| Simulator of the first submission | `simulate`, `simulate-gain`, `simulate-neighbours`, `simulate-100`, `simulator-figures` (with `--simulate`) | `tools/orb_sim*.py` | the graduated line and anchor rig captures | `METRIC_DATUM/sim*.json`, `METRIC_DATUM/figs/sim*.png` |

Not computed: Figure 1 is a photograph and is not in this repository. Figure 8 is a frame
of the server's display (`data/calibration-2026/figs/scene_threes.png`), rendered by
`tools/render_prompt_scene.py`. Figure 2 is drawn by `fig_architecture` in
`tools/make_paper_figs.py` from no data. Tables 1 to 3 are written by hand from the firmware
and server source and from the results above. The heading test
of S3 has no analysis step: `tools/rotation_test.py` recorded it, and each
`ROTATION_runs/ROT_*_summary.json` holds the median strength at each heading and the spread.

### Which firmware recorded which capture

The eight group captures ran on firmware 3.23, which converts RSSI to reported strength as
`3 * (rssi + 100)` and clips at 255. Two captures of the graduated line and the capture of
the anchor rig ran on firmware 3.24, which uses `2.55 * (rssi + 100)` and does not clip in
practice. `client/firmware-3.24/README.md` lists the captures and gives the checksums.

### Names in the code and names in the article

The code was written before the article's vocabulary was fixed. The scripts and result
files use these names.

| In the code and result files | In the article |
|---|---|
| `closeness`, `strength`, `w` | reported strength, pair strength |
| `clump` | group (a set of orbs built touching) |
| `cut`, `thr`, `thresh` | threshold |
| `datum`, `true_distance` | reference clustering, from measured positions |
| `partition` | clustering |
| `deployed` | server front-end, run offline on the capture |
| `live_labels` | live server |
| `orb_standalone` | orb front-end |
| `no_floor` | the gap rule alone |
| `tree_selector` | tree selector |
| `e1_near_A`, `_B`, `_C` | close pairs, passes A to C |
| `e1_wide_A`, `_B`, `_C` | 3 m square, passes A to C |
| `spiral_tight`, `spiral_wide` | tight spiral, wide spiral |
| `line_full`, `line_contact`, `line_contact_sat` | graduated line (first placement; one end touching; one end touching on firmware 3.23) |
| `e7` | anchor rig |
| `autorate` | adaptive send rate |
| `ad-hoc`, `standalone` | decentralised regime |
| `infrastructure`, `central plane` | centralised regime |
| E1 to E7 | the experiment series: E1 neighbour-list length, E2 and E2A threshold sweeps, E3 link hold and debounce, E4 delivery, E5 coverage, E6 handover, E7 anchored localisation |

### Server settings in force for the captures

The server reads `server/prompt_settings.csv` and reloads it when it changes. These are the
lines that set the parameters of the article's Table 1.

| Line in `server/prompt_settings.csv` | In the article |
|---|---|
| `GLOBAL,rssi_decay_tau,6.0` | link hold, 6 s |
| `GLOBAL,cluster_min_thresh,220` | floor, 220 |
| `GLOBAL,thresh_ema_tau,-1` | threshold smoothing; a negative value selects 0.9 of the previous threshold plus 0.1 of the new |
| `GLOBAL,cluster_switch_ms,400` | debounce, 400 ms |
| `GLOBAL,fast_path_enable,0` | motion fast-path, switched off |
| `GLOBAL,fast_move_g`, `fast_window_ms`, `fast_decay_tau`, `cluster_switch_ms_fast` | the values the fast-path would use if it were switched on |

The motion fast-path shortens the link hold and the debounce of an orb whose accelerometer
shows it moving. The code is in `decay_rssi_matrix` and `update_fleet_activity` in
`server/src/multicast_sender.cpp`. It runs only when `fast_path_enable` is 1. The fast-path
was added on 29 June 2026 and switched off 29 minutes later, because in testing an orb that
was nudged left its own group. By the authors' account, kept in the private development
repository, this line has been 0 in every version of the settings file since 29 June 2026.
That history is not public: the public repository starts on 10 September 2026. Two checks
on the released recordings, described below, support the account independently. Every
capture in the article was made after 29 June 2026, so on this account no result in the
article uses the fast-path. The four values beside it are read by the code but have no effect while
the switch is 0.

The server did not log the settings it ran with, so `tools/fastpath_check.py` tests the
recordings instead. With the fast-path off an orb's label can change at most once in
400 ms; with it on, a moving orb's label can change again after 150 ms. In the server's
per-orb log of 22 July 2026 no orb changed its label twice within less than 400 ms
(`data/deployment-20260722/label_change_intervals.csv`, 2,817 intervals). In seven of the eight
captures of orbs at rest that recorded the accelerometers, the largest deviation from the
baseline is under 0.02 g, against the 0.10 g that triggers the fast-path. The eighth
(`e7_20260925-120841`) has 10 samples over 0.10 g; it was repeated after the anchor mounts
were adjusted and is not used in the article.

### What the article found

- RSSI orders two pairs of orbs by distance reliably only when the shorter distance is
  below 0.56 m and the longer is about three times the shorter.
- On the eight captures of separated groups a correct threshold existed on every frame.
  The errors came from choosing the threshold.
- The live server recovered the built groups on at least 95 % of frames in 7 of the 8
  captures. A fixed threshold of 220 did the same in 7 of 8. No fixed threshold did so in
  all 8. The rule that places the threshold at the biggest jump in the sorted pair strengths
  fails where there is no clear jump: on the tight spiral, with groups about half a metre
  apart. A selector that reads the single-linkage tree, tested offline, did so in 7 of 8
  and failed on a different capture.
- A per-orb calibration of the radios changed individual captures by large amounts, in both
  directions, but did not raise the number of captures served: with the offsets removed, the
  gap rule served 4 of the 8, the server computed offline 5 and the tree selector 7. Clipped
  reports were corrected as if they had not been clipped, so only the window widths of this
  analysis are reliable (supplementary Section S4).
- The deployed threshold corresponds to 0.16 m. The orbs of a group must touch or nearly touch.
  No capture with orbs held in hands has been made, so the results describe groups of orbs
  and do not establish that the system detects groups of people.
- At a fixed 50 Hz with 25 orbs the average orb missed 83 % of the server's frames. With
  the adaptive send rate and 26 orbs the worst orb missed 7 %. The mean miss rate depends
  on the number of orbs multiplied by the send rate.
- When the server stops, the orbs resume clustering on their own in about one second,
  measured with the fleet at rest. On the office rig of 21 orbs in six groups the clustering
  matched the groups as built in 92 % of half-second windows before the stop and 76 %
  after. A fleet at rest with no server sleeps after 30 s.
- Three anchors at known positions do not give position: the mean error was 1.24 m against
  1.41 m for always guessing the centroid of the anchors, on one capture of ten orbs. Within
  arm's reach of an anchor the strongest anchor identifies the station.

---

## Hardware

Per orb (ESP32-S3, dual-core, two I2S peripherals):

| Function | Part | Pins |
|---|---|---|
| LEDs | 12 × APA102 on SPI2 | DATA GPIO18, CLK GPIO8 |
| Motion | LSM6DS on I2C0 | SDA GPIO9, SCL GPIO10, INT1 GPIO21 |
| Battery | INA219 on I2C0 | (shared bus) |
| Speaker/amp | I2S0 | DIN GPIO40, BCLK GPIO41, LRCK GPIO42 |
| Microphone | ICS-43434 on I2S1 | WS GPIO15, SCK GPIO17, SD GPIO16 |
| SD (unused; driver removed) | SPI3 | MOSI GPIO13, MISO GPIO11, SCK GPIO12, CS GPIO14 |

Exploded views of the orb and the charging station are in `docs/hardware/`. The parametric
enclosure design is in `tools/silicone_orb_designer/`. The shell is sealed, which has
consequences for firmware updates (see *Safety-critical invariants*).

Access point: a Ruckus R500 on the 2.4 GHz band (802.11g/n, 20 MHz, automatic channel
selection among channels 1 to 11, minimum rate 24 Mbit/s, beacon interval 100 ms, DTIM 1).
The article's supplementary Section S5 gives the settings as read from the access point on
11 November 2026. They have not been changed since the access point was set up. The channel was not reserved and the channel in use on each capture day
was not logged. Start the server with `--unicast`: it then sends a copy of each frame to
every orb's own address and sends to the multicast address only on every tenth frame, so
that a new orb can join. Every delivery capture of the article was made that way. Above
about ten orbs, also use the adaptive send rate (see *What the article found*).

**Network invariant:** the server must be `10.0.0.8`. The firmware hardcodes it.

---

## Build and flash the firmware

Requires ESP-IDF **v5.4** (not vendored here):

```bash
git clone -b v5.4 --recursive https://github.com/espressif/esp-idf.git
cd esp-idf && ./install.sh esp32s3 && cd ..

cd client
# set your own AP credentials first:
#   #define WIFI_SSID / #define WIFI_PASS in main/hello_world_main.c
source ../esp-idf/export.sh
idf.py build
ls -l build/espidf_orb.bin        # MUST be under 1 MB (see below)
```

**First flash of a new orb** is over USB, before the shell is sealed
(`tools/reflash-orb.sh` targets a CP210x jig). **Every update after that is over the air:**

```bash
cp client/build/espidf_orb.bin server/espidf_orb.bin
cd server && python3 -m http.server 8000     # orbs fetch http://10.0.0.8:8000/espidf_orb.bin
# in the server TUI, send command 0x01 to the target serial
```

`client/firmware-3.23/` holds the binary the fleet ran during the captures, and
`client/firmware-3.24/` holds the source and binary of the build that does not clip. Both
have `SHA256SUMS`. `client/firmware-stable/` holds earlier binaries. All were built with the
authors' access-point credentials compiled in and are provided as a record. Build your own.

### Safety-critical invariants: read before touching firmware

- **Over-the-air update is the only update path and rollback is not enabled.** A bad build
  bricks a sealed orb permanently. Bench-test on two or three orbs first.
- **The binary must stay under 1 MB.** The partition table cannot be changed without
  USB. The SD-card driver was removed to make room; do not reintroduce it.
- **New peripheral initialisation must be triggered by the server, never at boot.** A
  crash loop at boot on a sealed orb is unrecoverable.
- **Do not drive the speaker from a boot-time path or at amplitude above about 16000.**
  Audio generated on the orb browns out the ESP32-S3 on a partly charged battery and drops
  the radio. The acoustic-ranging line of firmware that did this is not in this repository.
- Core 0 runs Wi-Fi and a 5 s task watchdog on the idle task: any long loop on core 0
  must `vTaskDelay(1)` regularly. Never wrap `esp_wifi_sta_get_ap_info()` in
  `ESP_ERROR_CHECK`.
- The firmware's `compute_cluster_ids` follows the server's clustering routine. If you
  change one, change the other. Both must convert RSSI to strength with the same expression.

Full working rules: `docs/ENGINEERING_NOTES.md`. Version history and what is deployed:
`docs/FIRMWARE_HISTORY.md`, `docs/VERSIONS.md`.

---

## Build and run the server

```bash
# deps: cmake, g++ (C++17), ncurses, nlohmann-json, eigen3
cd server && mkdir -p build && cd build && cmake .. && make
./multicast_sender                 # 50 Hz, pinned to an isolated core under SCHED_FIFO
./multicast_sender --autorate      # adaptive send rate (recommended above about 10 orbs)
./multicast_sender --rate 20       # fixed rate
./multicast_sender --unicast --autorate --armin 10   # as launched for the article's adaptive-rate captures:
                                   # a unicast copy to each orb, adaptive rate between 10 and 50 Hz
```

The server exports live state as JSON to `/tmp/orb_data`: the map from slot to serial, the
matrix of pair strengths, the telemetry of each orb, and network statistics. Everything
else reads that file:

```bash
cd visualiser && python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt
python3 proximity_graph.py         # live force-directed proximity graph
python3 cluster_viz.py             # movement-clustering visualiser (MODE_CLUSTER)
```

Sound: `sound/` holds the SuperCollider synths and the conductor; `sound/desktop/`
has the systemd units and PipeWire routing for a Linux workstation (`pw-jack`, 48 kHz/1024).

Running a session end to end (start order, audio debugging, capture verification)
is `docs/SESSION_RUNBOOK.md`. Pre-flight is `tools/session_preflight.sh`.

To repeat a measurement on your own fleet, the experiment drivers are
`tools/e2_threshold_sweep.py`, `e3_stability_sweep.py`, `e4_drive.py`, `e5_coverage.py`,
`e6_run.py`, `e7_place.py`, `e7_verify.py` and `e7_localisation.py`. Record with
`orb_capture.py` and replay with `orb_replay.py`.

---

## Citation

- Didiot-Cook, T., Jones, S. and Hauert, S. *nOdes: a human-hybrid swarm for building group
  experiences with light, sound and Wi-Fi proximity clustering.* Frontiers in Robotics and
  AI, Research Topic on human-swarm interaction (in review).
- *nOdes*, NIME 2026 (the instrument).
- This repository: see `CITATION.cff`. It is archived at Zenodo under the DOI
  [10.5281/zenodo.22795411](https://doi.org/10.5281/zenodo.22795411), which covers every
  release and resolves to the latest. Each release also has a DOI of its own, listed on
  the Zenodo record. The revised article corresponds to release v1.2.2 (v1.2.1 with a script that gives
  intervals for the fit of strength against distance in Section 6.1; no earlier result changed); the first
  submission corresponds to release v1.0.0.
- The Obstruction Manual (`docs/obstruction-manual/`) follows Merendino, Masu & Lepri,
  *The Obstruction Manual*, NIME 2026: it is deliberately incomplete.

---

## What is not here

Study protocols, ethics documents and participant materials; drafts of the article; video
of sessions; the photograph of Figure 1; the acoustic-ranging firmware line; vendor firmware
for the access point; the planning notes of the development repository. The 22 July 2026
recording holds fleet-level numbers only and no orb identity (see
`data/deployment-20260722/README.md`). The server's per-orb log of that session records the
motion of each orb while a person held it and is not released; the list of intervals
between label changes derived from it is. Ask the corresponding author if you have a research
need for anything left out.

---

## Licence

Code: MIT, © University of Bristol (see `LICENSE`). Documentation, figures and captures: CC BY 4.0.
Third-party components keep their own licences (ESP-IDF: Apache-2.0).

## Contact

Tom Didiot-Cook, Department of Engineering Mathematics, University of Bristol.
td0034@bristol.ac.uk.
