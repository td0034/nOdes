#!/usr/bin/env python3
"""metric_datum_rigs.py -- the rigs: where each orb was (metres) and which capture saw it.

Position quality differs by rig and the difference is carried in `positions`:
  'taped per orb'   every orb's own coordinate was taped and its identity checked by shake
                    (the graduated line, the E7 anchor rig)
  'taped per group' group centres were taped and the groups built as rings of touching orbs;
                    which orb sat in which group is read from the capture itself (the live
                    partition, identical on >95 % of frames and matching the built sizes), and
                    an orb's place inside its ring is not recorded (E1 rigs, spirals)
"""
import json, os
from metric_datum_lib import D, clump_rig, spiral_centres, _frames_rp, _frames_topk, _frames_e7

E1_NEAR = [['0062e4', '00661c', '00662c', '006944', '036054', '07189c'], ['006604', '006624', '035eec', '036038', '0718a4'],
           ['0065d0', '006db4', '036018', '036030'], ['07188c', '0718a0', '0718c8']]
E1_WIDE = [['0062e4', '00661c', '00662c', '006944', '036054', '07189c'], ['0065d0', '006db4', '036018', '036030', '0718c8'],
           ['006604', '006624', '036038', '0718a4'], ['035eec', '07188c', '0718a0']]
SPIRAL = [['0062e4', '00661c', '00662c', '006944', '036054', '07189c'], ['00666c', '036028', '036034', '07188c', '0718a0'],
          ['0065d0', '006db4', '036018', '036030'], ['006624', '036038', '0718a4'], ['006604', '035eec'], ['0718c8']]


def _clump(groups, centres):
    pos, intended = {}, {}
    for gi, pts in clump_rig(centres):
        for s, xy in zip(sorted(groups[gi]), pts):
            pos[s] = xy; intended[s] = gi
    return pos, intended


def _line(placements):
    pl = json.load(open(os.path.join(D, "LINE_runs", placements)))["orbs"]
    return {s: (v["pos_m"], 0.0) for s, v in pl.items()}, None


def _e7():
    room = json.load(open(os.path.join(D, "E7_room_arena.json")))
    pl = json.load(open(os.path.join(D, "E7_runs", "placements_arena_20260925-1158.json")))
    pos = {s: tuple(room["grid"]["points"][p]) for s, p in pl.items()}
    for a in room["anchors"]: pos[a["serial"]] = tuple(a["xy"])
    return pos, None


def rigs():
    R = []
    def add(key, label, short, geom, cap, loader, g, positions, family, note=""):
        pos, intended = geom
        R.append(dict(key=key, label=label, short=short, pos=pos, intended=intended, cap=os.path.join(D, cap), loader=loader,
                      g=g, positions=positions, family=family, note=note))
    add("line_full", "Graduated line, 0.15 to 0.77 m gaps", "Line", _line("placements_20260925-1040.json"),
        "LINE_runs/raw/LINE_20260925-104404.jsonl.gz", _frames_rp, 2.55, "taped per orb", "continuum")
    add("line_contact", "Graduated line with contact end, 0.07 to 0.60 m gaps", "Line + contact", _line("placements_contact_20260925-1106.json"),
        "LINE_runs/raw/LINE_20260925-111106.jsonl.gz", _frames_rp, 2.55, "taped per orb", "continuum")
    add("line_contact_sat", "Contact line, saturating firmware", "Line + contact (sat)", _line("placements_sat_contact_20260925-1538.json"),
        "LINE_runs/raw/LINE23_20260925-154238.jsonl.gz", _frames_rp, 3.0, "taped per orb", "continuum")
    add("e7", "Anchor rig, 13 orbs spread over 4 m", "Anchor rig", _e7(),
        "E7_runs/raw/e7_20260925-121453_n10_arena_all13.jsonl.gz", _frames_e7, 2.55, "taped per orb", "continuum")
    near = _clump(E1_NEAR, {6: (0.0, 0), 5: (0.5, 0), 4: (2.5, 0), 3: (3.0, 0)})
    wide = _clump(E1_WIDE, {6: (0, 3.0), 5: (3.0, 3.0), 3: (0, 0), 4: (3.0, 0)})
    for p, ts in zip("ABC", ("1790345279", "1790345522", "1790345736")):
        add(f"e1_near_{p}", f"Four clumps in two close pairs, pass {p}", f"Close pairs {p}", near,
            f"E1_runs/raw/topk_{ts}.jsonl", _frames_topk, 3.0, "taped per group", "clumps")
    for p, ts in zip("ABC", ("1790346052", "1790346245", "1790346429")):
        add(f"e1_wide_{p}", f"Four clumps on a 3 m square, pass {p}", f"3 m square {p}", wide,
            f"E1_runs/raw/topk_{ts}.jsonl", _frames_topk, 3.0, "taped per group", "clumps")
    add("spiral_tight", "Six clumps, 0.60 m ring (edge gaps 46 to 56 cm)", "Tight spiral", _clump(SPIRAL, spiral_centres(0.60)),
        "E1_runs/raw/E2A_20260925-142641.jsonl.gz", _frames_rp, 3.0, "taped per group", "clumps")
    add("spiral_wide", "Six clumps, 0.95 m ring (edge gaps 81 to 98 cm)", "Wide spiral", _clump(SPIRAL, spiral_centres(0.95)),
        "E1_runs/raw/E2A_20260925-141002.jsonl.gz", _frames_rp, 3.0, "taped per group", "clumps")
    return R
