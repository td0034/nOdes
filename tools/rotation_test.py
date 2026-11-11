#!/usr/bin/env python3
"""rotation_test.py — how much does an orb's heading change the reported link strength?

Two orbs on the floor at a fixed distance, both with a heading mark on the shell. One orb
stays put; the other is turned through a set of headings. For each heading the script
samples the server's proximity matrix (/tmp/orb_data) for --secs seconds and keeps the
link in BOTH directions (what A reports about B, and what B reports about A), plus each
orb's own RSSI to the access point, which is a second, independent read of the pattern.

    python3 tools/rotation_test.py --a 07188c --b 006db4 --rotating b --dist-cm 50
    python3 tools/rotation_test.py --headings 0,90,180,270 --secs 10     # quick version
    python3 tools/rotation_test.py --auto                                # the two online 3.2x orbs

Press Enter when the rotating orb is set to the heading the prompt names; the capture for
that heading then runs unattended. Raw samples go to
data/calibration-2026/ROTATION_runs/raw/ROT_<ts>.jsonl.gz and the summary table to
ROTATION_runs/ROT_<ts>_summary.json. The last line printed is the spread of the medians
across headings, in strength units and in dB (3.24 mapping: 2.55 units per dB).
"""
import argparse, gzip, json, os, statistics, sys, time

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORB = "/tmp/orb_data"
OUT = os.path.join(REPO, "data", "calibration-2026", "ROTATION_runs")
UNITS_PER_DB = {"3.24": 255 / 100, "3.23": 3.0}


def read():
    try:
        return json.load(open(ORB))
    except (OSError, ValueError):
        return None


def online(d):
    out = {}
    for slot, ser in (d.get("slot_to_serial") or {}).items():
        o = d.get(ser) or {}
        out[ser] = {"slot": str(slot), "fw": str(o.get("firmware")), "rssi_ap": o.get("rssi"),
                    "batt": o.get("batt_v"), "charging": o.get("charging")}
    return out


def link(d, ser, sb):
    """strength that orb `ser` itself reports about slot sb (its own top-N list), or None.
    The server's proximity_matrix is symmetrised, so it cannot show a directional difference."""
    for e in (d.get(ser) or {}).get("rssi_proximity") or []:
        if str(e.get("slot")) == str(sb):
            v = e.get("str")
            return v if isinstance(v, (int, float)) else None
    return None


def sym(d, sa, sb):
    try:
        v = d["proximity_matrix"][sa][sb]
    except (KeyError, TypeError):
        return None
    return v if isinstance(v, (int, float)) else None


def pct(xs, p):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(p * (len(xs) - 1))))] if xs else None


def summarise(samples):
    """samples: list of dicts with keys ab, ba, rssi_a, rssi_b (None allowed)."""
    def col(k):
        return [s[k] for s in samples if s.get(k) is not None]
    out = {"n": len(samples)}
    for k in ("ab", "ba", "sym", "rssi_a", "rssi_b"):
        xs = col(k)
        out[k] = {"n": len(xs), "median": statistics.median(xs) if xs else None,
                  "p10": pct(xs, 0.1), "p90": pct(xs, 0.9),
                  "clip255": sum(1 for x in xs if x >= 255) if k in ("ab", "ba", "sym") else None}
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--a", help="fixed orb serial")
    ap.add_argument("--b", help="rotating orb serial")
    ap.add_argument("--auto", action="store_true", help="use the two online orbs on a 3.2x build")
    ap.add_argument("--rotating", choices=("a", "b"), default="b", help="which orb is turned (label only)")
    ap.add_argument("--headings", default="0,45,90,135,180,225,270,315",
                    help="comma-separated headings in degrees, in the order you will set them")
    ap.add_argument("--secs", type=float, default=20.0, help="capture seconds per heading")
    ap.add_argument("--settle", type=float, default=3.0, help="seconds to wait after Enter before sampling")
    ap.add_argument("--dt", type=float, default=0.1, help="seconds between samples")
    ap.add_argument("--dist-cm", type=float, default=50.0)
    ap.add_argument("--note", default="")
    ap.add_argument("--outdir", default=OUT)
    ap.add_argument("--no-prompt", action="store_true", help="do not wait for Enter (simulation / dry run)")
    ap.add_argument("--resume", metavar="RAW", help="append these headings to an existing raw file and "
                    "rebuild its summary from every heading captured so far")
    a = ap.parse_args()

    d = read()
    if d is None:
        sys.exit(f"no {ORB}: is the server running?")
    on = online(d)
    if a.auto:
        cands = [s for s, i in on.items() if i["fw"] in UNITS_PER_DB]
        if len(cands) != 2:
            sys.exit(f"--auto needs exactly two online orbs on 3.23/3.24, found {cands}")
        a.a, a.b = sorted(cands)
    if not (a.a and a.b):
        sys.exit(f"give --a and --b (online now: {on})")
    for s in (a.a, a.b):
        if s not in on:
            sys.exit(f"{s} is not online (online now: {list(on)})")
    fw_a, fw_b = on[a.a]["fw"], on[a.b]["fw"]
    if fw_a != fw_b:
        print(f"WARNING: mixed mapping, {a.a} on {fw_a} and {a.b} on {fw_b}; strengths are not on one scale",
              file=sys.stderr)
    upd = UNITS_PER_DB.get(fw_b) or UNITS_PER_DB.get(fw_a) or 255 / 100
    headings = [float(h) for h in a.headings.split(",")]

    os.makedirs(os.path.join(a.outdir, "raw"), exist_ok=True)
    ts = time.strftime("%Y%m%d-%H%M%S")
    raw_path = os.path.join(a.outdir, "raw", f"ROT_{ts}.jsonl.gz")
    prior = []
    if a.resume:
        raw_path = a.resume
        for line in gzip.open(raw_path, "rt"):
            rec = json.loads(line)
            if rec.get("type") == "meta":
                meta_prev = rec
            else:
                prior.append(rec)
        ts = os.path.basename(raw_path)[4:-9]
    sum_path = os.path.join(a.outdir, f"ROT_{ts}_summary.json")
    meta = {"type": "meta", "t": time.time(), "a": a.a, "b": a.b, "rotating": a.rotating,
            "fw": {a.a: fw_a, a.b: fw_b}, "dist_cm": a.dist_cm, "headings": headings,
            "secs": a.secs, "dt": a.dt, "note": a.note,
            "batt": {a.a: on[a.a]["batt"], a.b: on[a.b]["batt"]}}
    rot = a.b if a.rotating == "b" else a.a
    print(f"fixed {a.a if rot == a.b else a.b} ({fw_a if rot == a.b else fw_b}), rotating {rot}, "
          f"{a.dist_cm:.0f} cm apart, {len(headings)} headings x {a.secs:.0f} s")
    print(f"raw -> {raw_path}")

    results = []
    with gzip.open(raw_path, "at" if a.resume else "wt") as f:
        if a.resume:
            meta = meta_prev
            for h in sorted({r["heading"] for r in prior}):
                results.append({"heading": h, "misses": 0, **summarise([r for r in prior if r["heading"] == h])})
            print(f"resuming: {len(prior)} samples over headings {[r['heading'] for r in results]} already captured")
        else:
            f.write(json.dumps(meta) + "\n")
        for h in headings:
            if not a.no_prompt:
                try:
                    input(f"\nset {rot} to {h:g} deg, then press Enter ")
                except (EOFError, KeyboardInterrupt):
                    print("\nstopped"); break
            time.sleep(a.settle)
            samples, misses = [], 0
            t_end = time.time() + a.secs
            while time.time() < t_end:
                d = read()
                if d is None:
                    misses += 1; time.sleep(a.dt); continue
                on = online(d)
                if a.a not in on or a.b not in on:
                    misses += 1; time.sleep(a.dt); continue
                sa, sb = on[a.a]["slot"], on[a.b]["slot"]
                s = {"t": time.time(), "heading": h, "ab": link(d, a.a, sb), "ba": link(d, a.b, sa),
                     "sym": sym(d, sa, sb), "rssi_a": on[a.a]["rssi_ap"], "rssi_b": on[a.b]["rssi_ap"]}
                samples.append(s)
                f.write(json.dumps(s) + "\n")
                time.sleep(a.dt)
            r = {"heading": h, "misses": misses, **summarise(samples)}
            results = [x for x in results if x["heading"] != h] + [r]
            results.sort(key=lambda x: x["heading"])
            ab, ba = r["ab"], r["ba"]
            print(f"  {h:6.1f} deg  n={r['n']:3d}  A->B {fmt(ab)}   B->A {fmt(ba)}   sym {fmt(r['sym'])}   "
                  f"AP rssi A {fmt(r['rssi_a'], 0)} B {fmt(r['rssi_b'], 0)}"
                  + (f"   ({misses} misses)" if misses else "")
                  + ("   CLIPPING" if (ab["clip255"] or ba["clip255"]) else ""))

    if not results:
        sys.exit(1)
    meds = {k: [r[k]["median"] for r in results if r[k]["median"] is not None] for k in ("ab", "ba", "sym", "rssi_a", "rssi_b")}
    spread = {k: (max(v) - min(v) if v else None) for k, v in meds.items()}
    summary = {"meta": meta, "results": results, "spread_units": spread,
               "spread_db": {k: (v / upd if (v is not None and k in ("ab", "ba", "sym")) else v) for k, v in spread.items()},
               "units_per_db": upd}
    json.dump(summary, open(sum_path, "w"), indent=1)
    print(f"\nsummary -> {sum_path}")
    print("spread of medians across headings:")
    for k, lab in (("ab", "A->B strength"), ("ba", "B->A strength"), ("sym", "server symmetric")):
        if spread[k] is not None:
            print(f"  {lab}: {spread[k]:.0f} units = {spread[k] / upd:.1f} dB")
    for k, lab in (("rssi_a", "A's RSSI to AP"), ("rssi_b", "B's RSSI to AP")):
        if spread[k] is not None:
            print(f"  {lab}: {spread[k]:.0f} dB")
    print(f"(3.24 line: 1 dB is roughly 3 % of range at these distances; a rotating orb that does not\n"
          f" move should show its own AP-RSSI spread while the fixed orb's stays flat)")


def fmt(c, nd=0):
    if not c or c["median"] is None:
        return "  --  "
    return f"{c['median']:{5}.{nd}f} [{c['p10']:.{nd}f}..{c['p90']:.{nd}f}]"


if __name__ == "__main__":
    main()
