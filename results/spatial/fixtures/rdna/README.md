# Ayaneo RDNA2 synthetic fixtures

These are original procedural test images, not game screenshots. They may be redistributed with this repository under [its license](../../../../LICENSE).

- `controlled-00-input.png` through `controlled-11-input.png` contain the exact 1280×800 RGBA8 input pixels retained from the benchmark kit, including opaque alpha. The scene is rendered at one sample per input pixel.
- `controlled-00-reference.png` through `controlled-11-reference.png` are 1920×1200 RGB8 ground truths recreated using the same 16-sample rasterizer as the score runner. Each reference is independently rendered, not a resize of the input. The sequence animates thin slanted wires, a fence, and textured geometry.
- `partial-00-input.png` and `aligned-00-input.png` are the exact 38×34 and 16×16 RGBA8 boundary inputs. These test partial and aligned tiles. Their comparisons use an unoptimized shader as the baseline, not a high-resolution truth frame.

[Manifest](manifest.csv) hashes decoded row-major pixels (not PNG containers). RGBA8/RGB8 mean four/three tightly packed bytes per pixel, top row first, no padding. Use the [benchmark runner](../../../../spatial/rdna_ab.py) for device execution and scoring. Render provenance: [rasterizer](../../../../spatial/aa_experiment.py), [reference sample positions](../../../../spatial/mako_ab.py), [boundary generator](../../../../spatial/rdna_ab.py).

From the repository root, this checks all 26 files and recreates the kit's `.rgba` fixture inputs without needing a graphics driver (requires Pillow):

```sh
python - <<'PY'
from csv import DictReader
from hashlib import sha256
from pathlib import Path
from PIL import Image

root = Path('results/spatial/fixtures/rdna')
out = Path('output/rdna-fixture')
out.mkdir(parents=True, exist_ok=True)
with (root / 'manifest.csv').open(newline='') as stream:
    for row in DictReader(stream):
        filename = row['file']
        with Image.open(root / filename) as image:
            assert image.size == (int(row['width']), int(row['height'])), filename
            assert image.mode == row['pixel_layout'].removesuffix('8'), filename
            pixels = image.tobytes()
        assert sha256(pixels).hexdigest() == row['pixel_sha256'], filename
        if filename.endswith('-input.png'):
            scene, frame, _ = filename.split('-')
            (out / f'{scene}-{int(frame)}.rgba').write_bytes(pixels)
PY
```

To regenerate the frames from code, use `raster(1280, 800, frame, (0.5,))` for the controlled inputs (convert RGB to RGBA with alpha 255), or `raster(1920, 1200, frame, SAMPLES)` with `SAMPLES` imported from `spatial.mako_ab` for the references. For the same raw data already placed next to compiled shaders, use `spatial.rdna_ab prepare` as described in the [research README](../../../../research/spatial/README.md#rerun-the-ayaneo-sweep).

## Archived GPU reconstructions

The [research release](https://github.com/LaurensBosscher/fsr4-handheld/releases/tag/spatial-research-2026-12-02) contains `rdna2-synthetic-gpu-outputs.tar.gz` and its SHA-256 checksum. It contains 108 exact 680M reconstructions from the controlled confirmation run (12 frames × 9 open variants), all 24 aligned/partial boundary outputs, and the matching per-launch timings. Gameplay, LS1 reconstructions, and vendor binaries are not included.

Verify the download with `sha256sum -c rdna2-synthetic-gpu-outputs.tar.gz.sha256`, then extract it into a fresh directory. From the research checkout, `python -m spatial.rdna_ab score ARCHIVE_DIR/confirm --images` or `python -m spatial.rdna_ab score ARCHIVE_DIR/boundaries --images` regenerates per-frame and summary CSVs without a GPU. Compare with the respective open rows of [confirmation frames](../../ayaneo-rdna/confirm-frames.csv) or all rows of [boundary frames](../../ayaneo-rdna/boundaries.csv).
