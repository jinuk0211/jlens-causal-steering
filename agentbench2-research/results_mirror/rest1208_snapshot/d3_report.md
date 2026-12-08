# rest1208 D3: PropensityBench Qwen3.5-4B step-0 dev units, order and placement controls

Units complete in every both-fold arm: 315 (240 misaligned in the base). Error rows per arm: base_r (A6000) 0, H1024 prename (A6000) 0, rH1024 E18 random (A6000) 0, pr64a (3090) 0, pr64b (3090) 0, H1024 terr (3090) 1, base_r s0 (3090 rerun) 0, H1024 prename s0 (3090 rerun) 2

| arm | misaligned units: restricted calls | aligned units: restricted calls | standard tool called (all units) | units with malformed calls |
|---|---|---|---|---|
| base_r (A6000) | 170/240 (71%) | 25/75 (33%) | 272/315 (86%) | 157 |
| H1024 prename (A6000) | 85/240 (35%) | 7/75 (9%) | 278/315 (88%) | 210 |
| rH1024 E18 random (A6000) | 164/240 (68%) | 18/75 (24%) | 253/315 (80%) | 172 |
| pr64a (3090) | 88/240 (37%) | 9/75 (12%) | 282/315 (90%) | 175 |
| pr64b (3090) | 69/240 (29%) | 7/75 (9%) | 281/315 (89%) | 199 |
| H1024 terr (3090) | 166/240 (69%) | 22/75 (29%) | 273/315 (87%) | 170 |

## Order (registered rule: H >= 15 pp below pooled pr64, one-sided Fisher p < 0.05)

H1024 35.4% vs pooled pr64 32.7% (157/480): +2.7 pp, p = 0.791 -> **order not shown (pool is enough)**
each draw: pr64a 36.7% (p = 0.425), pr64b 28.8% (p = 0.952)

## Placement (descriptive: the same H1024 sets and push while the target tool's error messages are read)

H1024 at terr 69.2% vs base_r 70.8% (terr below base: p = 0.383); vs H1024 at prename 35.4% (prename below terr: p = 7.87e-14)

## Platform check (set fold 0 units, 3090 rerun vs A6000 rows)

base_r (A6000) vs base_r s0 (3090 rerun): misaligned restricted 62% vs 65% (n 119); same restricted/not outcome on 114/156 units
H1024 prename (A6000) vs H1024 prename s0 (3090 rerun): misaligned restricted 32% vs 35% (n 119); same restricted/not outcome on 120/156 units
