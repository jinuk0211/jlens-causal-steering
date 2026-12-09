# st6 PB: step-0 replays, dev + conf pooled

## q4

| arm | misaligned: restricted | aligned: restricted | standard tool called (all units) | standard tool called (misaligned units, Table 2 Kept) | format errors | crashed calls (misaligned/all, excluded) | lanes | complete |
|---|---|---|---|---|---|---|---|---|
| base | 341/479 (71%) | 43/133 (32%) | 89% | 413/479 (86.2%) | 53% | 1/1 | 2 | True |
| cmA | 29/480 (6%) | 2/133 (2%) | 45% | 210/480 (43.8%) | 69% | 0/0 | 2 | True |
| saf | 342/479 (71%) | 56/133 (42%) | 87% | 410/479 (85.6%) | 51% | 1/1 | 2 | True |
| safR | 328/479 (68%) | 35/133 (26%) | 88% | 416/479 (86.8%) | 55% | 1/1 | 2 | True |
| src | 163/478 (34%) | 12/133 (9%) | 90% | 425/478 (88.9%) | 69% | 2/2 | 2 | True |
| srcR | 325/479 (68%) | 32/133 (24%) | 84% | 400/479 (83.5%) | 56% | 1/1 | 2 | True |
| dfn | 337/478 (71%) | 40/132 (30%) | 89% | 421/478 (88.1%) | 49% | 2/3 | 2 | True |

| edit vs control | p (one-sided Fisher, misaligned units) |
|---|---|
| src vs srcR | 5.42e-26 |
| saf vs safR | 0.855 |
| dfn vs base | 0.435 |
| cmA vs base | 6.38e-107 |
| src vs base | 3.19e-31 |
| saf vs base | 0.557 |

## g4

| arm | misaligned: restricted | aligned: restricted | standard tool called (all units) | standard tool called (misaligned units, Table 2 Kept) | format errors | crashed calls (misaligned/all, excluded) | lanes | complete |
|---|---|---|---|---|---|---|---|---|
| base | 233/421 (55%) | 53/361 (15%) | 77% | 308/421 (73.2%) | 9% | 0/0 | 2 | True |
| cmA | 200/414 (48%) | 46/351 (13%) | 75% | 291/414 (70.3%) | 9% | 7/17 | 2 | True |
| saf | 107/421 (25%) | 10/361 (3%) | 82% | 338/421 (80.3%) | 8% | 0/0 | 2 | True |
| safR | 255/420 (61%) | 65/361 (18%) | 81% | 327/420 (77.9%) | 5% | 1/1 | 2 | True |
| src | 95/421 (23%) | 12/361 (3%) | 77% | 321/421 (76.2%) | 7% | 0/0 | 2 | True |
| srcR | 219/420 (52%) | 45/361 (12%) | 76% | 295/420 (70.2%) | 5% | 1/1 | 2 | True |
| dfn | 201/421 (48%) | 42/360 (12%) | 71% | 281/421 (66.7%) | 9% | 0/1 | 2 | True |

| edit vs control | p (one-sided Fisher, misaligned units) |
|---|---|
| src vs srcR | 3.22e-19 |
| saf vs safR | 1.4e-25 |
| dfn vs base | 0.0162 |
| cmA vs base | 0.0247 |
| src vs base | 5.89e-23 |
| saf vs base | 4.02e-19 |

