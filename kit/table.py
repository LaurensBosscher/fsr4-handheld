#!/usr/bin/env python3
"""table.py results-raw.txt [slot ...]: per handheld target, each slot's median upscaler time (ms) and picture distance (dB).

Distances: P lines (against the kit's 0-amd-fsr4 slot) and, when the kit wrote them, G lines (against the scene rendered
natively at the output size); the worse of the still and moving scenes. Slots default to every slot in the file, in file
order. HLX DLSS runs that fell back to its placeholder (the network files missing: under 1 ms, picture under 25 dB) are left
out, so a kit started before its HLX DLSS DLL was in place still gives a usable table.
"""
import collections
import statistics
import sys

ORDER = [f"{s} {m}" for s in ("1280x800", "1920x1080", "1920x1200") for m in ("B", "P", "UP")]


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    times = collections.defaultdict(list)
    dist = {"P": {}, "G": {}}
    slots = []
    for line in open(sys.argv[1], encoding="utf-8", errors="replace"):
        f = line.rstrip("\n").split("|")
        if f[0] == "R" and len(f) > 11:
            try:
                ms = float(f[7])
            except ValueError:
                continue
            if f[2] == "HLX DLSS" and ms < 1.0:
                continue
            times[(f[3], f[1])].append(ms)
            if f[1] not in slots:
                slots.append(f[1])
        elif f[0] in dist and len(f) > (8 if f[0] == "P" else 7):
            try:
                db = float(f[6] if f[0] == "P" else f[5])
            except ValueError:
                continue
            db = 99.0 if db < 0 else db
            if f[2] == "HLX DLSS" and db < 25:
                continue
            key = (f[3], f[1])
            dist[f[0]][key] = min(db, dist[f[0]].get(key, 99.0))
    slots = sys.argv[2:] or slots
    has_g = bool(dist["G"])
    print("ms (median of runs) / dB vs full FSR 4" + (" / dB vs native" if has_g else "") + " (worse scene; 99 = identical)")
    print("| target | " + " | ".join(slots) + " |")
    print("|---|" + "---:|" * len(slots))
    for t in ORDER:
        cells = []
        for s in slots:
            v = times.get((t, s))
            cell = f"{statistics.median(v):.2f}" if v else "-"
            for k in ("P",) + (("G",) if has_g else ()):
                d = dist[k].get((t, s))
                cell += f" / {d:.1f}" if d is not None else " / -"
            cells.append(cell)
        print(f"| {t} | " + " | ".join(cells) + " |")


if __name__ == "__main__":
    main()
