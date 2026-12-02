import csv
import gzip
from collections import defaultdict
from pathlib import Path
import re
from statistics import mean, median
import sys

import numpy as np
from PIL import Image, ImageDraw

from spatial.mako_ab import raster, SAMPLES
from spatial.sharpen_ab import EdgeMeasure, save_csv

root = Path(sys.argv[1])
results = root / 'device'
rows, prev, group = [], {}, defaultdict(dict)
references = [raster(1920,1200,frame,SAMPLES) for frame in range(3)]
edge = [EdgeMeasure(ref) for ref in references]
examples = defaultdict(dict)
with (results/'timings.tsv').open() as f:
    for r in csv.DictReader(f, delimiter='\t'):
        label, mode, log = (r[k] for k in ('frame','mode','gpu'))
        dataset, frame = label.split('-')
        frame = int(frame)
        assert mode.startswith('ls1-') or 'RADV REMBRANDT' in log, log
        timing = re.search(r'(\d+\.\d+) ms median', log)
        with gzip.open(results/f'{label}-{mode}.rgba.gz', 'rb') as raw:
            rgb = np.frombuffer(raw.read(), np.uint8).reshape(1200,1920,4)[...,:3]
        assert rgb.min() < rgb.max(), (label,mode)
        rmse = contrast = motion = ''
        if dataset == 'synthetic':
            error = rgb.astype(np.float32) - references[frame]
            rmse = float(np.sqrt(np.mean(error**2)))
            contrast = edge[frame].score(rgb)[0]
            if mode in prev:
                old_frame, old_error = prev[mode]
                assert old_frame == frame-1
                motion = float(np.sqrt(np.mean((error-old_error)**2)))
            prev[mode] = (frame,error)
        if frame == 0:
            examples[dataset][mode] = Image.fromarray(rgb)
        result = (dataset,frame,mode,float(timing[1]),rmse,motion,contrast)
        rows.append(result)
        assert frame not in group[dataset,mode]
        group[dataset,mode][frame] = result
save_csv(root/'frames.csv', ('dataset','frame','variant','gpu_ms','rgb_rmse','motion_error','edge_contrast_ratio'), rows)
summary = []
assert all(set(g) == {0,1,2} for g in group.values())
for mode in dict.fromkeys(r[2] for r in rows):
    a,b = (list(group[d,mode].values()) for d in ('synthetic','openarena'))
    t = (mode, median(r[3] for r in a), median(r[3] for r in b), mean(r[4] for r in a),
         mean(r[5] for r in a if r[5] != ''), mean(r[6] for r in a))
    summary.append(t)
    print(t[0], *(f'{x:.3f}' for x in t[1:]))
save_csv(root/'summary.csv', ('variant','gpu_ms_synthetic','gpu_ms_openarena','rgb_rmse','motion_error','edge_contrast_ratio'),summary)
for dataset, images in examples.items():
    names = ('fsr1','cross12','mako-fp16','smaa-guided','ls1-performance-0','ls1-full-0')
    crop = (730,635,1130,835) if dataset=='synthetic' else (1090,360,1490,560)
    canvas = Image.new('RGB',(1200,448))
    draw = ImageDraw.Draw(canvas)
    for idx,mode in enumerate(names):
        if mode not in images: continue
        x,y = idx%3*400,idx//3*224
        canvas.paste(images[mode].crop(crop),(x,y+24))
        draw.text((x+7,y+5),mode,fill='white')
    canvas.save(root/f'{dataset}-comparison.png')
print('Verified', len(rows), 'timed, correctly sized, non-flat renders')
