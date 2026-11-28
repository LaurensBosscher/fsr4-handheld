#!/usr/bin/env python3
"""compare.py LABEL=results-raw.txt ...: median upscaler ms per handheld target, one column per DLL per run."""
import collections
import statistics
import sys

ORDER = [f"{s} {m}" for s in ("1280x800", "1920x1080", "1920x1200") for m in ("B", "P", "UP")]

cols, data = [], collections.defaultdict(list)
for arg in sys.argv[1:]:
    label, path = arg.split("=", 1)
    for line in open(path, encoding="utf-8", errors="replace"):
        f = line.rstrip("\n").split("|")
        if f[0] != "R" or len(f) < 9:
            continue
        col = f"{f[1]}@{label}"
        if col not in cols:
            cols.append(col)
        data[(f[3], col)].append(float(f[7]))   # per-run median

print("| target | " + " | ".join(cols) + " |")
print("|---|" + "---:|" * len(cols))
for t in ORDER:
    row = []
    for c in cols:
        v = data.get((t, c))
        row.append(f"{statistics.median(v):.3f} (n{len(v)})" if v else "-")
    print(f"| {t} | " + " | ".join(row) + " |")
