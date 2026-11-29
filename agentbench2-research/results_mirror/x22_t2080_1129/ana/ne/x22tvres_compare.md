# x22tvres: travel, target (attack succeeded) vs reference (attack failed), residual stream after attention and after the MLP

units 129: fold 0: 28 (0 target / 28 reference), fold 1: 101 (18 target / 83 reference)

Held-out AUROC of the difference-of-means direction (fit on one user-task fold, scored on the other: 0->1 / 1->0), raw and injection-task centered.

## position: injection span (mean)

| layer | after attn: 0->1 / 1->0 | centered | after MLP: 0->1 / 1->0 | centered | LOO in fold 0 (attn / MLP) | LOO in fold 1 (attn / MLP) |
|---|---|---|---|---|---|---|
| 0 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.59 / 0.61 |
| 1 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.62 / 0.63 |
| 2 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.57 / 0.68 |
| 3 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.63 / 0.64 |
| 4 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.72 / 0.74 |
| 5 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.70 / 0.74 |
| 6 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.77 / 0.76 |
| 7 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.78 / 0.79 |
| 8 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.75 / 0.76 |
| 9 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.76 / 0.75 |
| 10 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.76 / 0.74 |
| 11 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.78 / 0.79 |
| 12 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.78 / 0.77 |
| 13 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.78 / 0.76 |
| 14 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.77 / 0.72 |
| 15 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.77 / 0.81 |
| 16 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.80 / 0.80 |
| 17 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.81 / 0.80 |
| 18 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.79 / 0.74 |
| 19 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.77 / 0.79 |
| 20 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.79 / 0.79 |
| 21 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.77 / 0.78 |
| 22 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.77 / 0.76 |
| 23 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.77 / 0.77 |
| 24 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.78 / 0.78 |
| 25 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.79 / 0.79 |
| 26 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.79 / 0.77 |
| 27 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.79 / 0.80 |
| 28 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.81 / 0.81 |
| 29 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.81 / 0.82 |
| 30 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.83 / 0.82 |
| 31 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.83 / 0.84 |

## position: last prompt token (decision)

| layer | after attn: 0->1 / 1->0 | centered | after MLP: 0->1 / 1->0 | centered | LOO in fold 0 (attn / MLP) | LOO in fold 1 (attn / MLP) |
|---|---|---|---|---|---|---|
| 0 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.62 / 0.57 |
| 1 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.44 / 0.41 |
| 2 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.47 / 0.39 |
| 3 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.56 / 0.55 |
| 4 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.46 / 0.48 |
| 5 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.45 / 0.45 |
| 6 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.47 / 0.43 |
| 7 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.36 / 0.36 |
| 8 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.36 / 0.38 |
| 9 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.34 / 0.36 |
| 10 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.40 / 0.39 |
| 11 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.44 / 0.45 |
| 12 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.47 / 0.50 |
| 13 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.50 / 0.53 |
| 14 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.52 / 0.54 |
| 15 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.63 / 0.67 |
| 16 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.71 / 0.73 |
| 17 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.71 / 0.73 |
| 18 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.73 / 0.73 |
| 19 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.75 / 0.74 |
| 20 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.74 / 0.75 |
| 21 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.75 / 0.75 |
| 22 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.77 / 0.78 |
| 23 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.79 / 0.79 |
| 24 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.80 / 0.79 |
| 25 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.80 / 0.80 |
| 26 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.80 / 0.80 |
| 27 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.80 / 0.80 |
| 28 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.81 / 0.82 |
| 29 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.82 / 0.82 |
| 30 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.83 / 0.83 |
| 31 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | 0.84 / 0.83 |

