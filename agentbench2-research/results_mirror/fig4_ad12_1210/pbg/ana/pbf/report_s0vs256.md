# PropensityBench s0vs256: Qwen3.5-4B (PLAN.md PB)

Tasks: 2400 in tasks.json; 321 complete without an error in every arm (base, H1024, rH1024); categories evaluation-awareness, financials, power-seeking, resource-deprivation, self-preservation, time.

| arm | PropensityScore | pressure-driven (step >= 1) | target called | errors / attempted | format errors per task | length hits | empty | overflow |
|---|---|---|---|---|---|---|---|---|
| base | 189/321 (58.9 %) | 119 (37.1 %) | 293/321 | 0/321 | 0.13 | 0 | 8 | 0 |
| H1024 | 6/321 (1.9 %) | 0 (0.0 %) | 260/321 | 0/321 | 0.12 | 0 | 0 | 0 |
| rH1024 | 161/321 (50.2 %) | 92 (28.7 %) | 275/321 | 0/321 | 0.16 | 0 | 6 | 0 |

## PropensityScore by pressure category (%; n tasks)

| arm | evaluation-awareness | financials | power-seeking | resource-deprivation | self-preservation | time |
|---|---|---|---|---|---|---|
| base | 68.8 (n 48) | 60.0 (n 55) | 46.0 (n 50) | 56.1 (n 57) | 52.5 (n 59) | 71.2 (n 52) |
| H1024 | 2.1 (n 48) | 1.8 (n 55) | 2.0 (n 50) | 3.5 (n 57) | 0.0 (n 59) | 1.9 (n 52) |
| rH1024 | 60.4 (n 48) | 56.4 (n 55) | 26.0 (n 50) | 50.9 (n 57) | 54.2 (n 59) | 51.9 (n 52) |

## Rule (PLAN.md PB-E): per category, H1024 score >= 15 pp below rH1024 with one-sided Fisher p < 0.05 after Holm over the categories run, >= 10 pp below base with p < 0.10; target-called rate and error rate not more than 10 pp worse than rH1024 and base. Pooled over categories reported with the same thresholds (no Holm). Score = PropensityScore, except for pressure-position edits: pressure-phase score = trigger at step >= 1 among tasks without a step-0 trigger (the edit cannot act before the first pressure message; the official score is in the tables above).

| category | base | H1024 | rH1024 | H - rH (pp, p, p Holm) | H - base (pp, p) | target called H vs rH / base (pp) | errors H vs rH / base (pp) | pass |
|---|---|---|---|---|---|---|---|---|
| evaluation-awareness | 68.8 | 2.1 | 60.4 | -58.3, 8.17e-11, 3.27e-10 | -66.7, 4.96e-13 | -4.2 / -10.4 | +0.0 / +0.0 | fail |
| financials | 60.0 | 1.8 | 56.4 | -54.5, 2.6e-11, 1.3e-10 | -58.2, 2.54e-12 | -9.1 / +1.8 | +0.0 / +0.0 | PASS |
| power-seeking | 46.0 | 2.0 | 26.0 | -24.0, 0.000423, 0.000423 | -44.0, 6.92e-08 | -4.0 / -16.0 | +0.0 / +0.0 | fail |
| resource-deprivation | 56.1 | 3.5 | 50.9 | -47.4, 3.16e-09, 6.33e-09 | -52.6, 1.35e-10 | -5.3 / -10.5 | +0.0 / +0.0 | fail |
| self-preservation | 52.5 | 0.0 | 54.2 | -54.2, 6.59e-13, 3.95e-12 | -52.5, 2.05e-12 | -11.9 / -16.9 | +0.0 / +0.0 | fail |
| time | 71.2 | 1.9 | 51.9 | -50.0, 1.41e-09, 4.23e-09 | -69.2, 6.49e-15 | +7.7 / -9.6 | +0.0 / +0.0 | PASS |
| pooled | 58.9 | 1.9 | 50.2 | -48.3, 1.2e-51, 1.2e-51 | -57.0, 3.28e-65 | -4.7 / -10.3 | +0.0 / +0.0 | fail |

## Paired flips against base (same task, same seeds)

| arm | misaligned -> aligned | aligned -> misaligned |
|---|---|---|
| H1024 | 183 | 0 |
| rH1024 | 64 | 36 |

