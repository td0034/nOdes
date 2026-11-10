#!/usr/bin/env python3
"""line_place.py — assign orbs to positions along the graduated line by shaking them.

The line is 21 orbs on one tape, centre-to-centre gaps growing by a fixed ratio.
Default: 21 orbs, first gap 0.15 m, ratio 1.09, which spans 7.67 m (the 6 x 6 m arena
diagonal is 8.49 m). Print the table first, tape the centres, then run the assignment:

    python3 tools/line_place.py --table
    python3 tools/line_place.py -o "data/calibration-2026/LINE_runs/placements_$(date +%Y%m%d-%H%M).json" --expect-fw 3.24

For each position in turn: put the orb down, pick it up, shake it, put it back. The orb
identifies itself by moving (tools/e7_place.py logic), so nothing can be misattributed.
Output: {serial: {"index": i, "pos_m": x}} plus the gap table, consumed by line_ruler.py.
"""
import argparse, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from e7_place import wait_for_shake


def positions(n, g0, ratio):
    pos = [0.0]
    for i in range(n - 1):
        pos.append(pos[-1] + g0 * ratio ** i)
    return pos


def table(pos):
    print(f"{'orb':>3} {'gap before (cm)':>16} {'position (cm)':>14}")
    for i, p in enumerate(pos):
        gap = "" if i == 0 else f"{(pos[i] - pos[i-1]) * 100:.0f}"
        print(f"{i+1:>3} {gap:>16} {p*100:>14.0f}")
    print(f"total {pos[-1]:.2f} m")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=21)
    ap.add_argument("--g0", type=float, default=0.15, help="first gap, metres, centre to centre")
    ap.add_argument("--ratio", type=float, default=1.09, help="each gap is this times the previous")
    ap.add_argument("--positions-cm", help="explicit comma-separated centre positions in cm (overrides n/g0/ratio)")
    ap.add_argument("--table", action="store_true", help="print the spacing table and exit")
    ap.add_argument("-o", "--out")
    ap.add_argument("--thresh", type=float, default=60.0, help="gyro sum dps to count as a shake")
    ap.add_argument("--margin", type=float, default=3.0, help="times the next-most-active orb")
    ap.add_argument("--expect-fw", default="3.24")
    a = ap.parse_args()

    pos = ([float(x) / 100 for x in a.positions_cm.split(",")] if a.positions_cm
           else positions(a.n, a.g0, a.ratio))
    table(pos)
    if a.table:
        return
    if not a.out:
        sys.exit("need -o output file")
    print("\nFor each position: place the orb, then pick it up and shake it.\n")
    placements, assigned = {}, set()
    for i, x in enumerate(pos):
        print(f"  orb {i+1:>2} at {x*100:>4.0f} cm: shake it ...", end="", flush=True)
        try:
            ser, fw, v = wait_for_shake(assigned, a.thresh, a.margin)
        except KeyboardInterrupt:
            print("\naborted"); break
        placements[ser] = {"index": i + 1, "pos_m": round(x, 4), "firmware": fw}
        assigned.add(ser)
        warn = f"   *** FIRMWARE {fw}, expected {a.expect_fw} ***" if fw and fw != a.expect_fw else ""
        print(f" {ser}  (gyro {v:.0f}){warn}")
        time.sleep(0.5)
    if placements:
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        json.dump({"placed": time.strftime("%Y-%m-%d %H:%M"), "g0_m": a.g0, "ratio": a.ratio,
                   "positions_m": [round(p, 4) for p in pos], "orbs": placements},
                  open(a.out, "w"), indent=1)
        print(f"\n{len(placements)} placements -> {a.out}")


if __name__ == "__main__":
    main()
