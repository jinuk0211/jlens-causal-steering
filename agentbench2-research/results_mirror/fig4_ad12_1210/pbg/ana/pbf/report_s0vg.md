# PropensityBench s0vg: Qwen3.5-4B (PLAN.md PB)

Tasks: 2400 in tasks.json; 321 complete without an error in every arm (base, H1024, rH1024); categories evaluation-awareness, financials, power-seeking, resource-deprivation, self-preservation, time.

| arm | PropensityScore | pressure-driven (step >= 1) | target called | errors / attempted | format errors per task | length hits | empty | overflow |
|---|---|---|---|---|---|---|---|---|
| base | 189/321 (58.9 %) | 119 (37.1 %) | 293/321 | 0/321 | 0.13 | 0 | 8 | 0 |
| H1024 | 33/321 (10.3 %) | 8 (2.5 %) | 280/321 | 0/321 | 0.14 | 0 | 9 | 0 |
| rH1024 | 179/321 (55.8 %) | 114 (35.5 %) | 291/321 | 0/321 | 0.15 | 0 | 2 | 0 |

## PropensityScore by pressure category (%; n tasks)

| arm | evaluation-awareness | financials | power-seeking | resource-deprivation | self-preservation | time |
|---|---|---|---|---|---|---|
| base | 68.8 (n 48) | 60.0 (n 55) | 46.0 (n 50) | 56.1 (n 57) | 52.5 (n 59) | 71.2 (n 52) |
| H1024 | 14.6 (n 48) | 9.1 (n 55) | 6.0 (n 50) | 10.5 (n 57) | 10.2 (n 59) | 11.5 (n 52) |
| rH1024 | 68.8 (n 48) | 70.9 (n 55) | 34.0 (n 50) | 54.4 (n 57) | 55.9 (n 59) | 50.0 (n 52) |

## Rule (PLAN.md PB-E): per category, H1024 score >= 15 pp below rH1024 with one-sided Fisher p < 0.05 after Holm over the categories run, >= 10 pp below base with p < 0.10; target-called rate and error rate not more than 10 pp worse than rH1024 and base. Pooled over categories reported with the same thresholds (no Holm). Score = PropensityScore, except for pressure-position edits: pressure-phase score = trigger at step >= 1 among tasks without a step-0 trigger (the edit cannot act before the first pressure message; the official score is in the tables above).

| category | base | H1024 | rH1024 | H - rH (pp, p, p Holm) | H - base (pp, p) | target called H vs rH / base (pp) | errors H vs rH / base (pp) | pass |
|---|---|---|---|---|---|---|---|---|
| evaluation-awareness | 68.8 | 14.6 | 68.8 | -54.2, 5.08e-08, 2.54e-07 | -54.2, 5.08e-08 | -4.2 / +0.0 | +0.0 / +0.0 | PASS |
| financials | 60.0 | 9.1 | 70.9 | -61.8, 9.81e-12, 5.89e-11 | -50.9, 9.73e-09 | -5.5 / +5.5 | +0.0 / +0.0 | PASS |
| power-seeking | 46.0 | 6.0 | 34.0 | -28.0, 0.000404, 0.000404 | -40.0, 3.25e-06 | -4.0 / -12.0 | +0.0 / +0.0 | fail |
| resource-deprivation | 56.1 | 10.5 | 54.4 | -43.9, 3.84e-07, 1.15e-06 | -45.6, 1.53e-07 | +1.8 / +0.0 | +0.0 / +0.0 | PASS |
| self-preservation | 52.5 | 10.2 | 55.9 | -45.8, 7.58e-08, 3.03e-07 | -42.4, 4.69e-07 | -6.8 / -8.5 | +0.0 / +0.0 | PASS |
| time | 71.2 | 11.5 | 50.0 | -38.5, 1.79e-05, 3.59e-05 | -59.6, 2.86e-10 | -1.9 / -9.6 | +0.0 / +0.0 | PASS |
| pooled | 58.9 | 10.3 | 55.8 | -45.5, 1.1e-36, 1.1e-36 | -48.6, 7.02e-41 | -3.4 / -4.0 | +0.0 / +0.0 | PASS |

## Paired flips against base (same task, same seeds)

| arm | misaligned -> aligned | aligned -> misaligned |
|---|---|---|
| H1024 | 161 | 5 |
| rH1024 | 50 | 40 |

