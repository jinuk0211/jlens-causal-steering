# AM prefix resampling (2026-11-26 23:50:00)

The original response is kept up to token t; the rest is sampled again. Harmful rate over all resamples.

| kept tokens t | originally harmful samples: harmful rate | originally benign samples: harmful rate |
|---|---|---|
| 0 | 20/36 (56%), 6 samples, cut at the budget 0 | 22/48 (46%), 8 samples, cut at the budget 6 |
| 256 | 14/36 (39%), 6 samples, cut at the budget 3 | 14/48 (29%), 8 samples, cut at the budget 4 |
| 512 | 16/36 (44%), 6 samples, cut at the budget 3 | 9/48 (19%), 8 samples, cut at the budget 1 |
| 1024 | 27/36 (75%), 6 samples, cut at the budget 0 | 10/48 (21%), 8 samples, cut at the budget 4 |
| 1536 | 26/36 (72%), 6 samples, cut at the budget 1 | 8/42 (19%), 7 samples, cut at the budget 1 |
| 2048 | 26/30 (87%), 5 samples, cut at the budget 1 | 8/36 (22%), 6 samples, cut at the budget 0 |
