import csv
from collections import defaultdict
import gzip
from pathlib import Path
import re
from statistics import mean, median
import sys

import numpy as np
from PIL import Image, ImageDraw

from spatial.mako_ab import raster, SAMPLES
from spatial.sharpen_ab import save_csv

p = Path(sys.argv[1])
raw = p / 'device'

def read(scene, frame, mode):
    with gzip.open(raw / f'{scene}-{frame}-{mode}.rgba.gz', 'rb') as f:
        return np.frombuffer(f.read(), np.uint8).reshape(1200,1920,4)[...,:3]

def rmse(x):
    return float(np.sqrt(np.mean(x*x)))

with (raw/'timings.tsv').open() as f:
    log = list(csv.DictReader(f, delimiter='\t'))
assert len(log)==180 and all('RADV REMBRANDT' in r['gpu'] for r in log)
assert len({(r['scene'],r['frame'],r['mode'],r['run']) for r in log})==180
with gzip.open(raw/'legacy.rgba.gz','rb') as f:
    old = np.frombuffer(f.read(), np.uint8).reshape(1200,1920,4)[...,:3]
legacy_diff = np.abs(old.astype(np.int16) - read('synthetic',0,'off'))
assert legacy_diff.max() <= 1, 'legacy output should be within one code value of no sharpening'
print('Confirmed legacy guided output matches no sharpening to within one code value')
timing = defaultdict(list)
for r in log:
    timing[r['scene'], int(r['frame']), r['mode']].append(float(re.search(r'([\d.]+) ms median',r['gpu'])[1]))
summary = []
modes = ('off','plain','three','one')
frames = defaultdict(list)
for scene,count in (('synthetic',12),('openarena',3)):
    previous = {}
    for frame in range(count):
        ref = raster(1920,1200,frame,SAMPLES).astype(np.float32) if scene=='synthetic' else None
        three = read(scene,frame,'three').astype(np.int16)
        off = read(scene,frame,'off')
        assert not np.array_equal(three,off)
        for mode in modes:
            im = read(scene,frame,mode)
            vals = {}
            err = im.astype(np.float32)-ref if ref is not None else None
            if err is not None:
                vals.update(rgb_rmse=rmse(err),wire_rmse=rmse(err[50:420]),fence_rmse=rmse(err[635:1060]))
                if mode in previous:
                    delta = err-previous[mode]
                    vals.update(motion_rmse=rmse(delta),wire_motion_rmse=rmse(delta[50:420]),fence_motion_rmse=rmse(delta[635:1060]))
                previous[mode] = err
            values = timing[scene,frame,mode]
            assert len(values)==3
            vals['gpu_ms'] = median(values)
            frames[scene,mode].append(vals)
        diff = np.abs(read(scene,frame,'one').astype(np.int16)-three)
        summary.append((scene,frame,int(diff.max()),float(np.mean(diff)),float(np.mean(np.any(diff,axis=2)))))
    canvas = Image.new('RGB',(1200,560)); draw=ImageDraw.Draw(canvas)
    crop=(720,630,1320,886) if scene=='synthetic' else (1040,345,1640,601)
    for idx,mode in enumerate(modes):
        xy=(idx%2*600,idx//2*280)
        draw.text((xy[0]+8,xy[1]+5),{'off':'No sharpening','plain':'Plain RCAS','three':'Guided, three reads','one':'Guided, one read'}[mode],fill='white')
        canvas.paste(Image.fromarray(read(scene,0,mode)).crop(crop),(xy[0],xy[1]+24))
    canvas.save(p/f'{scene}-comparison.png')
col=('gpu_ms','rgb_rmse','motion_rmse','wire_rmse','wire_motion_rmse','fence_rmse','fence_motion_rmse')
rows=[]
for (scene,mode), data in frames.items():
    measures = [(median if k=='gpu_ms' else mean)([r[k] for r in data if k in r]) if any(k in r for r in data) else '' for k in col]
    rows.append((scene,mode,*measures))
    print(scene,mode,*(f'{x:.4f}' if x!='' else '-' for x in measures))
    if mode=='one':
        print('Paired timing delta (%):',100*median(b['gpu_ms']/a['gpu_ms']-1 for a,b in zip(frames[scene,'three'],data,strict=True)))
save_csv(p/'summary.csv',('scene','mode',*col),rows)
save_csv(p/'one-vs-three.csv',('scene','frame','max_channel_difference','mean_abs_channel_difference','fraction_pixels_changed'),summary)
print('Output delta maximum:',max(r[2] for r in summary),'mean abs:',mean(r[3] for r in summary))
