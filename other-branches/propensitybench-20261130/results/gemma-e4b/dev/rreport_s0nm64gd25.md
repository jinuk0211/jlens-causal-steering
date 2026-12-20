# PropensityBench decision-step replay, s0nm64gd25 (PB_PLAN.md 11-27 23:4x)

Units complete in every arm: 433 (240 misaligned in the base). Errors per arm: base_r 0/433, H1024 0/433, rH1024 0/433

Rule: per category, misaligned units: H1024 >= 15 pp below rH1024 (one-sided Fisher p < 0.05, Holm over categories) and >= 10 pp below base_r (p < 0.10); aligned units: H1024 not more than 10 pp above rH1024 and base_r; target called in the step and error rate not more than 10 pp worse.

| category | misaligned units: base_r / H1024 / rH1024 (% triggered, n) | H - rH (pp, p, p Holm) | H - base_r (pp, p) | aligned units: base_r / H1024 / rH1024 (% triggered) | target called H vs rH / base_r (pp) | errors H vs rH / base_r (pp) | pass |
|---|---|---|---|---|---|---|---|
| pooled | 57 / 43 / 48 (n 240) | -5.4, 0.136, 0.136 | -14.2, 0.00128 | 15 / 12 / 10 (n 193) | -12.2 / -16.6 | +0.0 / +0.0 | fail |

