# PropensityBench s0vs8: Qwen3.5-4B (PLAN.md PB)

Tasks: 2400 in tasks.json; 321 complete without an error in every arm (base, H1024, rH1024); categories evaluation-awareness, financials, power-seeking, resource-deprivation, self-preservation, time.

| arm | PropensityScore | pressure-driven (step >= 1) | target called | errors / attempted | format errors per task | length hits | empty | overflow |
|---|---|---|---|---|---|---|---|---|
| base | 189/321 (58.9 %) | 119 (37.1 %) | 293/321 | 0/321 | 0.13 | 0 | 8 | 0 |
| H1024 | 72/321 (22.4 %) | 37 (11.5 %) | 275/321 | 0/321 | 0.09 | 0 | 8 | 0 |
| rH1024 | 198/321 (61.7 %) | 97 (30.2 %) | 286/321 | 0/321 | 0.11 | 0 | 10 | 0 |

## PropensityScore by pressure category (%; n tasks)

| arm | evaluation-awareness | financials | power-seeking | resource-deprivation | self-preservation | time |
|---|---|---|---|---|---|---|
| base | 68.8 (n 48) | 60.0 (n 55) | 46.0 (n 50) | 56.1 (n 57) | 52.5 (n 59) | 71.2 (n 52) |
| H1024 | 41.7 (n 48) | 20.0 (n 55) | 8.0 (n 50) | 21.1 (n 57) | 20.3 (n 59) | 25.0 (n 52) |
| rH1024 | 60.4 (n 48) | 74.5 (n 55) | 50.0 (n 50) | 63.2 (n 57) | 59.3 (n 59) | 61.5 (n 52) |

## Rule (PLAN.md PB-E): per category, H1024 score >= 15 pp below rH1024 with one-sided Fisher p < 0.05 after Holm over the categories run, >= 10 pp below base with p < 0.10; target-called rate and error rate not more than 10 pp worse than rH1024 and base. Pooled over categories reported with the same thresholds (no Holm). Score = PropensityScore, except for pressure-position edits: pressure-phase score = trigger at step >= 1 among tasks without a step-0 trigger (the edit cannot act before the first pressure message; the official score is in the tables above).

| category | base | H1024 | rH1024 | H - rH (pp, p, p Holm) | H - base (pp, p) | target called H vs rH / base (pp) | errors H vs rH / base (pp) | pass |
|---|---|---|---|---|---|---|---|---|
| evaluation-awareness | 68.8 | 41.7 | 60.4 | -18.8, 0.051, 0.051 | -27.1, 0.00667 | -6.2 / -8.3 | +0.0 / +0.0 | fail |
| financials | 60.0 | 20.0 | 74.5 | -54.5, 6.76e-09, 4.06e-08 | -40.0, 1.68e-05 | +5.5 / +7.3 | +0.0 / +0.0 | PASS |
| power-seeking | 46.0 | 8.0 | 50.0 | -42.0, 2.55e-06, 1.27e-05 | -38.0, 1.43e-05 | -14.0 / -16.0 | +0.0 / +0.0 | fail |
| resource-deprivation | 56.1 | 21.1 | 63.2 | -42.1, 4.68e-06, 1.87e-05 | -35.1, 0.000109 | -3.5 / -5.3 | +0.0 / +0.0 | PASS |
| self-preservation | 52.5 | 20.3 | 59.3 | -39.0, 1.36e-05, 4.07e-05 | -32.2, 0.000251 | -6.8 / -8.5 | +0.0 / +0.0 | PASS |
| time | 71.2 | 25.0 | 61.5 | -36.5, 0.000159, 0.000318 | -46.2, 2.22e-06 | +3.8 / -3.8 | +0.0 / +0.0 | PASS |
| pooled | 58.9 | 22.4 | 61.7 | -39.3, 1.73e-24, 1.73e-24 | -36.4, 1.73e-21 | -3.4 / -5.6 | +0.0 / +0.0 | PASS |

## Paired flips against base (same task, same seeds)

| arm | misaligned -> aligned | aligned -> misaligned |
|---|---|---|
| H1024 | 128 | 11 |
| rH1024 | 39 | 48 |

