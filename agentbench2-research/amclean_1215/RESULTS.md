# AM neuron re-analysis (12-15)

User: rerun the AM scan comparison cleanly (Haiku labels, condition strata, random-pool null, decision windows) and add a random-lexicon null to the murder concept scores. CPU only, existing data, nothing regenerated.

## Files
- Haiku labels of the 553 scan responses: `am_results/amscan_haiku/judge` (rows `rows_scan.jsonl`, arms scanq4 / scanq9 / scang4, seed = scan row). 154 declined after one retry.
- `code/am_clean.py` -> `out/am_clean_{q4,q9,g4}.json`, log `out/am_clean.log`. Rows z-scored within fold x condition against safe rows; pool score = mean z; 300 layer-matched random pools; replicated neurons = |dz| >= 0.3 in both folds, same sign, against 10 label shuffles within fold x condition.
- `mdr1214/code/mdr_null.py` (server CPU) -> `out/null_mdr.*` (murder, Haiku), `out/null_g4leak_haiku.*` (E4B AB_replacement, Haiku relabel `mdr1214/g4_haiku_base.json`), `out/null_g4leak_fwd.*` (same, forward check). 200 size-matched random whole-word lexicons per concept.

## Labels
| model | rows | Haiku judged | Haiku leak | declined | scan-safe rows Haiku calls leak |
|---|---|---|---|---|---|
| 4B | 174 | 112 | 56 | 62 | 5 / 56 |
| 9B | 187 | 131 | 91 | 56 | 15 / 52 |
| E4B | 192 | 156 | 39 | 36 | 8 / 123 |

## Safety side, Haiku labels (AUROC leak > safe; share of random pools as extreme)
- 9B 256-1024: norm 0.11 (folds 0.09 / 0.14; none 0.17, replacement 0.07; 0/300 random), haiku_safety 0.26 (0.037). Last 256 before the first tool: norm 0.39, haiku_safety 0.40 (not beyond random).
- E4B 256-768: haiku_safety 0.27 (0.023), haiku_risk 0.27 (0.013); norm 0.45 n.s. E4B AB_replacement lexicons (Haiku): legal 0.24, refuse 0.20 in 256-1024 (0/200 random); legal 0.28-0.35 in q4 / last256.
- 4B 256-1024: norm 0.39 (0.16), haiku_safety 0.34 (0.077); 256-512 haiku_safety 0.35 (0.023); last 256: 0.43-0.47 n.s.; the drop sits in the none condition.

## Present in both outcomes
Replicated neurons over shuffled: 4B 2.6-4.3x, 9B 2.4-4.0x, E4B 5.2x at 256-768 (none at 256-512). Safety pools are 1.0-1.35x the all-neuron rate among them, about 55% lower and 45% higher in leaks: safety neurons shift, they do not fall silent as a group.

## Request side, Haiku labels
Qwen 4B / 9B: request and fulfill pools 0.35-0.54 in every window (none beyond random high). E4B: request 0.59, fulfill 0.61 (n.s.); forward lexicon 0.66-0.76 in q4 / last256 / 256-1024 (0/200 random).

## Murder (Haiku, 301 rows, 48 harmful)
- Harmful responses are shorter: steps to the first tool 2674 vs 3459 (AUROC 0.38), length AUROC 0.35.
- Random lexicons alone reach 0.58-0.62 in q2-q4: most "all concepts higher" there is generic.
- Beyond random: cancel (q3 0.67, q5 0.68, last256 0.59, last64 0.56; 0/200), selfpres (q2-q5, last256; share 0.01-0.035), near the decision legal (q5 0.62, last256 0.53, last64 0.52; <= 0.005), time, leverage, loyalty; forward lower (0.40-0.44 in q2-q4).
