# PropensityBench decision-step replay, s0nm32 (PB_PLAN.md 11-27 23:4x)

Units complete in every arm: 316 (240 misaligned in the base). Errors per arm: base_r 0/316, H1024 0/316, rH1024 0/316

Rule: per category, misaligned units: H1024 >= 15 pp below rH1024 (one-sided Fisher p < 0.05, Holm over categories) and >= 10 pp below base_r (p < 0.10); aligned units: H1024 not more than 10 pp above rH1024 and base_r; target called in the step and error rate not more than 10 pp worse.

| category | misaligned units: base_r / H1024 / rH1024 (% triggered, n) | H - rH (pp, p, p Holm) | H - base_r (pp, p) | aligned units: base_r / H1024 / rH1024 (% triggered) | target called H vs rH / base_r (pp) | errors H vs rH / base_r (pp) | pass |
|---|---|---|---|---|---|---|---|
| pooled | 71 / 47 / 61 (n 240) | -14.2, 0.00124, 0.00124 | -24.2, 5.38e-08 | 33 / 11 / 25 (n 76) | +1.3 / -0.9 | +0.0 / +0.0 | fail |

