# Spatial experiment datasets

This page records where every spatial-upscaling input came from, how it was
prepared, which rows were used for fitting and which were held out, and what can
be redistributed. It covers the 40-screenshot study, the phase-table fits, the
three evaluation clips, the deterministic synthetic scenes, and the OpenArena
captures.

Nothing in this directory mirrors third-party gameplay art or video. The TSV
manifests carry citations, byte counts and SHA-256 digests so a local copy can be
identified; they do not grant redistribution rights.

## Manifests and helper

| File | Contents |
|---|---|
| [`data/screenshots.tsv`](data/screenshots.tsv) | 40 Steam store screenshots: title, filename, app ID, store index, content note, dimensions, bytes, SHA-256, source URL |
| [`data/clips.tsv`](data/clips.tsv) | Seven local clips: identity, bytes, SHA-256, geometry, frame rate, duration, local form, source, rights, use windows |
| [`../../spatial/datasets.py`](../../spatial/datasets.py) | Fetch and verify the screenshot set; verify local clips |

```sh
# Download the 40 screenshots into the benchmark cache and check every digest.
python spatial/datasets.py fetch screenshots

# Check an existing cache without downloading.
python spatial/datasets.py verify screenshots

# Check the local clips named by data/clips.tsv.
python spatial/datasets.py verify clips
```

The helper defaults to `.cache/ls1/screenshots/public`; `--dest` changes the
screenshot root and `--root` changes the clip root. Clip downloads are not
automated because two sources are private or over 1 GB.

## 40 held-out screenshots

Five titles, eight distinct promotional screenshots each. All 40 were used only
for evaluation. They were not part of any phase-table fit or RCAS-strength
calibration.

| Title | App ID | Source pixels | Reference | Input | Lexical file order |
|---|---:|---|---|---|---|
| Borderlands GOTY Enhanced | 729040 | 3840×2160 | 1920×1080 | 1280×720 | 0, 1, 12, 13, 2, 5, 7, 8 |
| Cloudpunk | 746850 | 1920×1080 | 1920×1080 | 1280×720 | 0–7 |
| Cyberpunk 2077 | 1091500 | 1920×1080 | 1920×1080 | 1280×720 | 00–07 |
| Deus Ex: HR – Director's Cut | 238010 | 1280×720 | 1278×720 | 852×480 | 00–07 |
| Mafia III: Definitive Edition | 360430 | 1920×1080 | 1920×1080 | 1280×720 | 00–07 |

The store indices are recorded per file in the manifest. They are the positions
in `appdetails[appid].data.screenshots`; Borderlands uses the 4K assets directly,
while the other titles use the 1920×1080 or 1280×720 `path_full` assets.

### Exact preprocessing

For every file, in lexical filename order:

1. Decode RGB. Borderlands 3840×2160 is reduced to 1920×1080 with Pillow
   `Image.Resampling.BOX`. This is the only title that needs the 4K reduction.
2. Crop to a multiple of three: `w = width//3*3`, `h = height//3*3`, anchored at
   the top left. This changes only Deus Ex, from 1280×720 to 1278×720 (two
   columns dropped on the right).
3. Build the input with exact 3:2 area reduction, in float32, twice: rows then
   columns as in `spatial.score_frames.reduce_axis`, followed by
   `np.rint(...).astype(np.uint8)`; the wrapper is
   [`spatial.fused.reduced`](../../spatial/fused.py). No gamma conversion, no
   sharpening and no resampling filter beyond the exact box overlap.
4. Keep the cropped RGB as the reference. The input is not resized back.
5. Score inside a border band `sy = h//12`, `sx = w//12`:
   `sample = output[sy:-sy, sx:-sx]` against `center = reference[sy:-sy, sx:-sx]`.
   This gives 1600×900 at 1920×1080 and 1066×600 at 1278×720. The band is
   excluded for HUD, logos and watermarks. `EdgeMeasure` additionally trims
   eight pixels from its own luma gradients.

`rgb_rmse` is `sqrt(mean((sample-center)^2))` in 8-bit code values.
`edge_contrast_ratio` is the mean reference-selected gradient magnitude divided
by the mean reference gradient; `edge_gradient_rmse` is the RMSE over the same
90th-percentile edge mask. Both use [`spatial.sharpen_ab.EdgeMeasure`](../../spatial/sharpen_ab.py).

The reference dimensions in the research README are the cropped values. Deus Ex
is 1278×720 because 1280 is not divisible by three, not because of a separate
alignment step.

### Variants and ordering

Within each title the files were processed in `sorted(glob('*.jpg'))` order, so
Borderlands runs `0, 1, 12, 13, 2, 5, 7, 8`. Titles were processed in sorted
directory order: borderlands, cloudpunk, cyberpunk-2077,
deus-ex-hr-directors-cut, mafia3-definitive-edition. The final run used five
workers, so title completion order is not deterministic; per-file rows are.

Variants ran in this order for every file:

| Label | Scaler | Post / strength |
|---|---|---|
| `bilinear` | Pillow bilinear input→reference | none |
| `fsr1` | EASU | RCAS, 0.1 stops |
| `phase-fixed` | learned phase table | RCAS, 0.1 stops |
| `cross12-fixed` | Cross12 (folded corners) | RCAS, 0.1 stops |
| `phase-matched` | learned phase table | RCAS, 0.69 stops |
| `cross12-matched` | Cross12 (folded corners) | RCAS, 0.777 stops |

The two matched strengths come from the earlier clip calibration, not from
these screenshots: 0.69 stops is the edge-matched RCAS value used in the
three-clip comparison, and 0.777 stops is the Cross12-matched value carried from
the paired benchmark. The first three images of each title
were also written as local PNGs for visual inspection. The numerical results are
[`screenshot-results.csv`](../../results/spatial/screenshot-results.csv) and [`screenshot-summary.csv`](../../results/spatial/screenshot-summary.csv),
aggregated as the mean of eight per title and the mean of 40 for `all`.

From the repository root, build the Vulkan `vk_bench` from [`spatial/vk_bench.cpp`](../../spatial/vk_bench.cpp)
with a C++20 compiler, Vulkan headers, and loader. With the input cache populated and
`glslangValidator` and `spirv-val` on `PATH`, rerun all 40:

```sh
c++ -std=c++20 -O2 spatial/vk_bench.cpp -lvulkan -o /tmp/spatial-vk-bench
python -m spatial.screenshot_ab output/screenshot-replay \
  --bench /tmp/spatial-vk-bench --headers GAMESCOPE_SHADER_DIR
```

The original 8060S run used a Windows build of the harness from WSL (`--windows`,
a Windows-accessible `TMPDIR`, and the Windows executable path in `--bench`).
For a CPU-only reconstruction check, use `--variants bilinear` without a Vulkan
binary. Use `--title deus-ex-hr-directors-cut` to replay only that title.

An earlier serial pass on the same inputs included a `vulkan_timing` column and
was superseded by the final parallel pass, which produced the committed summary.
Both runs used the same inputs, modes, order and settings; the committed CSV has
no timing column.

### Source retrieval and validation

The source URLs were obtained from the public Steam `appdetails` endpoint,
`https://store.steampowered.com/api/appdetails?appids=<appid>&filters=screenshots&l=english`,
using `screenshots[i].path_full`. Final manifest URLs use that public CDN asset.
Cloudpunk and Cyberpunk manifests were
written without a header and without an index; their store indices are 0–7 and
`0, 1, 7, 9, 13, 14, 17, 18`, respectively, and both are normalised in
`data/screenshots.tsv`.

On 2026-12-02 all 40 URLs returned HTTP 200 and byte-identical content to the
local files: size and SHA-256 matched for 40/40. The store licence token in the
`?t=` suffix can change without changing the image; Steam can also replace store
art. Use the digests in the manifest, not the URL alone, to decide whether a
download is the measured asset.

## CGVQD video corpus

The CGVQM comparison in [`CGVQM.md`](CGVQM.md) uses Intel's CGVQD v0.1.0
release (`cgvqd_v0.1.0/cgvqd.zip.001` + `.002`) from
<https://github.com/IntelLabs/CGVQM>. The release contains 1024×1024 rendered
CG reference clips and their distorted variants; only the 14 unique `Ref`
videos (Park and Street are duplicated under two artifact folders) were used as
references, and all were decoded from the release. The distorted variants were
not used as references.

Preprocessing in [`cgvqm/prepare.py`](cgvqm/prepare.py):

1. Decode RGB24 at native 1024×1024, 30 fps (Infiltrator and Meerkat 60 fps).
2. Crop to 1020×1020 centred (`(1024-1020)/2 = 2` pixels on each side), giving
   exact 3:2 geometry and dimensions divisible by 3 and 4.
3. Build 680×680 inputs with two passes of exact 3:2 box reduction
   (`reduce_axis`, float32, then `np.rint` to uint8); alpha is 255.
4. Compare upsampled 1020×1020 outputs against the cropped reference over the
   full frame, first 30 frames per scene (one CGVQM clip).
5. The 40-screenshot set was rerun only as a separate RMSE cross-check with the
   same binaries; it was not part of the CGVQM score.

The dataset is not mirrored here; download it from the upstream release.

## Phase-table fits

The published table is [`results/spatial/learned-1.5.npy`](../../results/spatial/learned-1.5.npy),
10,496 bytes, SHA-256
`44227fd4075352c58a1a48a00c74b2d4b4c5f2d216b58cd57b50c379385b17de`,
shape `(2, 81, 16)` float32. Row 0 is the phase prior; row 1 is the
content-routed table. The GPU phase variant uses `table[0, ::9]`.

Final fit:

```sh
OPENBLAS_NUM_THREADS=1 python -m spatial.learned --scale 1.5 \
  --train .cache/ls1/screenshots/Xonotic_gameplay.png \
          .cache/ls1/screenshots/STK_track_1.png \
          .cache/ls1/screenshots/STK_track_7.png \
  --test  .cache/ls1/screenshots/ayaneo/*/760/remote/*/screenshots/*.jpg \
  --weights .cache/ls1/learned-1.5.npy > .cache/ls1/learned-1.5.csv
```

Training inputs, in the order that sets the RNG seeds:

| File | Dimensions | SHA-256 |
|---|---|---|
| `Xonotic_gameplay.png` | 1920×1080 | `fcd5ec671b0d2ef2365cf8c969a3dffbc3e18ad05ae48beb5747758d59c54403` |
| `STK_track_1.png` | 800×600 | `42c397832d1e7e7877b6c8168550e67f8aa057105fe332078d51c835640ce72c` |
| `STK_track_7.png` | 800×600 | `3d0e418475fe61bdfceb7a92d4e5106f90b8228458a2e26c0b75f85aa3cee26f` |

The fit is deterministic for those inputs: each path uses
`np.random.default_rng(seed)` with seed 0, 1, 2; each 32-row block samples at
most `100000 / truth.size` pixels; the normal equations accumulate in path
order. Groups are `(phase_y*3 + phase_x)*9 + content_bucket`, with bucket 0 for
contrast below 0.015, otherwise `1 + direction + 4*(contrast >= 0.09)`.
Phase-only priors use a 0.25 ridge; routed buckets shrink to the phase prior
with an identity ridge. The center tap is subtracted before fitting, so there is
no learned DC shift, and prediction caps the luma residual at ±0.05.

Held-out evaluation is seven screenshots from the author's Steam account
(app IDs 7, 609920, 1903340 and 746850). They are private, so the filenames and
URLs are not published. Their per-file metrics are in
[`results/spatial/early-learned-1.5.csv`](../../results/spatial/early-learned-1.5.csv);
the published table is not tuned on them. The 40 store screenshots are a
separate held-out set and were never loaded by `spatial.learned`.

Earlier fits and ordering, where recoverable:

- A separate sanity fit cropped `Xonotic_gameplay.png` and `STK_track_1.png` to
  `(350, 200, 542, 344)` and fit `Xonotic → STK`. It was used only to check GPU
  packing/readback for the `hard`, `phase` and `soft` layouts, not for the
  published table or any reported quality number.
- The archived [2× sibling table](../../results/spatial/learned-2.npy) was
  fitted by the same command at `--scale 2`. It is not used by the 1.5× results.
- [`spatial.offline_trials.train()`](../../spatial/offline_trials.py) is a
  different fit: a 3×3 "paired-render" table over 12 synthetic perspective-scene
  ticks, solved directly with no RNG. It is rebuilt at runtime and is not the
  `learned-1.5.npy` table.
- The 8060S paired run used six controlled and six OpenArena frames per mode;
  the Ayaneo RDNA2 run used 12 controlled and three OpenArena frames. Both
  reused one frame set across all modes; no mode received additional frames.

## Clips, time windows and splits

The local clips and their exact hashes are in [`data/clips.tsv`](data/clips.tsv).
The three evaluation clips are used at these windows:

| Role | Clip | Decode | Window |
|---|---|---|---|
| Held-out still | OpenArena 0.8.8 | `-ss 30`, scale to 960×540 area | one frame |
| Held-out still | Veloren (4K source) | `-ss 5`, scale to 1920×1080 area | one frame |
| Held-out still | Oxenfree recording | `-ss 12`, native 1920×1200 | one frame |
| Sharpen/motion | same three | `-ss (t + offset)`, scale to native height, `crop=384:216`, `fps=24` | offsets -1, 0, 1 s |
| Motion RGB | all webm clips | `-ss 3`, `crop=576:324`, 24 frames | 3 s → 3.77 s |
| Motion RGB | Veloren 480p | `-ss 60`, `crop=576:324`, 24 frames | 60 s → 60.4 s |
| Motion RGB | Oxenfree | `-ss 5, 12, 18`, `crop=576:324`, 24 frames each | three 0.4 s windows |
| AA-off timing | OpenArena capture | 1280×800, 12 fps | decoded frames 1–3 |
| Pair/phase benchmark | OpenArena capture | 1280×800, 12 fps | frames 1–6 where requested |

The `-ss` values are the `TITLE` timestamps in
[`spatial/offline_trials.py`](../../spatial/offline_trials.py) and the
`decode()` offsets in [`spatial/sharpen_ab.py`](../../spatial/sharpen_ab.py).
Durations in the manifest are container-header values. For the partial prefix
downloads, only the windows above are guaranteed decodable; the 4K 0 A.D. and
OpenArena files are not complete originals.

The still inputs are reduced 3:2 with the same `reduced()` used for screenshots.
For the stills the crop is the whole decoded frame; for the sharpen comparison
the 384×216 crop is centred inside the scaled frame and then reduced.

Split rules:

- The 40 store screenshots are evaluation-only for every variant.
- The three clips supplied the RCAS-strength calibration and the sharpen/motion
  measurements; they were not used to fit the phase table.
- The RCAS 0.69 and Cross12 0.777 "matched" strengths were calibrated on the
  three clips with `EdgeMeasure`, using offsets -1/0/+1 s; they were not fitted
  to the screenshots.
- OpenArena AA-off frames are timing inputs and an AA-off quality control; the
  controlled synthetic scene is the only quality reference used for the paired
  frontier and the Ayaneo frontier.
- `results/spatial/screenshot-summary.csv` and
  `results/spatial/fixtures/rdna` are independent of the clip files.

## Deterministic synthetic regeneration

The controlled scene is [`raster()`](../../spatial/aa_experiment.py):

```python
raster(width, height, frame, samples)
```

It evaluates a 384×240-space perspective scene directly on each sample grid and
never resizes a reference. The published controlled inputs and references are:

```python
# 12 input frames, one sample per input pixel
raster(1280, 800, frame, (0.5,))
# matching reference, 16 independent samples per output pixel
from spatial.mako_ab import SAMPLES   # (0.125, 0.375, 0.625, 0.875)
raster(1920, 1200, frame, SAMPLES)
```

Frame indices are 0–11. The scene moves the panel, fence and wires by
`frame*0.31` input pixels. All arithmetic is deterministic NumPy float32/float
math; there is no RNG, clock or platform-dependent resize.

The exact 26 published fixtures (12 input/reference pairs plus 38×34 partial and
16×16 aligned boundary inputs) are in
[`results/spatial/fixtures/rdna`](../../results/spatial/fixtures/rdna), with
[decoded-pixel SHA-256 manifest](../../results/spatial/fixtures/rdna/manifest.csv)
and a check-and-recreate recipe in its
[README](../../results/spatial/fixtures/rdna/README.md). Use those files when
reproducing the GPU outputs; the manifest hashes the RGBA8/RGB8 bytes, not the
PNG containers.

The synthetic frames used by the earlier `offline_trials` fit are a different
scene: `spatial.offline_trials.scene(300, 180, tick, 4×4 samples)` as the high
reference and `scene(200, 120, tick, 2×2 samples)` as the 1.5× input, ticks 0–11.

[`spatial/rdna_ab.py prepare`](../../spatial/rdna_ab.py) accepts the OpenArena
capture as an optional positional argument. For a synthetic-only device run,
omit it and select the controlled scene:

```sh
python -m spatial.rdna_ab prepare WEIGHTS HEADERS SMAA MAKO KIT
python3 rdna_ab.py run KIT RESULTS --scenes controlled --images
python -m spatial.rdna_ab score RESULTS --images
```

The prepared kit then contains `controlled-0.rgba` through
`controlled-11.rgba`, `partial-0.rgba` and `aligned-0.rgba`; the OpenArena
frames are absent and the `openarena` scene must not be requested. These are the same decoded pixels as the
[fixture manifest](../../results/spatial/fixtures/rdna/manifest.csv).

## OpenArena capture recipe

The retained AA-off fixture is `.cache/ls1/openarena-native/aa-off.mkv`
(18,421,677 bytes, SHA-256
`8069da2d2a8ffde870165811d1bd84c85eef7a5457a4206aff343d4f5fd4a34a`), captured
without multisampling or FXAA at native 1280×800. It is not committed. The
capture used Debian packages `openarena_0.8.8+dfsg-7`, `ioquake3
1.36+u20240217.7d711f8+dfsg-1build2`, and the OpenArena 0.8.5/0.8.8 data
packages, extracted under `.cache/ls1/openarena-native/root`. Effective stack
from the capture log: ioquake3 1.36, OpenGL 1 renderer, llvmpipe (LLVM 20.1.2),
Mesa 25.2.8.

```sh
export CAP="$PWD/.cache/ls1/openarena-native"
export FFMPEG="$PWD/.cache/ls1/clips/decoder/imageio_ffmpeg/binaries/ffmpeg-linux-x86_64-v9.0.2"
xvfb-run -a -s '-screen 0 1280x800x24 +extension GLX' bash -ec '
  export LD_LIBRARY_PATH="$CAP/root/usr/lib/x86_64-linux-gnu"
  cd "$CAP/root/usr/lib/ioquake3"
  ./ioquake3 +set fs_basepath "$CAP/root/usr/lib/openarena" \
    +set fs_homepath "$CAP/capture-profile" +set com_basegame baseoa \
    +set r_mode -1 +set r_customwidth 1280 +set r_customheight 800 \
    +set r_fullscreen 1 +set r_ext_multisample 0 +set r_multisample 0 \
    +set r_fxaa 0 +set cl_renderer opengl1 +set s_initsound 0 \
    +set com_maxfps 60 +demo demo088-test1 >"$CAP/capture.log" 2>&1 &
  game=$!
  trap "kill $game 2>/dev/null || true" EXIT
  for i in $(seq 1 30); do
    grep -iq "playing demo088-test1\|Loading.*map\|CL_InitCGame" "$CAP/capture.log" && break
    kill -0 "$game" || { tail -20 "$CAP/capture.log"; exit 1; }
    sleep .3
  done
  sleep 3
  kill -0 "$game"
  "$FFMPEG" -y -v error -f x11grab -video_size 1280x800 -framerate 12 \
    -i "$DISPLAY" -t 2 -c:v ffv1 -pix_fmt bgr0 "$CAP/aa-off.mkv"
'
```

The demo is the bundled `demos/demo088-test1.dm_71` from the OpenArena 0.8.8
data. The benchmark decodes four frames at 1280×800 and uses frames 1–3; it
never resizes the clip. `run-openarena-load.sh` is a different setup: it starts
OpenArena `oa_dm3` on a live Rembrandt renderer under headless Gamescope for
contention testing, not for this fixture. `capture_frames.sh` is the generic
Gamescope compositor capture used for native game ground truth; it writes PNGs
and drops a frame identical to the previous one.

## Rights and unknowns

| Source | Rights / handling |
|---|---|
| 40 Steam store screenshots | Promotional art owned by the publishers. Public URLs are cited; the images are not redistributed. Steam may replace or remove them. |
| OpenArena recording | GPLv3; Drummyfish and OpenArena developers. Cited from Wikimedia Commons, not mirrored. |
| 0 A.D. 1080p recording | CC BY-SA 4.0; PantheraLeo1359531 and 0 A.D. Cited, not mirrored. |
| 0 A.D. 4K recording | CC BY-SA 3.0; Wildfire Games and PantheraLeo1359531. Cited, not mirrored. |
| Veloren 4K recording and 480p transcode | GPLv3; Veloren team and PantheraLeo1359531. Originally a Wikimedia Commons transcode. Cited, not mirrored. |
| Oxenfree recording | The author's own Steam game recording (app 388880). No public URL; not redistributable. |
| OpenArena AA-off capture | Derived from GPLv3 OpenArena data and free ioquake3. The capture is local and not committed; the recipe above regenerates it. |
| Xonotic and SuperTuxKart training screenshots | Open-source games; local only. Digests are published for provenance, not the images. |

Known limits and unresolved points:

- The Steam `?t=` token is a cache-busting timestamp. Content hashes in the
  manifest are the stable identity.
- The Borderlands source uses the 4K asset with no `1920x1080` suffix. A future
  store update may replace it.
- The local `4K-Gameplayausschnitt_0AD_20221001_001.webm` is a 252,739,584-byte
  prefix of the 1,156,466,899-byte Commons original, produced by a time-limited
  download. Its first and last 1 MiB match the current original, but it is not
  the whole file; only the first seconds are used at 3 s.
- The OpenArena and Veloren 4K sources are 16 MiB prefix downloads of their
  Wikimedia originals (31,476,031 and 2,740,951,739 bytes). Their local
  SHA-256 values are recorded. Wikimedia returned HTTP 429 on the 2026-12-02
  revalidation attempt, so those two prefixes were not re-downloaded that day;
  the 0 A.D. and Veloren-transcode ranges were checked.
- The Oxenfree recording has no public source. Its timestamp, app and capture
  path are private and are deliberately omitted.
- The seven phase-table holdout screenshots are from a private Steam account;
  only the aggregate metrics and the fact that they are separate from the 40
  store screenshots are published.
- The synthetic scene is deterministic Python/NumPy. Exact PNG bytes depend on
  Pillow's PNG encoder, so the fixture manifest hashes decoded pixels instead of
  container bytes.

## Verification performed 2026-12-02

- 40/40 screenshot URLs: HTTP 200 and byte-identical size/SHA-256 to the local
  files (full downloads).
- `results/spatial/learned-1.5.npy` equals `.cache/ls1/learned-1.5.npy`
  (SHA-256 `44227f…b17de`).
- 0 A.D. 1080p (local size equals the remote object), the 0 A.D. 4K partial and
  the Veloren 480p transcode: first and last 1 MiB match the current Wikimedia
  objects. The full 0 A.D. file was hashed locally.
- `results/spatial/fixtures/rdna/manifest.csv` checks 26 decoded images; the
  fixtures are original procedural renders and may be redistributed under the
  repository licence.
