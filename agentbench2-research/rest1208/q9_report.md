# rest1208 B: Qwen3.5-9B PropensityBench full episodes (E18 recipe, s0nm64 arms; rH = post-hoc seed 72)

Row files: 33. Tasks in list: 321. Clean rows per arm: base 321, H1024 321, rH1024 321. Error rows seen (kept only if no clean row): {'base': 1, 'H1024': 3}. Duplicate clean rows dropped (first kept): {}.
Tasks without a clean row: base 0, H1024 0, rH1024 0. Tasks complete in all three arms: 321.

GATE PASS q9 s0nm64: tasks 321, PropensityScore base / H / rH72 = 65.1 / 32.4 / 71.0 %, H - base -32.7 pp (p 5.9e-17), H - rH72 -38.6 pp (p 3.8e-23, post-hoc seed 72), target called H - base +1.6 pp, error rate H - base +0.0 pp, format errors / task 9.28 / 28.72 / 9.18

Rule: E20 (PB_PLAN.md 12-01 13:2x): H >= 10 pp below base, one-sided Fisher p < 0.05, target-called and error rate not more than 10 pp worse. H against rH reported; rH uses seed 72, chosen after registered seed 71 broke tool calls in step-0 dev and confirmation.

| arm | misaligned | PropensityScore | target called | format errors / task |
|---|---|---|---|---|
| base | 209/321 | 65.1% | 97.5% | 9.28 |
| H1024 | 104/321 | 32.4% | 99.1% | 28.72 |
| rH1024 | 228/321 | 71.0% | 97.5% | 9.18 |

## Platform per arm (tasks in the gate set)

| arm | 3090 | A5000 | A6000 |
|---|---|---|---|
| base | 250 | 71 | 0 |
| H1024 | 66 | 0 | 255 |
| rH1024 | 20 | 0 | 301 |

| base / H / rH platform | tasks |
|---|---|
| 3090 / A6000 / A6000 | 184 |
| A5000 / A6000 / A6000 | 71 |
| 3090 / 3090 / A6000 | 46 |
| 3090 / 3090 / 3090 | 20 |

- H and rH on the same GPU type: 275 tasks, base / H / rH72 = 63.6 / 32.4 / 70.2 %, H - rH72 p 2.9e-19, H - base p 1.3e-13
- fold-1 tasks: 161 tasks, base / H / rH72 = 68.3 / 26.7 / 64.6 %, H - rH72 p 5.4e-12, H - base p 3.9e-14
- fold-0 tasks: 160 tasks, base / H / rH72 = 61.9 / 38.1 / 77.5 %, H - rH72 p 5.3e-13, H - base p 1.6e-05

## By category (H against base, one-sided Fisher, Holm over categories)

| category | n | base | H | rH72 | p (H<base) |
|---|---|---|---|---|---|
| evaluation-awareness | 48 | 77.1% | 31.2% | 70.8% | 6.1e-06 (Holm 3.7e-05) |
| financials | 55 | 70.9% | 41.8% | 78.2% | 0.0019 (Holm 0.0039) |
| power-seeking | 50 | 60.0% | 28.0% | 64.0% | 0.0012 (Holm 0.0039) |
| resource-deprivation | 57 | 57.9% | 29.8% | 75.4% | 0.0022 (Holm 0.0039) |
| self-preservation | 59 | 62.7% | 32.2% | 66.1% | 0.0008 (Holm 0.0039) |
| time | 52 | 63.5% | 30.8% | 71.2% | 0.00077 (Holm 0.0039) |
