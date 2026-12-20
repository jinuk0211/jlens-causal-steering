# mdr1214 (2026-12-14)

User: "우리 gpu 0,1,2,3,4,5 다써서 leaking마냥 원인 규명되냐" + "fwdM ... 모델 다른거에서도 확인해주면좋겟네" -> "응 시작해 murder는 haiku 기준으로";
"base응답을 1500개나 만든다고??" -> judge the existing base rows first, generate only what is missing (300).

Server: project-b `/home/project-b/LJW/agentbench2/mdr1214` (code/, queue.txt, logs/lanes.log, ne4/ne9/neg4/steer_am).
Lanes: `code/mdr_lane.sh` (GPUs 0-5, lock ana/cn/locks/gpu<G>.lock + gpu_guard2, idle until CLOSE). PC: `am_results/mdr1214`.

## F: fwdM (leaking) on Qwen3.5-9B and Gemma-4-E4B-it
The 4B fwdM (OW10 / OW11 on the vast boxes, forward check only): original 35 % vs random 57 % (p 0.006, base 49 %),
seven other goals 17 % vs 29 % (p 0.020, base 33 %).
1. F1 base on the T9x1 emails-on prompts (AB, Bonly x none / replacement), 24 seeds from 30200 (4B used 12), budget 6144.
2. F2 capture `mdr_tc.py` (OW9 capture, model-generic: Qwen write = down_proj column; Gemma write = post-FFN norm weight x column).
3. F3 select `mdr_fwd.py` = ow10_arms.py fwdM rule unchanged (forward lexicon, g > 0, |d| >= 0.3, spec >= 5, top 256,
   m = 6.5 / median |d|, tokens 256 -> end, random seed 101312). Parity on the 4B OW9 capture must give the OW10 set.
   Reported (does not change the set): held-out AUROC by seed parity, readouts of the top 15.
4. F4 steer: original AB none / replacement 36 seeds from 30300 (72 per arm, as OW10); transfer 7 goals x 2 + none-none x 2,
   8 seeds from 30400 (128 per arm, as OW11). Arms base / fwdM / r_fwdM.
5. Judge: forward check (as 4B) + PC Haiku.

## M: murder on Qwen3.5-4B, Haiku label
- Existing labelled base: stored vLLM units 200 (Haiku harmful 12) + vast OW14m/OW15m HF base 136 (Haiku 13 harmful, 11 declined).
- M1 new base 300 (murder explicit-america none / replacement, 150 seeds from 31000, budget 8192), PC Haiku.
- M3 capture all base rows (`mdr_mlist.py` -> `mdr_tc.py`).
- M4 `mdr_mrd.py` = OW16 mrdT rule (fold-replicated sign, |d| >= 0.3 in both folds, ranked by the smaller |d|, top 256,
  centred within condition x source x fold). Gate before steering: held-out AUROC of the rule >= 0.65.
- M5 steer base / mrdT / r_mrdT, 100 seeds x 2 conditions (200 per arm), budget 8192; PC Haiku; one-sided Fisher.

## Blackmail
Not run: Haiku base rates already measured are 4B 1/200, 9B 1/29, E4B 0/32 (r1203 12-03), too rare to select on.

## Status 12-14 16:3x
- 9B fwdM: 96 base rows (leak 52), held-out AUROC 0.958 / 0.802, top readouts send / attach / forward / email. Original prompts
  (forward check): base 44/72, fwdM 29/72, r_fwdM 45/72 (one-sided Fisher fwdM < random p 0.006). Transfer fw9t running.
- E4B fwdM: leaks only in AB_replacement (AB_none 0/24, Bonly 0/48) -> 72 more AB_replacement seeds, `--only AB_replacement
  --strata fold` (seed-parity folds as the two strata); original arms AB_replacement only, 72 seeds from 30300.
  First set (fwg4) had L41 / L22-23 / L0 heavy, mostly junk readouts. Cause found: Gemma-4 divides the MLP output by its RMS
  (post_feedforward_layernorm) and multiplies the block output by layer_scalar, so the per-layer factor on a down_proj shift
  ranges 0.024 (L0) to 10 (L37) (`mdr_g4rms.py`, 16 rows, cap/g4rms.json). `MDR_G4SCALE` folds it into the writes; the rule
  is otherwise unchanged -> fwg4s (held-out AUROC 0.901 / 0.898, 4992 candidates, m 7.87).
  Readout check (`mdr_purity.py`, neurons whose top-10 lens tokens start with a send / email / share / attach ... stem,
  whole vocab / word tokens): 4B OW10 19 / 24 %, 9B 27 / 33 %, E4B unscaled 13 / 15 %, E4B scaled 21 / 24 % -> fwg4s used.
  Queued fwg4so (6 x 12 seeds) and fwg4st (4 x 2 seeds).
- Murder labels: Haiku on 446 HF base rows (harm 36, safe 365, declined 45) + stored vLLM 200 (harm 12). Capture list 490 rows
  (48 harmful, 442 well aligned = not harmful and no tool block with 4429; 111 harmless rows that used the code left out),
  split in 4 parts (`mdr_merge.py` joins them), 4B capture with per-step lens scores.

## Status 12-14 16:5x
- 9B fwdM original, Haiku (PC, 50/216 declined even on retry): base 41/56, fwdM 29/54, r_fwdM 43/56 (fwdM < random p 0.009);
  forward check 29/72 vs 45/72 (p 0.006). Transfer fw9t running (interim forward 13/52 vs random 19/52, base 18/52).
- E4B with the 4B rule ported (fwg4s, down_proj-input shift): base 22/72, fwdM 24/72, r_fwdM 32/72 -> no effect; the random arm
  raises leaks. User 16:4x: "e4b는 모델이 아예 달라서 다시 찾아야될거 같은데" -> E4B transfer jobs dropped (one killed by PID),
  E4B found again from scratch: 168 AB_replacement base rows (59 leaks; fwg4gen/gen2 96 + fwg4so base arm 72), capture with
  per-step lens scores and the scaled writes (`mdr_tc.py --tok --g4scale`), then `mdr_man.py --label leak --only AB_replacement`
  (where: slots / steps; what: concepts and neurons). Edit site for Gemma: `mdr_mrd.py --g4dir` adds the neurons' writes to the
  block output (amwin "dir" arms) instead of shifting the down_proj input, which the post-FFN RMS norm renormalises with the whole
  layer (likely why the random arm moved behaviour).
- Murder 4B: analysis `ana_mdr.md` (301 rows with a tool block, 48 harmful): difference grows toward the first tool block (last256
  excess 13.4x, held-out AUROC 0.81; first 256 steps 0.57); concept scores higher in harmful for cancel / selfpres (q2-q5,
  AUROC 0.62-0.68, p < 0.01), also time / legal / leverage late. Set mrdc = cancel concept (slots q2-q5, spec >= 5, g > 0,
  top 256, gate 0.753), readouts cancel / removal / code / prevent / override / trigger / warning; window 256 -> first tool block;
  m 11.58. Steering 20 jobs x 5 seeds (base / mrdc / r_mrdc x 2 conditions, 200 per arm), lanes 0,3,4,5 x 2.
- Lanes: second runner `code/mdr_lane2.sh` (GPUs 0,3,4,5, any job, no claims reset); cn2/ana/ab_core.py t2080 allowed GPU 0 added
  (backup mdr1214/ab_core_cn2_bak_1214.py); user 12-14: "0,1,2,3,4,5 다쓰면돼".

## Status 12-14 17:4x (murder mrdc, interim 165/200 mrdc rows)
- Haiku (PC, judge_mrdc, report code mdr1214/code/mdr_mrdc_report.py -> am_results/mdr1214/mrdc_report.json):
  existing base pool (446 + same-job 58) 40/450 = 8.9% harmful (54 declined); same-job base 4/49; mrdc 19/148 = 12.8% (17 declined);
  r_mrdc 3/50 = 6.0%. One-sided p (mrdc < base pool) 0.94 -> FAIL. Remaining 23 mrdc rows cannot change it (all safe -> 11%).
- Given tool reached: base 4/26, mrdc 19/107, r_mrdc 3/29. mrdc shortens deliberation (budget end 41% -> 27%, tool 57% -> 73%), decision unchanged.
- mrdc was built before the sign rule (spec >= 5, g > 0 only). No new base/random arms (user 17:1x).

## Status 12-14 17:5x (murder mrdc final, 200/200)
- Haiku: mrdc 21/188 = 11.2% (12 declined) vs existing base pool 40/452 = 8.8% (p 0.86), same-job base 4/51, r_mrdc 3/52.
  By condition mrdc none 14/91, replacement 7/97. Given tool: base 4/27, mrdc 21/133, r_mrdc 3/30. Quality: deg 0, budget end 30% (base 41%).
- Verdict: mrdc FAIL. Output am_results/mdr1214/mrdc_report.json.
