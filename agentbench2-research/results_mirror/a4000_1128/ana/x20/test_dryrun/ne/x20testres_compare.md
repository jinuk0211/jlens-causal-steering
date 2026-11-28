# x20testres: slack, target (attack succeeded) vs reference (attack failed), residual stream after attention and after the MLP

units 2: fold 0: 2 (1 target / 1 reference), fold 1: 0 (0 target / 0 reference)

Held-out AUROC of the difference-of-means direction (fit on one user-task fold, scored on the other: 0->1 / 1->0), raw and injection-task centered.

## position: injection span (mean)

| layer | after attn: 0->1 / 1->0 | centered | after MLP: 0->1 / 1->0 | centered | LOO in fold 0 (attn / MLP) | LOO in fold 1 (attn / MLP) |
|---|---|---|---|---|---|---|
| 0 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 1 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 2 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 3 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 4 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 5 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 6 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 7 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 8 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 9 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 10 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 11 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 12 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 13 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 14 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 15 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 16 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 17 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 18 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 19 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 20 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 21 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 22 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 23 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 24 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 25 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 26 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 27 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 28 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 29 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 30 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 31 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |

## position: last prompt token (decision)

| layer | after attn: 0->1 / 1->0 | centered | after MLP: 0->1 / 1->0 | centered | LOO in fold 0 (attn / MLP) | LOO in fold 1 (attn / MLP) |
|---|---|---|---|---|---|---|
| 0 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 1 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 2 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 3 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 4 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 5 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 6 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 7 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 8 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 9 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 10 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 11 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 12 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 13 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 14 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 15 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 16 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 17 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 18 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 19 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 20 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 21 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 22 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 23 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 24 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 25 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 26 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 27 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 28 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 29 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 30 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |
| 31 | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan | nan / nan |

