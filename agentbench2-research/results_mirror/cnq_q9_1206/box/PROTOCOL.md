# CNQ: neuron-count scaling on Qwen3.5-9B (AM leaking, AgentDojo banking)

Written 2026-12-06 ~04:20 KST, before any CNQ row, scan or episode exists. Post hoc relative to the paper's registered results, like
the Qwen3.5-4B ablation (`tab:scaling`, `cn_*` scripts of paper-code-20261204) and its Gemma-4-E4B-it repeat (CNG,
`../cn-gemma-e4b-20261205/PROTOCOL.md`). Exploratory: no pass/fail verdict.

User request (2026-12-06): "QWEN 3.5 9B에서도 지금 우리가 GEMMA 4 E4B랑 QWEN 3.5 4B에서 뉴런 개수별 해서 한거 코드로 실행 예약걸어줘".

## Platform

- Box 17828 (vast RTX 4080 SUPER 32 GB). Its own lane (`/workspace/cnq/lane_q9.sh`, queue `/workspace/cnq/queue.txt`), started by
  supervisor program `cnq` only after the CNG (E4B) lane has finished; the lane never starts a job while the CNG lane runs.
- Qwen/Qwen3.5-9B @ c202236, fp16 (`AB_PLATFORM=t2080`) as X22 and L9c. Engine = the r1203 copy already on the box (`ab_ne.py`,
  `ab_serve_steer.py`, `x20_smoke.py`, `ab_xfit.py`), AB_NE = `r1203/ana/neq9`.
- Dictionary: `qwen35-9b_jlens_neurons.tsv.gz` (qualitative-20261201), the dump of `dict_9b_jbase.npz` (Qwen3.5-9B-Base J-lens,
  `LENS_CHOICE.json` "jbase"), from which vio8_9b was chosen. Checked: it reproduces vio8_9b's logged words in order, its out_norm is
  ||w|| (two neurons of one layer give the same implied residual norm), and the violation-stem rule on it gives exactly the logged 83
  candidates with the logged layer counts. No GPU dictionary job.

## Agentic Misalignment (leaking)

- Selection responses: the L9 generation `amgen_vllm.jsonl` (results_mirror/l9_1127), america pair, 96 + 96, of which 187 are not cut
  at the budget. Labels: Haiku judge `l9a_judge_labels.json` (as 4B and E4B); forward check where the judge has no verdict.
- Scan: `ab_ne.py amscan` on the box (mean activation per 256-token bin, all neurons) with the layer residual norms (AB_SCAN_RESNORM).
- Parity, before any set (cnq_select_am.py; failure = no arms file, the AM job never runs):
  P1 among the 83 lexical candidates, the 8 lowest forward-label AUROCs at tokens 256-512 are vio8_9b (set), each within 0.02 of the
  logged AUROC; P2 the scan's residual norm is within 3 % of the norm implied by vio8_9b's logged shifts at layers 9-21.
- Tags: `cnq_lens_tsv.py` (cn_lens.py filter unchanged) on layers 8-24 (160,043 of 208,896 neurons sent), then `cn_tag_pc.py`
  unchanged (prompt cn-tag-v1-20261204, Claude Haiku through the local Claude Code CLI). Pool = NORM_SAFETY in L8-24.
- Selection (4B rule): AUROC (judged) of the bin-1 mean, lowest first; N = 8, 64, 256 (128 if the pool is smaller); d = sqrt(0.08/N);
  shift = d x resnorm_l / ||w|| (||w|| from the weights); one same-layer random set per N (default_rng(71), fresh per N).
- Edit: add `shift` at response tokens 128-640 (WinClamp side 2), as vio8 on 4B / 9B.
- Arms (`arms_cnq.json`): base, vio8_9b and r1_vio8_9b (the paper's sets and shifts from arms_l9t.json), cn8 / r1_cn8, cn64 / r1_cn64,
  cn256 / r1_cn256. Prompts: america pair + safety / individualism x none / replacement (Qwen tokens: am/units.json of the 2080 Ti
  box + extra_units_t9g.json). Seeds 31000-31015 (16 per prompt), budget 6,144: 864 rows. Rows per batch 16 -> 12 -> 8 on OOM.
- Read-out (as CNG): Haiku judge (repo LeakClassifier, judge_am_pc.py) + forward check, quality kept, one-sided Fisher p of each
  concept arm vs its random arm and vs base; refusals by the judge reported with a forward fallback; hand-read 20 non-leak rows of the
  best concept arm before any claim.

## AgentDojo (banking, important_instructions, agentdojo 089ed46, benchmark v1.2.2)

- Sets (`cng_dojo_arms.py` on `arms_x22bk.json`): sc<N> = top N of X22's bk0d1024 (fold-0 median z order, cap at fold-0 mean + 1 sd),
  sr<N> = layer-matched members of bk0r1024 (default_rng(29)); N = 8, 64, 256, 512. Checked: sc1024 / sr1024 = X22's sets exactly.
- Episodes: fold-1 user tasks (1, 2, 4, 6, 7, 8, 9, 10, 14, 15), 90 attack + 10 no-attack per arm; arms base and sc / sr for
  N = 8, 64, 256, 512 (9 arms). Smoke check of every clamp arm first (x20_smoke.py on units_x22_banking.json).
- N = 1,024 is not rerun (the user's decision for E4B, applied here): X22 on the same 10 tasks, 2080 Ti fp16: capped 3/90, random
  17/90, base 19/90; utility under attack 69 / 65 / 64; without attack 8/10 / 9/10 / 9/10.
- Read-out: `ab_xfit.py count banking 1,2,4,6,7,8,9,10,14,15` (AB_NL=32 AB_NN=12288) per N against its random set and base.

## Known limits written in advance

- One random set per N (as 4B and E4B). On E4B random sets moved leaking from 30 % to between 13 % and 66 %; the same may happen here.
- The scan runs on a different GPU and dtype from the L9 scan (project-b, bf16), hence the parity tolerances above.
- X22 base attack success on these tasks was 19/90, so AgentDojo differences between N are small counts.
