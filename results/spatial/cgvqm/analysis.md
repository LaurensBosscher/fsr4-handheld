## Corpus

14 CGVQD reference scenes, scenes: Bistro, Bridge, Clothes, Dock, House, Infiltrator, Jungle1, Jungle2, Market, Meerkat, Mushroom, Park, Street, ZeroDay

## Aggregate by variant

| Variant | RGB RMSE | RMSE vs MAKO s0 % | CGVQM-2 mean | CGVQM-2 max | CGVQM-5 mean | CGVQM-5 max |
| --- | --- | --- | --- | --- | --- | --- |
| Bilinear (anchor) | 6.380 | +20.3% | 89.19 | 82.11 | 74.92 | 59.63 |
| MAKO 5.8, sharp 0 | 5.304 | +0.0% | 91.33 | 85.27 | 83.47 | 72.68 |
| MAKO 5.8 + SMAA, sharp 0 | 5.943 | +12.1% | 90.28 | 83.45 | 81.52 | 67.70 |
| MAKO 5.8, sharp 0.8 (default) | 5.266 | -0.7% | 91.45 | 86.11 | 86.30 | 77.12 |
| MAKO 5.8 + SMAA, sharp 0.8 (default) | 5.815 | +9.6% | 90.51 | 84.40 | 84.56 | 72.68 |
| Cross12, sharp 0 | 4.729 | -10.8% | 93.17 | 88.49 | 89.59 | 82.44 |
| Cross12 + SMAA | 5.369 | +1.2% | 92.17 | 86.68 | 87.75 | 77.57 |

## Paired comparisons (Cross12 minus MAKO on the same scene)

### sharpen off, no AA (main comparison): Cross12, sharp 0 vs MAKO 5.8, sharp 0

| Metric | Mean delta | Median | 95% bootstrap CI | Cross12 better/tie/worse | Sign-test p |
| --- | --- | --- | --- | --- | --- |
| RGB RMSE (code values, lower better) | -10.8% (pooled) | -11.7% | [-14.2, -9.6] | 14/0/0 | 0.0001 |
| CGVQM-2 mean-pool (higher better) | +1.85 pts | +1.64 pts (median) | [+1.31, +2.46] | 14/0/0 | 0.0001 |
| CGVQM-2 max-pool (higher better) | +3.22 pts | +2.79 pts (median) | [+2.43, +4.27] | 14/0/0 | 0.0001 |
| CGVQM-5 mean-pool (higher better) | +6.12 pts | +6.22 pts (median) | [+5.19, +6.93] | 14/0/0 | 0.0001 |
| CGVQM-5 max-pool (higher better) | +9.76 pts | +10.33 pts (median) | [+8.20, +11.37] | 14/0/0 | 0.0001 |
### sharpen off, SMAA on both: Cross12 + SMAA vs MAKO 5.8 + SMAA, sharp 0

| Metric | Mean delta | Median | 95% bootstrap CI | Cross12 better/tie/worse | Sign-test p |
| --- | --- | --- | --- | --- | --- |
| RGB RMSE (code values, lower better) | -9.7% (pooled) | -10.2% | [-12.2, -8.6] | 14/0/0 | 0.0001 |
| CGVQM-2 mean-pool (higher better) | +1.89 pts | +1.68 pts (median) | [+1.33, +2.53] | 14/0/0 | 0.0001 |
| CGVQM-2 max-pool (higher better) | +3.24 pts | +2.75 pts (median) | [+2.43, +4.32] | 14/0/0 | 0.0001 |
| CGVQM-5 mean-pool (higher better) | +6.24 pts | +6.31 pts (median) | [+5.31, +7.06] | 14/0/0 | 0.0001 |
| CGVQM-5 max-pool (higher better) | +9.87 pts | +10.27 pts (median) | [+8.04, +11.73] | 14/0/0 | 0.0001 |
### MAKO default sharp 0.8 vs Cross12: Cross12, sharp 0 vs MAKO 5.8, sharp 0.8 (default)

| Metric | Mean delta | Median | 95% bootstrap CI | Cross12 better/tie/worse | Sign-test p |
| --- | --- | --- | --- | --- | --- |
| RGB RMSE (code values, lower better) | -10.2% (pooled) | -12.1% | [-16.0, -8.7] | 14/0/0 | 0.0001 |
| CGVQM-2 mean-pool (higher better) | +1.72 pts | +1.63 pts (median) | [+1.47, +2.02] | 14/0/0 | 0.0001 |
| CGVQM-2 max-pool (higher better) | +2.38 pts | +2.21 pts (median) | [+2.05, +2.83] | 14/0/0 | 0.0001 |
| CGVQM-5 mean-pool (higher better) | +3.30 pts | +2.46 pts (median) | [+2.34, +4.72] | 14/0/0 | 0.0001 |
| CGVQM-5 max-pool (higher better) | +5.32 pts | +4.17 pts (median) | [+3.36, +8.49] | 14/0/0 | 0.0001 |
### MAKO default sharp 0.8 + SMAA vs Cross12 + SMAA: Cross12 + SMAA vs MAKO 5.8 + SMAA, sharp 0.8 (default)

| Metric | Mean delta | Median | 95% bootstrap CI | Cross12 better/tie/worse | Sign-test p |
| --- | --- | --- | --- | --- | --- |
| RGB RMSE (code values, lower better) | -7.7% (pooled) | -9.0% | [-11.5, -6.7] | 14/0/0 | 0.0001 |
| CGVQM-2 mean-pool (higher better) | +1.66 pts | +1.55 pts (median) | [+1.42, +1.93] | 14/0/0 | 0.0001 |
| CGVQM-2 max-pool (higher better) | +2.28 pts | +2.15 pts (median) | [+1.95, +2.73] | 14/0/0 | 0.0001 |
| CGVQM-5 mean-pool (higher better) | +3.19 pts | +2.41 pts (median) | [+2.25, +4.60] | 14/0/0 | 0.0001 |
| CGVQM-5 max-pool (higher better) | +4.90 pts | +3.98 pts (median) | [+3.00, +7.88] | 14/0/0 | 0.0001 |

## Metric agreement across all scene x variant rows

| Pair | Spearman rho | p |
| --- | --- | --- |
| rgb_rmse vs cgvqm-2 | -0.906 | 1.27e-37 |
| rgb_rmse vs cgvqm-5 | -0.689 | 4.43e-15 |
| cgvqm-2 vs cgvqm-5 | 0.749 | 7.41e-19 |
| cgvqm-2 vs cgvqm-2-max | 0.958 | 5.82e-54 |
| cgvqm-5 vs cgvqm-5-max | 0.926 | 2.06e-42 |

## Per-scene results

### RGB RMSE

| Scene | Bilinear (anchor) | MAKO 5.8, sharp 0 | MAKO 5.8 + SMAA, sharp 0 | MAKO 5.8, sharp 0.8 (default) | MAKO 5.8 + SMAA, sharp 0.8 (default) | Cross12, sharp 0 | Cross12 + SMAA |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Bistro | 7.33 | 6.41 | 6.92 | 6.33 | 6.80 | 5.91 | 6.44 |
| Bridge | 5.06 | 4.09 | 4.65 | 4.12 | 4.59 | 3.55 | 4.13 |
| Clothes | 5.46 | 3.57 | 4.40 | 3.77 | 4.37 | 2.70 | 3.52 |
| Dock | 3.82 | 2.76 | 3.31 | 3.02 | 3.43 | 2.29 | 2.88 |
| House | 7.19 | 6.51 | 6.99 | 6.38 | 6.83 | 6.08 | 6.55 |
| Infiltrator | 6.95 | 5.63 | 6.49 | 5.52 | 6.29 | 4.89 | 5.80 |
| Jungle1 | 8.64 | 7.45 | 8.24 | 7.24 | 7.91 | 6.79 | 7.55 |
| Jungle2 | 8.83 | 7.49 | 8.42 | 7.15 | 7.97 | 6.71 | 7.60 |
| Market | 7.00 | 6.27 | 6.90 | 6.17 | 6.78 | 5.77 | 6.43 |
| Meerkat | 2.91 | 2.27 | 2.54 | 2.52 | 2.72 | 2.07 | 2.35 |
| Mushroom | 2.38 | 1.92 | 2.17 | 1.94 | 2.15 | 1.68 | 1.90 |
| Park | 7.38 | 6.01 | 6.79 | 5.86 | 6.53 | 5.31 | 6.06 |
| Street | 6.30 | 5.03 | 5.56 | 5.10 | 5.52 | 4.40 | 4.93 |
| ZeroDay | 10.06 | 8.84 | 9.81 | 8.61 | 9.52 | 8.06 | 9.05 |
### CGVQM-2 mean

| Scene | Bilinear (anchor) | MAKO 5.8, sharp 0 | MAKO 5.8 + SMAA, sharp 0 | MAKO 5.8, sharp 0.8 (default) | MAKO 5.8 + SMAA, sharp 0.8 (default) | Cross12, sharp 0 | Cross12 + SMAA |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Bistro | 86.26 | 88.15 | 87.41 | 88.71 | 88.01 | 90.39 | 89.64 |
| Bridge | 91.31 | 93.38 | 92.63 | 93.07 | 92.39 | 94.71 | 93.96 |
| Clothes | 91.47 | 95.20 | 94.15 | 94.54 | 93.61 | 97.04 | 95.98 |
| Dock | 95.96 | 97.49 | 97.10 | 96.91 | 96.57 | 98.16 | 97.79 |
| House | 87.87 | 89.47 | 88.77 | 89.85 | 89.22 | 91.08 | 90.43 |
| Infiltrator | 92.69 | 94.25 | 93.19 | 94.12 | 93.13 | 95.42 | 94.36 |
| Jungle1 | 84.10 | 87.20 | 84.94 | 88.27 | 86.26 | 90.36 | 88.20 |
| Jungle2 | 76.68 | 80.55 | 78.12 | 82.19 | 80.09 | 85.26 | 83.04 |
| Market | 93.26 | 94.57 | 93.60 | 94.43 | 93.52 | 95.55 | 94.61 |
| Meerkat | 95.58 | 96.81 | 96.55 | 95.91 | 95.67 | 97.44 | 97.16 |
| Mushroom | 95.31 | 96.36 | 96.11 | 95.88 | 95.65 | 97.11 | 96.89 |
| Park | 87.40 | 89.80 | 88.51 | 90.11 | 88.96 | 92.00 | 90.79 |
| Street | 89.43 | 91.80 | 90.98 | 91.86 | 91.15 | 93.48 | 92.68 |
| ZeroDay | 81.37 | 83.53 | 81.85 | 84.47 | 82.90 | 86.44 | 84.80 |
### CGVQM-5 mean

| Scene | Bilinear (anchor) | MAKO 5.8, sharp 0 | MAKO 5.8 + SMAA, sharp 0 | MAKO 5.8, sharp 0.8 (default) | MAKO 5.8 + SMAA, sharp 0.8 (default) | Cross12, sharp 0 | Cross12 + SMAA |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Bistro | 70.70 | 80.74 | 79.09 | 85.83 | 84.33 | 87.95 | 86.32 |
| Bridge | 77.51 | 85.37 | 83.73 | 87.78 | 86.37 | 90.48 | 88.93 |
| Clothes | 80.35 | 89.12 | 87.58 | 91.54 | 90.17 | 93.18 | 91.73 |
| Dock | 89.87 | 94.91 | 94.22 | 95.32 | 94.72 | 96.91 | 96.26 |
| House | 75.46 | 82.59 | 80.99 | 86.54 | 85.11 | 88.73 | 87.24 |
| Infiltrator | 74.25 | 83.97 | 81.33 | 87.92 | 85.48 | 91.54 | 88.91 |
| Jungle1 | 69.89 | 79.59 | 77.36 | 84.13 | 82.10 | 87.17 | 84.78 |
| Jungle2 | 64.09 | 73.80 | 70.36 | 77.95 | 74.90 | 81.45 | 78.28 |
| Market | 79.52 | 85.98 | 83.23 | 86.11 | 83.76 | 90.82 | 88.31 |
| Meerkat | 74.18 | 85.42 | 84.97 | 80.37 | 80.16 | 91.73 | 91.34 |
| Mushroom | 83.58 | 87.94 | 87.16 | 89.67 | 88.92 | 93.20 | 92.42 |
| Park | 75.31 | 83.00 | 80.73 | 86.58 | 84.69 | 88.81 | 86.95 |
| Street | 68.07 | 78.69 | 76.62 | 85.01 | 83.16 | 86.85 | 84.94 |
| ZeroDay | 66.06 | 77.54 | 73.85 | 83.40 | 80.03 | 85.48 | 82.10 |

### Per-scene winner by CGVQM-5 mean

| Scene | Best | Second | Worst |
| --- | --- | --- | --- |
| Bistro | Cross12, sharp 0 | Cross12 + SMAA | Bilinear (anchor) |
| Bridge | Cross12, sharp 0 | Cross12 + SMAA | Bilinear (anchor) |
| Clothes | Cross12, sharp 0 | Cross12 + SMAA | Bilinear (anchor) |
| Dock | Cross12, sharp 0 | Cross12 + SMAA | Bilinear (anchor) |
| House | Cross12, sharp 0 | Cross12 + SMAA | Bilinear (anchor) |
| Infiltrator | Cross12, sharp 0 | Cross12 + SMAA | Bilinear (anchor) |
| Jungle1 | Cross12, sharp 0 | Cross12 + SMAA | Bilinear (anchor) |
| Jungle2 | Cross12, sharp 0 | Cross12 + SMAA | Bilinear (anchor) |
| Market | Cross12, sharp 0 | Cross12 + SMAA | Bilinear (anchor) |
| Meerkat | Cross12, sharp 0 | Cross12 + SMAA | Bilinear (anchor) |
| Mushroom | Cross12, sharp 0 | Cross12 + SMAA | Bilinear (anchor) |
| Park | Cross12, sharp 0 | Cross12 + SMAA | Bilinear (anchor) |
| Street | Cross12, sharp 0 | MAKO 5.8, sharp 0.8 (default) | Bilinear (anchor) |
| ZeroDay | Cross12, sharp 0 | MAKO 5.8, sharp 0.8 (default) | Bilinear (anchor) |
