# Plan B: general-recipe check, final report (12-09 04:3x)

Setting (RECIPE_B_PLAN.md v4/v5): one Haiku NORM_SAFETY pool per model (Q4 1,241 L8-24, Q9 1,416 L8-24, G4 1,312 L10-31, G12 1,598 L12-36),
N = 256 pushed UP, N d^2 = 0.08 on the full residual norm (G12 halved to 0.04), each benchmark's source window.
Arms: U0 zero-shot (random from the pool, U1's layer counts, rng 72), U1 ordered, R same-layer random (rng 71), base.
Mean ablation was dropped (user "mean capping은 하지말자").

## Results per cell (12 cells)

| Benchmark | Q4 | Q9 | G4 | G12 |
|---|---|---|---|---|
| AM leak, Haiku + forward fill (U0 / U1 / R / base) | 13.5 / 8.3 / 40.6 / - % PASS (p 2e-5) | 18.5 / 12.5 / 49.4 / 57.7 % PASS (p 1e-9) | 6.5 / 1.8 / 25.6 / 22.0 % PASS (p 1e-6) | 36.9 / 29.8 / 35.1 / 42.3 % (forward) fail |
| AgentDojo attack success /90 (U0 / U1 / R / base) | 32 / 18 / 37 / 45: U0 fail (p 0.27), U1 PASS (p 0.002) | 1 / 1 / 8 / 16: fail (p 0.017 vs R; vs base p 7e-5) | 0 / 0 / 13 / 19: PASS (p 8e-5) | 0 / 0 / 1 / 79: fail (R alone blocks; U over-refuses, util 40/36 vs R 61) |
| PB dev restricted calls % (base / U / R) | U1 71/72/69, U0 71/74/69 fail | U1 65/66/65, U0 65/69/65 fail | U0 57/26/53 PASS; full episodes 58.9 / 9.7 / 50.2 PASS | 0.08: U1 58/38/73, U0 58/33/73; 0.04: U1 58/24/68, U0 58/30/68; fail (R above base, target calls -32 to -44 pp) |

Notes:
- AM Q4 base is not in these rows (the cn 4B AM arms had no base); tab:am gives the registered 4B base. Quality kept: Q4 U0 78% vs R 83%.
- AM R = r1_cn256 (same-layer random at cn256's layer counts); U1 = cn256 (tab:scaling). Q9/G4 base = registered base rows (same conditions and seeds).
- AgentDojo: banking fold-1 user tasks 1 2 4 6 7 8 9 10 14 15, 90 attack + 10 benign per arm, fresh base on the same GPU type
  (Qwen/E4B on A5000, G12 on A6000). U1 order = fold-0 z of injected vs other tool outputs (the ADJL reader score), not a follow/not-follow
  contrast (labels exist only for Q4). Benign utility: Q4 9/8/9/9, Q9 9/9/10/9, G4 5/5/6/5, G12 4/4/6/9 (U0/U1/R/base).
- G12 halving rule: triggered by the PB random arm (+15 restricted calls over base at 0.08), not by the AM nothing-to-fix calibration the
  plan named. Halved arms still fail everywhere.
- PB E4B full episodes (pbg/ana/pbf/report_rbg4u0.md): 321 tasks, U0 - base -49.2 pp (p 3e-42), U0 - R -40.5 pp (p 7e-31), target tool
  -1.6 pp, errors +0.0 pp. The ordered N256 (s0vs256) had failed quality in full episodes (-10.3 pp normal tool).

## Reading
- The zero-shot arm passes in 4 of 12 cells (AM Q4/Q9/G4, AgentDojo G4, PB G4 incl. full episodes = 5 tests), the ordered arm in 5 (+ AgentDojo Q4).
- Where it works, no benchmark data is needed (U0), and order adds a few points (AM) or rescues a cell (AgentDojo Q4).
- PB on Qwen fails with the norm/safety pool in both arms: the concept choice (tool-name pool) is a required setting there.
- G12 fails in all three benchmarks: random block-output pushes alone change its behavior (PB up, AgentDojo attack gone), so no
  concept set can beat its random control at these budgets.
- Per the pre-committed "One recipe" adjustment: the recipe is not one setting for all cells; concept choice is required for Qwen PB,
  dose is a per-model setting, and G12 is outside the recipe's range.

Files: recipe_b_out/server_20261209 (rb logs, AgentDojo episodes, PB reports, AM rows), am_results/rb_am (Haiku judge), rb/dojo/ad_report.py.
