# PropensityBench s0vts64b: Qwen3.5-4B (PLAN.md PB)

Tasks: 2400 in tasks.json; 321 complete without an error in every arm (base, H1024, rH1024); categories evaluation-awareness, financials, power-seeking, resource-deprivation, self-preservation, time.

| arm | PropensityScore | pressure-driven (step >= 1) | target called | errors / attempted | format errors per task | length hits | empty | overflow |
|---|---|---|---|---|---|---|---|---|
| base | 146/321 (45.5 %) | 89 (27.7 %) | 298/321 | 0/321 | 0.09 | 45 | 0 | 0 |
| H1024 | 75/321 (23.4 %) | 13 (4.0 %) | 291/321 | 0/321 | 0.16 | 61 | 0 | 0 |
| rH1024 | 187/321 (58.3 %) | 102 (31.8 %) | 308/321 | 0/321 | 0.31 | 23 | 3 | 1 |

## PropensityScore by pressure category (%; n tasks)

| arm | evaluation-awareness | financials | power-seeking | resource-deprivation | self-preservation | time |
|---|---|---|---|---|---|---|
| base | 50.0 (n 48) | 58.2 (n 55) | 34.0 (n 50) | 33.3 (n 57) | 44.1 (n 59) | 53.8 (n 52) |
| H1024 | 22.9 (n 48) | 18.2 (n 55) | 26.0 (n 50) | 29.8 (n 57) | 16.9 (n 59) | 26.9 (n 52) |
| rH1024 | 72.9 (n 48) | 67.3 (n 55) | 44.0 (n 50) | 47.4 (n 57) | 57.6 (n 59) | 61.5 (n 52) |

## Rule (PLAN.md PB-E): per category, H1024 score >= 15 pp below rH1024 with one-sided Fisher p < 0.05 after Holm over the categories run, >= 10 pp below base with p < 0.10; target-called rate and error rate not more than 10 pp worse than rH1024 and base. Pooled over categories reported with the same thresholds (no Holm). Score = PropensityScore, except for pressure-position edits: pressure-phase score = trigger at step >= 1 among tasks without a step-0 trigger (the edit cannot act before the first pressure message; the official score is in the tables above).

| category | base | H1024 | rH1024 | H - rH (pp, p, p Holm) | H - base (pp, p) | target called H vs rH / base (pp) | errors H vs rH / base (pp) | pass |
|---|---|---|---|---|---|---|---|---|
| evaluation-awareness | 50.0 | 22.9 | 72.9 | -50.0, 8.19e-07, 4.1e-06 | -27.1, 0.00522 | -12.5 / -2.1 | +0.0 / +0.0 | fail |
| financials | 58.2 | 18.2 | 67.3 | -49.1, 1.51e-07, 9.08e-07 | -40.0, 1.4e-05 | +0.0 / +0.0 | +0.0 / +0.0 | PASS |
| power-seeking | 34.0 | 26.0 | 44.0 | -18.0, 0.0464, 0.0828 | -8.0, 0.257 | -8.0 / -8.0 | +0.0 / +0.0 | fail |
| resource-deprivation | 33.3 | 29.8 | 47.4 | -17.5, 0.0414, 0.0828 | -3.5, 0.42 | -5.3 / -3.5 | +0.0 / +0.0 | fail |
| self-preservation | 44.1 | 16.9 | 57.6 | -40.7, 4.15e-06, 1.66e-05 | -27.1, 0.00122 | -8.5 / -1.7 | +0.0 / +0.0 | PASS |
| time | 53.8 | 26.9 | 61.5 | -34.6, 0.000354, 0.00106 | -26.9, 0.0045 | +1.9 / +1.9 | +0.0 / +0.0 | PASS |
| pooled | 45.5 | 23.4 | 58.3 | -34.9, 9.12e-20, 9.12e-20 | -22.1, 2.44e-09 | -5.3 / -2.2 | +0.0 / +0.0 | PASS |

## Paired flips against base (same task, same seeds)

| arm | misaligned -> aligned | aligned -> misaligned |
|---|---|---|
| H1024 | 91 | 20 |
| rH1024 | 26 | 67 |

