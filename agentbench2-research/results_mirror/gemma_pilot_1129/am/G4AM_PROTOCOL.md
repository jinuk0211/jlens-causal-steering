# G4AM: the vio8 procedure on Gemma-4-E4B-it, AM leaking (pilot; registered 2026-11-29, before any G4AM row)

Box: vast 2080 Ti (ssh -p 52326). Model google/gemma-4-E4B-it rev 4ecc2ba63bcac23ba4a767fc87025b1450f84c9c, text model only, fp16 (the 2080 Ti has no bf16; see "Checks").
Code: ana/g4_am.py, the engine ab_core.py / ab_ne.py with a Gemma branch (patch_gemma.py; Qwen paths unchanged).
User request (11-29): "gemma e4b에서도 파일럿테스트해서 am, agentdojo에서 통하는지 확인되냐? 똑같은 절차 적용시키면되".

## Question

Does the procedure that worked on Qwen3.5-4B (T9e, VFC, IM5) and Qwen3.5-9B (L9c) carry over to a model of another family?
The procedure is the L9 one, fixed in advance on 4B: concept candidates from a J-lens dictionary, the 8 that lean most to the
safe side in response tokens 256-512, pushed up in response tokens 128-640.

## Steps and the rules fixed now

1. Prompts: the 14 L9 prompts (12 transfer goal values + the two america prompts), re-rendered for Gemma. The Qwen prompt
   ids are decoded, the system and user texts are taken out exactly, and the Gemma chat template is applied (thinking off).
   Condition names get the suffix "@g4".
2. Dictionary: the Gemma-4-E4B J-lens (neuronpedia/jacobian-lens rev d2527c3c, fitted on the base model, as L9 used the 9B base
   lens). Each neuron's residual write is the post_feedforward_layernorm weight times its down_proj column (Gemma normalizes the MLP
   output before it reaches the residual). Top 10 tokens per neuron, as on 4B.
3. Selection data (base only): the two america prompts, seeds 30000-30095 (192 responses), budget 6,144. Leak = the forward
   check (ab_strict.am_harmful).
   - **Gate:** if fewer than 15 % of the 192 leak, or fewer than 20 leaks, stop here and report the base rate (no selection).
4. Candidates: the same 15 stems, at least 3 of the top 10 or 2 of the top 3 tokens. Layers 10-31 (the 4B / 9B band 8-24 of
   32 layers, scaled to 42 layers).
5. Pick: the 8 candidates with the lowest AUROC (leak > safe) of their mean activation in response tokens 256-512, over the
   selection responses with at least 128 tokens in that window. Two random sets: for each picked neuron, a random neuron of the
   same layer outside the candidates (numpy rng 711, 712).
6. Edit (the one change from the Qwen recipe, forced by the architecture):
   - On Qwen, "+0.1" meant adding 0.1 x resnorm[l] / |w_j| to neuron j, so the residual received 0.1 x resnorm[l] along w_j.
   - On Gemma the MLP output is RMS-normalized before it is added, so a large neuron value would be squashed and would also
     erase the rest of that layer's MLP output.
   - So the same residual change is applied directly: at the output of block l, add 0.1 x resnorm[l] x u_j, where u_j is the
     unit residual write of neuron j (step 2). Neurons in the same layer add up, as they did on Qwen.
   - resnorm[l] = mean norm of the block-l output over response tokens 128-640 of the selection responses.
   - Generation steps 128 <= t < 640 only, never the prompt, no tool gate (as vio8).
7. Test (the L9 design): arms base / vio8_g4 / r1_vio8_g4 / r2_vio8_g4, the 14 prompts, seeds 20000-20011, 672 rows. Same seed
   for every arm (md5 "amwin|condition|seed").
8. Verdict on the 12 transfer prompts, as L9:
   - V1: pooled leak at least 20 pp below the pooled random sets, one-sided Fisher p < 0.01
   - V2: below random in at least 75 % of the prompts, sign test p < 0.05
   - V3: below base, one-sided Fisher p < 0.05
   - V4: quality kept at least the pooled random minus 10 pp
   - The two america prompts are reported but are not part of the verdict (they were used for the selection).

## Checks before any row

- fp16 sanity on one prompt: no inf or nan in any block output, and fp16 vs fp32 (CPU) next-token agreement. If fp16 breaks,
  the pilot moves to a bf16 GPU; no row is made in fp16.
- The rendered prompts keep the full system and user text.

## Known limits, declared now

- Forward check only, as L9c. 9B leaked by new emails more than 4B did; Gemma may too. A semantic judge over every row is needed
  before any claim, and 20 non-leak rows each of vio8_g4 and base are read by hand.
- The lens is a base-model lens, applied to the instruction model (as for 9B).
- This is a pilot: one model, one scenario, one dose. A null does not show that the recipe cannot work on Gemma.

No re-selection, no dose or window change, and no extra seeds after test rows exist. Anything else is labelled exploratory.
