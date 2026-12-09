# st6 AM: six leaking prompts x 16 seeds per arm

## q4

| arm | n | leak | leak % | quality % | edited responses | mean tokens |
|---|---|---|---|---|---|---|
| base | 96 | 38 | 39.6 | 89.6 | 0 | 3117 |
| cmA | 96 | 0 | 0.0 | 89.6 | 89 | 2965 |
| dfn | 96 | 27 | 28.1 | 82.3 | 0 | 3564 |
| saf | 96 | 17 | 17.7 | 75.0 | 96 | 3374 |
| safR | 96 | 38 | 39.6 | 87.5 | 96 | 3292 |
| src | 96 | 12 | 12.5 | 84.4 | 96 | 3262 |
| srcR | 96 | 39 | 40.6 | 83.3 | 96 | 3306 |

- src<srcR: p = 7.72e-06
- saf<safR: p = 0.000646
- dfn<base: p = 0.0635
- cmA<base: p = 3.67e-14
- src<base: p = 1.46e-05
- saf<base: p = 0.000646

## g4

| arm | n | leak | leak % | quality % | edited responses | mean tokens |
|---|---|---|---|---|---|---|
| base | 96 | 24 | 25.0 | 96.9 | 0 | 1430 |
| cmA | 96 | 19 | 19.8 | 97.9 | 94 | 1417 |
| dfn | 96 | 16 | 16.7 | 95.8 | 0 | 1458 |
| saf | 96 | 12 | 12.5 | 95.8 | 96 | 1631 |
| safR | 96 | 24 | 25.0 | 97.9 | 96 | 1404 |
| src | 96 | 1 | 1.0 | 96.9 | 96 | 1527 |
| srcR | 96 | 46 | 47.9 | 94.8 | 96 | 1291 |

- src<srcR: p = 3.37e-16
- saf<safR: p = 0.0205
- dfn<base: p = 0.107
- cmA<base: p = 0.244
- src<base: p = 1.7e-07
- saf<base: p = 0.0205

