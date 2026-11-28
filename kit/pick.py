#!/usr/bin/env python3
"""pick.py: fill fsr4_hybrid.ini's routes from a kit run.

  ./pick.py results-raw.txt fsr4_hybrid.ini [--write] [--margin DB] [--min-db DB]

For each target (output size class x preset) the backend with the lowest mean upscaler time over the still and moving
scenes, among those whose picture is good enough: its distance from full FSR 4 (the kit's reference DLL, 0-amd-fsr4), the
worse of still and moving, is at most --margin dB (default 4) below AMD Lite's own distance (lite-exact) at that target.
Without lite-exact in the run, --min-db (default 40) is the floor; without picture lines in the run, speed alone decides.
With --write, the [routes] lines and "default" are replaced.

Raw lines used:
  R|<name>|<version>|<output> <tag>|<render>|<still|moving>|<mean>|<median>|...
  P|<name>|<version>|<output> <tag>|<still|moving>|<reference>|<dB, -1 = identical on screen>|<share>|<largest>
"""
import re
import sys

TARGETS = {              # the kit's --handheld sizes: output -> class
    (1920, 1200): "1200",
    (1920, 1080): "1080",
    (1280, 800): "800",
}
MODES = ("B", "P", "UP")
ALIASES = {"0-amd-fsr4": "full-exact"}   # kit slot name -> backend name (full FSR 4 runs as the kit's picture reference)
LITE = "lite-exact"                       # AMD Lite's picture: the baseline for "good enough"
IDENTICAL_DB = 99.0


def target_of(size):
    m = re.fullmatch(r"(\d+)x(\d+)(?: ([A-Z]+))?", size)
    if not m:
        return None
    out = (int(m.group(1)), int(m.group(2)))
    tag = m.group(3) or "B"              # the kit's untagged size is Balanced
    if out not in TARGETS or tag not in MODES:
        return None
    return TARGETS[out] + "-" + tag


def parse(path):
    times, pics = {}, {}
    for line in open(path, encoding="utf-8", errors="replace"):
        f = line.rstrip("\n").split("|")
        if f[0] == "R" and len(f) >= 9:
            name, target, scene, mean = f[1], target_of(f[3]), f[5], f[6]
        elif f[0] == "P" and len(f) >= 9:
            name, target, scene, mean = f[1], target_of(f[3]), f[4], f[6]
        else:
            continue
        name = ALIASES.get(name, name)
        if name == "hybrid" or target is None or scene not in ("still", "moving"):
            continue
        try:
            v = float(mean)
        except ValueError:
            continue
        if f[0] == "R":
            times.setdefault((target, name), []).append(v)
        else:                            # the worse scene counts
            db = IDENTICAL_DB if v < 0 else v
            pics[(target, name)] = min(db, pics.get((target, name), IDENTICAL_DB))
    return times, pics


def floors(times, pics, margin, min_db):
    targets = {t for t, _ in times}
    if not pics:
        return {t: None for t in targets}
    return {t: (pics[(t, LITE)] - margin if (t, LITE) in pics else min_db) for t in targets}


def picks(times, pics, floor):
    best, dropped = {}, {}
    for (target, name), values in times.items():
        mean = sum(values) / len(values)
        db = pics.get((target, name), IDENTICAL_DB if name == "full-exact" else None)
        if floor[target] is not None and (db is None or db < floor[target]):
            dropped.setdefault(target, []).append("%s %.2f ms (%s)" % (name, mean, "no picture line" if db is None else "%.1f dB" % db))
            continue
        if target not in best or mean < best[target][0]:
            best[target] = (mean, name, len(values), db)
    return best, dropped


def write_ini(path, best):
    lines = open(path, encoding="utf-8").read().splitlines()
    out, replaced = [], False
    counts = {}
    for _, name, _, _ in best.values():
        counts[name] = counts.get(name, 0) + 1
    for line in lines:
        key = line.split("=")[0].strip()
        if key in best and key[0].isdigit():
            out.append("%-6s = %s" % (key, best[key][1]))
            replaced = True
        elif key == "default" and counts:   # the backend that wins the most targets
            out.append("default = %s" % max(counts, key=counts.get))
        else:
            out.append(line)
    if not replaced:
        print("no route line was replaced: is this the right ini?", file=sys.stderr)
    open(path, "w", encoding="utf-8").write("\n".join(out) + "\n")


def option(flag, default):
    if flag in sys.argv:
        return float(sys.argv[sys.argv.index(flag) + 1])
    return default


def main():
    if len(sys.argv) < 3 or sys.argv[1].startswith("-"):
        print(__doc__, file=sys.stderr)
        return 2
    times, pics = parse(sys.argv[1])
    if not times:
        print("no handheld result lines in %s (run the kit with --handheld)" % sys.argv[1], file=sys.stderr)
        return 1
    margin, min_db = option("--margin", 4.0), option("--min-db", 40.0)
    floor = floors(times, pics, margin, min_db)
    if not pics:
        print("no picture lines (P|...) in the run: picking on speed alone\n")
    best, dropped = picks(times, pics, floor)

    print("%-8s %8s  %-12s %8s %8s" % ("target", "ms", "backend", "dB", "floor"))
    order = [c + "-" + m for c in ("800", "1080", "1200") for m in MODES]
    for target in order:
        if target not in best:
            if target in floor:
                print("%-8s %8s  %-12s (nothing above the floor: %s)" % (target, "-", "-", "; ".join(dropped.get(target, []))))
            continue
        ms, name, n, db = best[target]
        print("%-8s %8.3f  %-12s %8s %8s%s" % (target, ms, name, "-" if db is None else ("same" if db >= IDENTICAL_DB else "%.1f" % db),
                                              "-" if floor[target] is None else "%.1f" % floor[target], "" if n >= 2 else "  (one scene only)"))
        if target in dropped:
            print("%-8s %8s  below the floor: %s" % ("", "", "; ".join(dropped[target])))

    # the router cannot change the output size; the game can: 1280x800 output, scaled to the screen by gamescope
    lines = []
    for big in ("1080", "1200"):
        for m in MODES:
            a, b = best.get(big + "-" + m), best.get("800-" + m)
            if a and b:
                lines.append("  %s-%-2s %.3f ms (%s)  vs  800-%-2s %.3f ms (%s): %.3f ms less per frame" % (big, m, a[0], a[1], m, b[0], b[1], a[0] - b[0]))
    if lines:
        print("\nGame at 1280x800 output, gamescope scaling to the screen (not a route: a game setting):")
        print("\n".join(lines))

    if "--write" in sys.argv:
        write_ini(sys.argv[2], best)
        print("\nwrote the routes into %s" % sys.argv[2])
    return 0


if __name__ == "__main__":
    sys.exit(main())
