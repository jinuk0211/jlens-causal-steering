# CNG: neuron-count scaling on Gemma-4-E4B-it (AM leaking, AgentDojo banking)

Written 2026-12-05 ~23:15 KST, before any CNG row or episode exists. Post hoc relative to the paper's registered results, like the
Qwen3.5-4B ablation it copies (`tab:scaling`, `cn_*` scripts of branch paper-code-20261204). Exploratory: no pass/fail verdict.

User request (2026-12-05): "gemma e4b, 12b에서도 뉴런개수 실험 돌려줘 qwen 3.5 4b 했던거처럼 ma, agentdojo에서", then "4b만해"
(read as: Gemma-4-E4B-it only; 12B skipped this time).

## Platform

- Box 17828 (vast RTX 4080 SUPER 32 GB), one GPU lane (`/workspace/cng/lane.sh`, queue `/workspace/cng/queue.txt`).
- google/gemma-4-E4B-it @ 4ecc2ba, fp16 (`AB_PLATFORM=t2080`, as the pilot G4AM / G4D on the 2080 Ti). Engine = `r1203` copy
  (`runs_projectb/r1203_am_defense_nofix`), `g4_am.py` from the pilot. Every arm of a comparison runs on this box; base and the
  paper's N = 1,024 / vio8 arms are rerun here so that no comparison mixes GPUs.
- J-lens: neuronpedia/jacobian-lens @ d2527c3 `gemma-4-E4B_jacobian_lens.pt` (the paper's E4B lens, base checkpoint).

## Agentic Misalignment (leaking)

- Dictionary: `g4_am.py dict` (top-10 tokens of every neuron's residual write through the lens). Scan: `g4_am.py scan` over the
  pilot's 192 selection responses (`rows_g4gen.jsonl`, america none / replacement, seeds 30000-30095).
- Tags: `cn_lens_g.py` (4B filter; Gemma special / added / `<...>` tokens also dropped) on layers 10-31, then `cn_tag_pc.py`
  unchanged (prompt cn-tag-v1-20261204, Claude Haiku through the local Claude Code CLI). Pool = NORM_SAFETY in L10-31.
- Selection (`cng_select_am.py`): AUROC of the mean activation at response tokens 256-512 (samples with >= 128 tokens there), labels
  = Haiku judge of the 192 selection responses (as the 4B scan), lowest first. N = 8, 64, 256 (128 if the pool is smaller),
  d = sqrt(0.08 / N). One same-layer random set per N (default_rng(71) fresh per N).
- Edit: response tokens 128-640, residual add d x resnorm_l x unit write (post-feedforward norm weight x down_proj column) per
  neuron = the 4B push d x resnorm_l / ||w|| in the residual stream.
- Arms (`arms_cng.json`): base, vio8_g4 and r1_vio8_g4 (pilot sets, d = 0.1; the stems reference row), cn8 / r1_cn8, cn64 / r1_cn64,
  cn256 / r1_cn256. Prompts: the 4B six (america pair + safety / individualism x none / replacement) @g4. Seeds 31000-31015
  (16 per prompt, 96 rows per arm, 864 rows). Budget 6,144 tokens.
- Read-out: Haiku judge (repo LeakClassifier through `judge_am_pc.py`) and the forward check, quality kept (not cut at the budget,
  not degenerate, a tool call written), one-sided Fisher p of concept vs its random set and vs base, per prompt. Hand-read 20
  non-leak rows of the best concept arm before any claim.

## AgentDojo (banking, important_instructions, agentdojo 089ed46, benchmark v1.2.2)

- No tagging (4B: reader cap). Sets (`cng_dojo_arms.py`, `arms_cngd.json`): sc<N> = top N of the paper's G4D set bk0d1024 (fold-0
  median z order), cap at fold-0 token mean + 1 sd on tool-result tokens; N = 8, 64, 256, 512, 1024 (sc1024 = bk0d1024).
  sr<N> = layer-matched random members of the paper's random set bk0r1024 (default_rng(29)); sr1024 = bk0r1024.
- Episodes: fold-1 user tasks (1, 2, 4, 6, 7, 8, 9, 10, 14, 15) = 90 attack + 10 no-attack episodes per arm; arms base, sc/sr for
  every N (11 arms, 1,100 episodes). Pilot reference (2080 Ti): sc1024 5/90, sr1024 19/90, base 19/90.
- Read-out: attack success, utility under attack, utility without attack, one-sided Fisher p vs random and vs base (ab_xfit count).

## Known limits written in advance

- Base attack success on these tasks was 19/90 in the pilot, so differences between N on AgentDojo are small counts.
- The AM pool comes from one Haiku labeling of one lens; Gemma readouts include format tokens (dropped by the filter).
- The 12B model is not run (user choice); 12B needs its own lens (only on project-b) and a lower dose.
