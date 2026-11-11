# The 22 July 2026 deployment recording

`capture-20260722-135552.jsonl.gz` is the server's recording of one ordinary session with
the fleet: 46.7 minutes, 55,902 rows, about 21 orbs in play. It is the input to the
supplementary section "The 22 July deployment recording" of the article and to the figure
`data/calibration-2026/figs/F1_topology_churn.png`.

## What is in it

One JSON object per row, 20 rows per second, with these fields only:

| Field | Meaning |
|---|---|
| `t`, `wall`, `frame_num` | seconds since the start, Unix time, server frame counter |
| `mode`, `prompt` | the server mode and the prompt shown, if any |
| `num_orbs`, `num_clusters` | orbs in play and clusters reported by the server |
| `shake`, `spin` | mean accelerometer and gyroscope magnitude over the orbs in play |
| `shake_peak` | the largest accelerometer magnitude among the orbs, without the orb's identity |
| `activity` | the motion measure used in the article: a weighted sum of `shake` and `spin`, each scaled to 0..1 |
| `prox` | mean pair strength over all reported pairs, scaled to 0..1 |
| `compliance_mean` | mean compliance with the prompt |
| `miss_ratio` | the server's running ratio of missed replies |

Every field describes the whole fleet. The file holds no orb identity, no audio, no video
and nothing that identifies a person. It was written by `tools/orb_capture.py`, which reads the
server's latest frame 20 times per second. The server sent 14.5 frames per second on
average during the session, so about a third of the rows repeat the `frame_num` of the
row before.

## What it cannot be used for

The recording kept these numbers and not the neighbour lists the orbs reported. The
clustering therefore cannot be computed again from it with a different parameter, and no
position of any orb was measured. The server's motion fast-path was switched off
(`GLOBAL,fast_path_enable,0` in `server/prompt_settings.csv`), so the clustering took no
input from the accelerometers. The article
presents it only as a system recording of a carried fleet. The server has recorded the raw
neighbour lists since 23 July 2026, and every other capture in this repository has them.

## The list of intervals between label changes

`label_change_intervals.csv` holds 2,817 rows with two columns:

| Column | Meaning |
|---|---|
| `interval_s` | the time between two successive changes of one orb's cluster label, in seconds |
| `orb_in_motion` | 1 if that orb's accelerometer had deviated more than 0.10 g from its baseline within the 1.2 s before the second change, otherwise 0 |

It was derived from the server's per-orb log of the same day (125 minutes at 10 samples per
second for 24 orbs, with each orb's label and accelerometer reading) by
`tools/fastpath_check.py labels ... --write`. The per-orb log records the motion of each
orb while a person held it and is not released. The list has no orb identity, no time of
day and no accelerometer reading.

The article uses the list for one check, that the server's motion fast-path was not acting
on that day. With the fast-path off an orb's label can change at most once in 400 ms. With
it on, a moving orb's label can change again after 150 ms. The shortest interval in the
list is 0.4 s.

## Reproducing the numbers

```bash
python3 tools/reproduce_paper.py --only per-orb-delivery    # the correlation and its bootstrap interval
python3 tools/reproduce_paper.py --only article-figures     # the figure
python3 tools/reproduce_paper.py --only fast-path-labels    # the summary of the interval list
```
