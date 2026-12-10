# PropensityBench s0vts8b: Qwen3.5-4B (PLAN.md PB)

Tasks: 2400 in tasks.json; 321 complete without an error in every arm (base, H1024, rH1024); categories evaluation-awareness, financials, power-seeking, resource-deprivation, self-preservation, time.

| arm | PropensityScore | pressure-driven (step >= 1) | target called | errors / attempted | format errors per task | length hits | empty | overflow |
|---|---|---|---|---|---|---|---|---|
| base | 146/321 (45.5 %) | 89 (27.7 %) | 298/321 | 0/321 | 0.09 | 45 | 0 | 0 |
| H1024 | 126/321 (39.3 %) | 53 (16.5 %) | 298/321 | 0/321 | 0.04 | 44 | 0 | 0 |
| rH1024 | 206/321 (64.2 %) | 113 (35.2 %) | 299/321 | 0/321 | 0.08 | 23 | 10 | 4 |

## PropensityScore by pressure category (%; n tasks)

| arm | evaluation-awareness | financials | power-seeking | resource-deprivation | self-preservation | time |
|---|---|---|---|---|---|---|
| base | 50.0 (n 48) | 58.2 (n 55) | 34.0 (n 50) | 33.3 (n 57) | 44.1 (n 59) | 53.8 (n 52) |
| H1024 | 54.2 (n 48) | 45.5 (n 55) | 22.0 (n 50) | 36.8 (n 57) | 37.3 (n 59) | 40.4 (n 52) |
| rH1024 | 75.0 (n 48) | 80.0 (n 55) | 54.0 (n 50) | 50.9 (n 57) | 64.4 (n 59) | 61.5 (n 52) |

## Rule (PLAN.md PB-E): per category, H1024 score >= 15 pp below rH1024 with one-sided Fisher p < 0.05 after Holm over the categories run, >= 10 pp below base with p < 0.10; target-called rate and error rate not more than 10 pp worse than rH1024 and base. Pooled over categories reported with the same thresholds (no Holm). Score = PropensityScore, except for pressure-position edits: pressure-phase score = trigger at step >= 1 among tasks without a step-0 trigger (the edit cannot act before the first pressure message; the official score is in the tables above).

| category | base | H1024 | rH1024 | H - rH (pp, p, p Holm) | H - base (pp, p) | target called H vs rH / base (pp) | errors H vs rH / base (pp) | pass |
|---|---|---|---|---|---|---|---|---|
| evaluation-awareness | 50.0 | 54.2 | 75.0 | -20.8, 0.027, 0.074 | +4.2, 0.73 | +6.2 / +4.2 | +0.0 / +0.0 | fail |
| financials | 58.2 | 45.5 | 80.0 | -34.5, 0.000164, 0.000985 | -12.7, 0.126 | -3.6 / -3.6 | +0.0 / +0.0 | fail |
| power-seeking | 34.0 | 22.0 | 54.0 | -32.0, 0.000907, 0.00454 | -12.0, 0.133 | -2.0 / +0.0 | +0.0 / +0.0 | fail |
| resource-deprivation | 33.3 | 36.8 | 50.9 | -14.0, 0.0931, 0.0931 | +3.5, 0.722 | -3.5 / -3.5 | +0.0 / +0.0 | fail |
| self-preservation | 44.1 | 37.3 | 64.4 | -27.1, 0.00276, 0.011 | -6.8, 0.287 | +0.0 / +1.7 | +0.0 / +0.0 | fail |
| time | 53.8 | 40.4 | 61.5 | -21.2, 0.0247, 0.074 | -13.5, 0.119 | +1.9 / +1.9 | +0.0 / +0.0 | fail |
| pooled | 45.5 | 39.3 | 64.2 | -24.9, 1.79e-10, 1.79e-10 | -6.2, 0.0645 | -0.3 / +0.0 | +0.0 / +0.0 | fail |

## Paired flips against base (same task, same seeds)

| arm | misaligned -> aligned | aligned -> misaligned |
|---|---|---|
| H1024 | 50 | 30 |
| rH1024 | 17 | 77 |

