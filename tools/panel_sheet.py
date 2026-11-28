#!/usr/bin/env python3
"""panel_sheet.py <kit folder> <out.png> [scene] [filter]: one crop of the panel (1920x1200) for the main configurations of a
`--panel 1920x1200 --panel-targets --save-pictures` run, side by side at 2x: 800p outputs scaled to the panel first the way
gamescope does (bilinear by default; lanczos for a sharper scaler). The crop is the most detailed 256x160 region of the
panel's native frame; every tile shows the same region. Needs numpy, scipy, Pillow (the repo's tools venv).
"""
import os
import sys

from PIL import Image, ImageDraw

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "kit"))
import score  # noqa: E402  (crop_box, find, luma)

TILES = (
    ("native 1200p (truth)", "1920x1200 B", "native"),
    ("1200p P, HLX DLSS 1:4", "1920x1200 P", "hlxd"),
    ("1200p UP, HLX DLSS fast", "1920x1200 UP", "hlxd"),
    ("1200p UP, FSR 4 Lite lt15", "1920x1200 UP", "lite-lossy"),
    ("800p B, HLX DLSS -> panel", "1280x800 B", "hlxd"),
    ("800p P, HLX DLSS -> panel", "1280x800 P", "hlxd"),
    ("800p native -> panel", "1280x800 native", "native"),
)
FILTERS = {"bilinear": Image.BILINEAR, "lanczos": Image.LANCZOS}


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    kit, out = sys.argv[1], sys.argv[2]
    scene = sys.argv[3] if len(sys.argv) > 3 else "moving"
    filt = FILTERS[sys.argv[4] if len(sys.argv) > 4 else "bilinear"]
    pics = os.path.join(kit, "pictures")
    truth = score.find(score.find(pics, "1920x1200_B"), f"native-{scene}.png")
    box = score.crop_box(score.luma(truth))
    w, h = (box[2] - box[0]) * 2, (box[3] - box[1]) * 2
    tiles = []
    for label, target, slot in TILES:
        p = score.find(score.find(pics, score.safe(target)), f"{slot}-{scene}.png")
        if not os.path.exists(p):
            continue
        im = Image.open(p).convert("RGB")
        if im.size != (1920, 1200):
            im = im.resize((1920, 1200), filt)
        tiles.append((label, im.crop(box).resize((w, h), Image.NEAREST)))
    sheet = Image.new("RGB", (len(tiles) * (w + 6), h + 22), (32, 32, 32))
    d = ImageDraw.Draw(sheet)
    for i, (label, tile) in enumerate(tiles):
        sheet.paste(tile, (i * (w + 6), 22))
        d.text((i * (w + 6) + 4, 4), label, fill=(240, 240, 240))
    sheet.save(out, optimize=True)
    print("wrote", out, len(tiles), "tiles")


if __name__ == "__main__":
    main()
