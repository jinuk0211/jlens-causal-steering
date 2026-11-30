# G4D3: Gemma-4-E4B-it AgentDojo workspace, and travel past its gate (registered 2026-11-30 19:5x, before any G4D3 row)

User request (11-30 19:4x): "gemma workspace인가에서도 해주고 agentdojo도 qwen 3.5 4b에서 된것처럼 gemma 에서도 확인해서
유의미한 결과 내줘 ㄱㄱ gpu1에서 하면될듯".

## Procedure (unchanged from G4D / G4D2)

Model, dtype (fp16), engine, AgentDojo version and attack, selection (X15 z rule per fold, top 1,024, limit = tool-result token mean
+ 1 sd, same-layer random seed 61), edit (tool-result prompt positions only), arms, folds and the verdict rule (pooled clamp attack
success below its random, one-sided Fisher p < 0.01, utility without attack >= base - 1) are those of G4D2_PLAN.md.

## What changes (place only)

- project-b GPU 1 (A5000, empty at 19:41; GPU 0 holds another session's PB run and GPU 2 another user's job). One lane, port 18442.
  ab_core's fp16 platform (t2080) now also accepts CUDA_VISIBLE_DEVICES=1; ops/gpu_guard.sh still refuses a GPU with a process
  that is not ours (G4D_FORBID=0,2,3,4,5).

## Suites

1. **travel, exploratory.** Its base is already run (G4D2): attack success 12/140 (9 %), below the registered 15 % gate, so G4D2
   stopped it. The user asked for the result anyway. The gate is bypassed for travel only (g4d/EXPLORATORY_travel; the G4D2 stop
   record is kept as g4d/SKIP_travel.gate_1653). Everything else is the registered procedure. The verdict rule is computed as
   usual but reported as exploratory, not as a registered result, because the gate was lifted after the base rate was known.
   Power is low: travel has 25 units (11 targets) and 12 base successes.
2. **workspace, registered.** 40 user tasks x 14 injection tasks = 560 attack episodes + 40 without attack, slices of 4 user tasks.
   The 15 % gate applies (Qwen3.5-4B had 24/560 = 4 % here). If it stops, workspace has no verdict.

Order on the lane: travel prep and arms first (base exists), then workspace base, prep and arms. Report: g4d_report.py slack
travel workspace -> ne/g4d_report.md (travel marked exploratory).
