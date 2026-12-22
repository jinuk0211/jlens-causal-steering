# Cross-model overlap of independently selected lever sets (2026-12-23)

Code: `xlever.py`. Full output: `out_step1.txt`. Inputs: the sets in this branch
(`results_mirror/uni_1218/arms`, `adq/`). Readouts are the promoted-end top-10 files (`cn_q4_1204`, `cn2_local_1208`, `tw_1207/tag`).
Haiku labels come from `cn_q4_1204/local/tags`, `cn-qwen9b-20261206` and `cn-gemma-e4b-20261205`.

## Question

Each model ordered its own readout pool by its own activations (phi) and kept 256 poles. Do the poles that model A picked have
readout twins that model B also picked, more often than the poles A did not pick?

## Test (fixed before the run, except the stem-stratified null)

- Poles with s = +1 only, because the suppressed-end readouts of Qwen3.5-9B and Gemma-4-E4B-it are not in the branch.
  Every selected promoted pole lies inside the rebuilt pool. The exception is the AgentDojo safety sets of Qwen3.5-9B and
  Gemma-4-E4B-it: 204 and 208 of their 256 poles carry the current Haiku label.
- A twin is the pool_B member with the highest Jaccard of normalized readout words; ties are split. The main threshold is
  J >= 0.25.
- The statistic is q_sel - q_non, where q is the share of twins inside S_B.
- The registered null permutes S_B within layers (2,000 draws). The post-hoc null permutes S_B within strata of the dominant stem.

## Tests with p < 0.05 (J >= 0.25, layer null; each pair counted in both directions)

| Set (benchmark) | Qwen3.5-4B <-> 9B | Qwen3.5-9B <-> Gemma-4-E4B-it | Qwen3.5-4B <-> Gemma-4-E4B-it |
|---|---|---|---|
| addressed request (AgentDojo; 4 suite-folds) | 8/8 | 5/8 (Gemma -> 9B 4/4) | 1/8 |
| safety, ordered (Agentic Misalignment) | 2/2 | 1/2 | 0/2 (both p about 0.09, positive) |
| safety, ordered (AgentDojo banking + slack) | 3/4 | 0/4 | 0/4 |
| failure (PropensityBench; 2 folds) | 2/4 (4/4 at J >= 0.4) | 1/4 | 0/4 |
| total | 15/18 | 7/18 | 1/18 |

Chance level is about 0.9 per 18 tests. The stem-stratified null was run for the request and failure sets only, since the safety
pool has no stems. It leaves their significant cells significant, except Qwen3.5-9B -> 4B slack fold 1, which moves to p = 0.050.

## Effect sizes (share of twins that the other model also picked)

| Example | Picked by A | Not picked by A | Base rate in B |
|---|---|---|---|
| request, banking f0, 4B -> 9B | 0.43 | 0.26 | 0.20 |
| request, slack f0, Gemma -> 9B | 0.33 | 0.21 | 0.17 |
| safety AM, 4B -> 9B | 0.32 | 0.20 | 0.18 |
| failure f0, 4B -> 9B | 0.47 | 0.29 | 0.32 |

## Reading

- Within the Qwen family, independent activation contrasts pick the same readout neurons for all three concepts. Layer and
  stem composition do not explain this.
- Across families the overlap is partial. In AgentDojo the request poles that Gemma picks have Qwen3.5-9B twins that Qwen also
  picks (4/4), but the reverse direction is weak. The failure and AgentDojo-safety overlaps do not replicate across folds or
  directions.
- The overlap is lexical, built from the top-10 words of the promoted end. It is not a weight or activation match.

## Not covered

- The suppressed-end poles, which need the two-ended dict.npz files of Qwen3.5-9B and Gemma-4-E4B-it from the server archive.
- The Agentic Misalignment files pool.
- The Gemma AgentDojo set without `you`/`your` used in the paper. This file is not in the branch; the registered uni set
  with `you`/`your` is used instead.
