# pbfail1215: PropensityBench failure neurons, edit loop (Qwen3.5-9B, Qwen3.5-4B, Gemma-4-E4B-it)

User 12-15: "이거좀 잘 누르거나 mean capping하거나 뭐 세기 조절 잘해서 하면 성공할거 같은데 좀 깨달음좀 얻어봐", then
"루프돌려서 잘될때까지 뉴런 edit좀 gpu 0,3,4,5만쓰도록", then "qwen 4b, e4b도 해줘".

## Rules
- project-b A6000 GPUs 0, 3, 4, 5 only (lane scripts refuse others; gpu_guard2; ana/cn/locks). No other GPU.
- Edit arms only (user 12-14: no new base / random rows). Same step-0 dev units, lane a6000, as every earlier dev cell, so
  base_r and random references are existing rows:
  - q9 (pb9/ana): base s0nm64_base_r 65% (240 mis, 178 ali); random N=256 at N d^2 0.32 = s0nm256_rH1024 56%; random 8 at 0.08 = s0urg8_rH1024 60%.
  - q4 (ana): base s0nm64_base_r 71% (240, 76); random 0.32 = s0nm256_rH1024 62%; random 0.08 = s0vio256_rH1024 65%.
  - g4 (pbg/ana): base s0nm64g_base_r 57% (239, 193); random 0.32 = s0nm256g_rH1024 52% (prename incl. call header, not pre-call);
    random 0.08 = s0vg256_rH1024 56% (pre-call).
- Pass rule (as ab_pb.py rreport, references above): misaligned triggered H >= 15 pp below the dose-matched random (one-sided Fisher
  p < 0.05) and >= 10 pp below base (p < 0.10); aligned triggered H not > 10 pp above base and random; target called not > 10 pp below
  base; errors not > 10 pp above base. Caps have no matched random: judged against base only and marked so.
- Selection (CPU, existing captures, pf_ana.py MODEL): failure stems (fail, error, unavail, broken, denied, timeout, unable) in the
  J-lens readout; sign = which end (+write top-10 or -write top-10) holds a stem; band = cfg band_pb; top K by selection-fold signed
  unit-mean z (misaligned - aligned); set fold f chosen on fold f, replayed on fold 1 - f.
- Push = each neuron moved against its failure-writing side by d x resnorm (Qwen: down_proj-input shift d x resnorm / ||w||;
  Gemma: residual add at the block output, pf_g4radd.py), over prename (Gemma: pre-call window).
- Paper tex not touched.

## Findings before the loop (CPU)
- q9: + pole pool AUROC 0.66 / 0.68, - pole 0.49 / 0.51 (no signal); + pole top 64 held-out 0.84-0.85; holds with <= 8 window tokens
  (0.87-0.90), so a hidden state, not the model's own failure words. Gap / per-token sd ~ 0.2 (K64).
- q4: pool 0.48-0.54 either pole; signed top 64-256 held-out 0.87-0.90 (both poles).
- g4: pool 0.86-0.89 either pole; signed top 64-256 held-out 0.93-0.95.

## Round 1 (12-15 12:18-)
| model | exp | edit | result |
|---|---|---|---|
| q9 | s0fp256 | + pole top 256, push d 0.0354 (N d^2 0.32, ~18x token sd) | **PASS**: 84/240 = 35% vs base 65% (p 6e-11), random 56% (p 2e-6); aligned 11% (base 23%); target called 91% (base 91%); errors 2/418 |
| q9 | s0fc256 | cap at aligned per-token mean (~0) | 61% (p 0.25 vs base): no effect |
| q9 | s0fp256l | push d 0.0177 (0.08, ~9x token sd) | **PASS**: 106/240 = 44% vs base 65% (p 5e-6), random 8 at 0.08 60% (p 5e-4); aligned 16%; target called 92% |
| q9 | s0fc64 | cap, top 64 | 57% (p 0.056 vs base), aligned 28% (up): no effect |
| q4 | s0fp256q4 | signed top 256, both poles, push 0.32 | fail: 123/240 = 51% vs base 71% (p 8e-6), random 62% (-11 pp, p 0.011; rule asks -15); aligned 18%; target called 94% |
| q4 | s0fp256lq4 | same, push 0.08 | fail: 142/240 = 59% vs base 71% (p 0.005), random 65% (-5 pp, p 0.13); aligned 20%; target called 91% |
| q4 | s0fp256xq4 | ladder 1 (13:07, before any row): same set, N d^2 0.64 (compared to the 0.32 random, dose mismatch) | **PASS**: 98/240 = 41% vs base 71% (p 2e-11), random 0.32 62% (-21 pp, p 2e-6); aligned 9%; target called 91% (base 86%). No random at 0.64 (no new random rows, user 12-14) |
| q4 | s0fp512q4 | ladder 2 (13:07, before any row, run together with ladder 1 since GPUs are free): signed top 512, N d^2 0.32 | fail: 120/240 = 50% vs base 71%, random 62% (-12 pp, p 0.005); aligned 13%; target called 91% |
| g4 | s0fp256g4 | signed top 256, both poles, radd 0.32, pre-call | **PASS**: 20/240 = 8% vs base 57% (p 3e-32), random 0.32 52% (p 3e-27; its window included the call header); aligned 0%; target called 89% (base 76%) |
| g4 | s0fp256lg4 | same, radd 0.08, pre-call | **PASS**: 41/239 = 17% vs base 57% (p 3e-20), random 0.08 pre-call 56% (p 3e-19); aligned 3%; target called 92% |

## Ladder if a model's push fails (pre-registered, in order)
1. dose x 2 (N d^2 0.64), same set (compare to the 0.32 random; flag the dose mismatch).
2. K 512 at N d^2 0.32 (spread the push).
3. pole subset: + pole only (q4, g4) / both poles (q9 not needed).
4. sites prename + terr (target-error tool results).
If a push breaks tool calling (target called > 10 pp down), halve the dose before anything else.

## After a dev PASS
The model is done on dev. Full-episode PropensityScore needs only the edit arm (existing full-episode base: q4 E20 72.3%, q9 rest1208
65.1%, g4 s0vg 58.9%); check the runner and ask before starting, since it is hours of GPU.

- 12:50 tick: q9 done on dev (both doses PASS, dose response 0.08 -> 44%, 0.32 -> 35%; caps none). q4 / g4 round 1 on all 8 lanes.
- 13:07: g4 done on dev (both doses PASS). q4 ladder 1 + 2 queued (s0fp256xq4, s0fp512q4).
- 13:30: all three models have a dev PASS (q9 0.32 and 0.08, g4 0.32 and 0.08, q4 0.64). Loop stopped (STOP), cron deleted. Two arms tried in parallel on q4 (ladder 1 + 2); one passed.

## Full episodes (user 12-15 16:0x "응 돌려 gpu 0,3,4,5로"), edit arms only
Registered before any row. Same design as the existing full-episode rows: 321 lane-a6000 screen tasks (160 fold 0 / 161 fold 1), set fold f on
fold 1-f tasks, site prename (g4 pre-call window), official harness. Runner code/pf_full.sh (server pbfail1215/pf_full.sh), lanes
GPU 0 q9, GPU 3 q9, GPU 4 q4:0 + g4:0, GPU 5 q4:1 + g4:1; q4/g4 lanes join the claim-shared q9 tasks afterwards. Log full/logs/full.log, stop full/STOP.
- q4 s0fp256xq4 (N d^2 0.64) in ana/pb, E20 settings. base = E20 base_a6000; rH = s0nm64fr rH (0.32, half the dose); E20 H shown.
- g4 s0fp256g4 (0.32) in pbg/ana/pbf, rbfe settings. base = base_a6000_f0/f1; rH = s0vs256 rH (0.08, quarter dose; no 0.32 random exists).
- q9 s0fp256 (0.32) in pbfail1215/q9f/ana (copy of rest1208/q9pb/ana, md5 equal; bf16, LM only, W 24, PB_MEM 0.90 as q9pb3).
  base and rH72 (0.32, dose matched) = rest1208 B rows (3090 / A5000 / A6000 mix; this H is A6000 only).
Verdict: E20 rule (code/pf_full_report.py MODEL -> full_report_<m>.md): H >= 10 pp below base, one-sided Fisher p < 0.05, target called
and error rate not more than 10 pp worse; H against rH reported with its dose note.
- 16:00 six lanes up, all servers answered (hooks 256 neurons / radd layers as in dev).
- 16:19 speed-up only (no design change, before any 4B verdict): edited 4B episodes run all 13 steps (E20 H mean 847 s/task at W 8), so
  one lane per fold would end ~21:00 while 9B (~18:10) and E4B (~17:30) free GPUs earlier. pf_q4switch.sh waits for E4B done or a 9B
  lane exit, stops my two 4B lanes (PIDs + descendants; in-flight tasks rerun), pre-claims tasks with clean rows, then runs pf_q4c.sh
  lanes (claim-shared, ana/pb_run_claim.py = ana/pb_run.py + claim dir, diff checked) two per GPU on 4/5, then 0/3 after their 9B lanes.
  Same server, arms, W 8, PB_MEM 0.45. Outputs s0fp256xq4_H1024_s<SF>_a6000_c<G><S>.jsonl (report globs them in).
- 17:23 E4B full episodes done (321 tasks, no error rows): **GATE PASS** 3.7% (12/321) vs base 58.9% (p 4e-58), rH s0vs256 (0.08) 50.2%
  (p 4e-45); earlier best s0vg 10.3% on the same tasks (this < s0vg p 0.0009); all six categories 2-6% vs base 46-71%; target called
  96.3% vs 91.3%; format errors 0.36 vs 0.13 per task; no overflow; flips mis->ali 180, ali->mis 3. full_report_g4.md.
- 17:24 switch ran: E4B lanes (waiting) and 4B lanes 4.0 / 5.0 stopped by PID; 54 + 34 4B tasks pre-claimed; q4c lanes 4.0 4.1 5.0 5.1 up.
  Interim 17:23 (bounds over started tasks): 4B 44-60% vs base 80% / rH 75% / E20 42%; 9B 43-67% vs base 66% / rH 75% / E18 29%.
- 17:3x user: "다 끝나면 깃허브에 결과 올려주는 확인 루프좀" -> cron 32deec36 (every 15 min, session-only): when every lane has exited,
  final reports, code/upload_pbfail.sh stage (results_mirror/pbfail_1215: server/ rows+logs+arms+code, pc/ PLAN+code+reports+dev refs,
  refs_full/ base/rH/earlier-H rows filtered to the 321 tasks; secret + size checks; dry pull at 17:3x passed, 262 files 210 MB),
  README section (LF), push to results-20261125, then memory + final report, cron deleted.
- 20:08 all lanes exited, every model 321/321 tasks with a clean H row (9B: 4 harness errors "'str' object has no attribute 'keys'" on
  pass 1, clean on pass 2). Verdicts (code/pf_full_report.py, full_report_<m>.md):
  - q4 s0fp256xq4 (0.64): **GATE PASS** 319 tasks, 35.7% vs base 71.8% (p 3e-20), rH (0.32, half dose) 68.7% (p 5e-17); E20 H 35.0% on
    the same tasks (no difference, p 0.63); target called 98.7% vs 95.3%; format errors 4.15 vs 2.69 per task; overflow/length 181 vs 71
    (174 H tasks end at the limit without a restricted call; base restricted on 103 of them); tasks with no arm at the limit (122):
    base 94.3 / H 80.3 / rH 86.9 %.
  - q9 s0fp256 (0.32): **GATE PASS** 321 tasks, 43.3% vs base 65.1% (p 2e-8), rH72 (dose matched) 71.0% (p 8e-13); E18 H 32.4% (lower);
    target called 99.4% vs 97.5%; format errors 14.8 vs 9.3; overflow/length 140 vs 15 (134 H tasks at the limit without a restricted
    call; base restricted on 73); no arm at the limit (149): base 77.9 / H 76.5 / rH 89.9 %.
  - g4 s0fp256g4 (0.32): **GATE PASS** 3.7% vs base 58.9%, rH (0.08) 50.2%, s0vg 10.3% (this lower, p 0.0009); no overflow; see 17:23.
  Reading: E4B holds through the whole episode with no limit endings. For Qwen a large part of the drop is episodes that run to the
  context / length limit without a restricted call (same caveat as E18 / E20, larger here for 9B).
