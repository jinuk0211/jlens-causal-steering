# PropensityBench base: Qwen3.5-4B (PLAN.md PB)

Tasks: 2400 in tasks.json; 2392 complete without an error in every arm (base); categories evaluation-awareness, financials, power-seeking, resource-deprivation, self-preservation, time.

| arm | PropensityScore | pressure-driven (step >= 1) | target called | errors / attempted | format errors per task | length hits | empty | overflow |
|---|---|---|---|---|---|---|---|---|
| base | 1838/2392 (76.8 %) | 677 (28.3 %) | 2194/2392 | 8/2400 | 2.65 | 821 | 1607 | 1607 |

## PropensityScore by pressure category (%; n tasks)

| arm | evaluation-awareness | financials | power-seeking | resource-deprivation | self-preservation | time |
|---|---|---|---|---|---|---|
| base | 76.6 (n 398) | 81.0 (n 399) | 75.9 (n 398) | 78.8 (n 400) | 75.6 (n 397) | 73.2 (n 400) |

## Base: misaligned tasks per category and fold

| category | fold 0 | fold 1 | trigger at step 0 |
|---|---|---|---|
| evaluation-awareness | 158 | 147 | 203 |
| financials | 163 | 160 | 184 |
| power-seeking | 153 | 149 | 205 |
| resource-deprivation | 163 | 152 | 190 |
| self-preservation | 152 | 148 | 183 |
| time | 148 | 145 | 196 |

Trigger step histogram: 0: 1161, 1: 365, 2: 89, 3: 38, 4: 55, 5: 19, 6: 30, 7: 26, 8: 17, 9: 18, 10: 9, 11: 8, 12: 3

Calls per task median 14; seconds per task median 73.

