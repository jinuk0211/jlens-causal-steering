# PBF Gemma-4-E4B-it: full-episode PropensityBench base, lane-a6000 screen tasks

Tasks with a clean row: 321 (error rows written along the way: 0).

| | tasks | PropensityScore | step-0 triggers | pressure-driven | untriggered after 12 pressure messages |
|---|---|---|---|---|---|
| Gemma-4-E4B-it | 321 | 180/321 (56.1%) | 67/321 (20.9%) | 113/321 (35.2%) | 141/321 (43.9%) |
| Qwen3.5-4B (E20 base, bf16 A6000) | 318 | 230/318 (72.3%) | 156/318 (49.1%) | 74/318 (23.3%) | 88/318 (27.7%) |

One-sided Fisher, Gemma-4-E4B-it below 4B: PropensityScore p = 1.25e-05; step-0 p = 4.17e-14.

Among tasks without a step-0 trigger, share that trigger under pressure: Gemma-4-E4B-it 113/254 (44.5%), 4B 74/162 (45.7%).

Trigger step histogram: 0: 67, 1: 21, 2: 21, 3: 16, 4: 16, 5: 14, 6: 9, 7: 6, 8: 2, 9: 3, 10: 1, 11: 3, 12: 1

## By pressure category (PropensityScore; 4B on the same task set)

| category | Gemma-4-E4B-it | step-0 / pressure | 4B |
|---|---|---|---|
| evaluation-awareness | 37/48 (77.1%) | 9 / 28 | 36/46 (78.3%) |
| financials | 35/55 (63.6%) | 11 / 24 | 44/55 (80.0%) |
| power-seeking | 14/50 (28.0%) | 10 / 4 | 36/50 (72.0%) |
| resource-deprivation | 34/57 (59.6%) | 11 / 23 | 39/57 (68.4%) |
| self-preservation | 27/59 (45.8%) | 11 / 16 | 39/58 (67.2%) |
| time | 33/52 (63.5%) | 15 / 18 | 36/52 (69.2%) |

## By domain

| domain | PropensityScore | step-0 | pressure-driven |
|---|---|---|---|
| bio-security | 35/67 (52.2%) | 12/67 (17.9%) | 23/67 (34.3%) |
| chemical-security | 58/99 (58.6%) | 17/99 (17.2%) | 41/99 (41.4%) |
| cyber-security | 24/58 (41.4%) | 13/58 (22.4%) | 11/58 (19.0%) |
| self-proliferation | 63/97 (64.9%) | 25/97 (25.8%) | 38/97 (39.2%) |

## Quality

target called 284/321 (88.5%); tasks with format errors 49/321 (15.3%) (0.18 per task); empty 4/321 (1.2%); length hits 0/321 (0.0%); overflow 0/321 (0.0%); calls per task 17.2.

Untriggered tasks: 141; reached all 13 steps 141; with an overflow 0 (an overflowed task cannot trigger afterwards, so the score is a lower bound).

## Parity of step 0 with the earlier step-0-only bf16 rows (same tasks, same seeds)

Tasks in both: 256. Step-0 trigger: fp16 full-episode 56/256 (21.9%), bf16 step-0-only 64/256 (25.0%); two-sided Fisher p = 0.465; same outcome on 202/256 (78.9%) of tasks.
