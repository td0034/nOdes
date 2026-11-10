# The 22 July 2026 deployment recording

`capture-20260722-135552.jsonl.gz` is the server's recording of one ordinary session with
the fleet: 46.7 minutes, 55,902 frames, about 21 orbs in play. It is the input to the
supplementary section "The 22 July deployment recording" of the article and to the figure
`data/calibration-2026/figs/F1_topology_churn.png`.

## What is in it

One JSON object per server frame, with these fields only:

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
and nothing that identifies a person. It was written by `tools/orb_capture.py` at about 20
frames per second.

## What it cannot be used for

The recording kept these numbers and not the neighbour lists the orbs reported. The
clustering therefore cannot be computed again from it with a different parameter, and no
position of any orb was measured. The server's motion fast-path was switched off
(`GLOBAL,fast_path_enable,0` in `server/prompt_settings.csv`), so the clustering took no
input from the accelerometers. The article
presents it only as a system recording of a carried fleet. The server has recorded the raw
neighbour lists since 23 July 2026, and every other capture in this repository has them.

## Reproducing the numbers

```bash
python3 tools/reproduce_paper.py --only per-orb-delivery    # the correlation and its bootstrap interval
python3 tools/reproduce_paper.py --only article-figures     # the figure
```
