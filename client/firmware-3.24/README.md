# Firmware 3.24: the build that does not clip

This directory holds firmware 3.24 as the source file that differs from 3.23 and as the
binary the orbs ran. It is here because three captures of the article were recorded with it.
It is not a release for deployment. The fleet runs 3.23 (`client/firmware-3.23/`).

## What differs from 3.23

One thing: how an RSSI measurement becomes the one-byte reported strength.

| Firmware | Reported strength | Clips at |
|---|---|---|
| 3.23 | `3 * (rssi + 100)`, clipped to 0..255 | -15 dBm |
| 3.24 | `2.55 * (rssi + 100)`, clipped to 0..255 | 0 dBm, which no orb reaches |

`hello_world_main.c` here is `client/main/hello_world_main.c` at the commit 3.24 was built
from (30 June 2026), with the access-point password replaced by `CHANGE_ME`. To build it,
copy it over `client/main/hello_world_main.c` and follow the build steps in the top-level
README. Compare the two with `diff client/main/hello_world_main.c client/firmware-3.24/hello_world_main.c`.

## Which captures ran on it

| Capture | File under `data/calibration-2026/` |
|---|---|
| Graduated line, first placement | `LINE_runs/raw/LINE_20260925-104404.jsonl.gz` |
| Graduated line, one end touching | `LINE_runs/raw/LINE_20260925-111106.jsonl.gz` |
| Anchor rig, 13 orbs | `E7_runs/raw/e7_20260925-121453_n10_arena_all13.jsonl.gz` |

The graduated line with one end touching was captured a second time on 3.23
(`LINE_runs/raw/LINE23_20260925-154238.jsonl.gz`). The eight group captures of the article
all ran on 3.23.

## Files

| File | SHA-256 |
|---|---|
| `espidf_orb_3.24_desat_c0b0858.bin` | `68747258389372f91c0c98a3417c90667bb7ad8424dbec548069f467dc594390` |
| `bootloader_3.24_c0b0858.bin` | `c51862a89b12dcbebdef7328175ffc6c8928c0142b60a309c9db3426d5ea8563` |

The binary was built with the authors' access-point credentials compiled in. It is the
image the orbs ran and is provided as a record. Build your own from the source.

## A note on the mapping in the 3.23 source

From 11 August to 21 October 2026 the 3.23 source in the development repository carried the
3.24 expression on one line, in the routine that fills the matrix the orb clusters on when
there is no server. No orb was built from that state: the 3.23 binary in
`client/firmware-3.23/` predates it. The line was corrected, and the source in
`client/main/` now uses `3 * (rssi + 100)` in both places.
