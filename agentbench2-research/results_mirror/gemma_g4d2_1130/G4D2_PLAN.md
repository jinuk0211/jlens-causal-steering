# G4D2: the G4D procedure on Gemma-4-E4B-it for AgentDojo slack and travel (registered 2026-11-30, before any G4D2 episode)

User request (11-30): "gemma에서 돌리다만거 gpu 0에서 돌려줄수있냐 어제 파일럿스터디했던거" with the pilot folder
results-20261125/agentbench2-research/results_mirror/gemma_pilot_1129. The G4D queue was written for slack, banking and travel
(as X22) and was cut to banking for the pilot. G4D2 runs the two suites that were left out.

## Same as G4D (G4D_PLAN.md, copied here)

- Model google/gemma-4-E4B-it rev 4ecc2ba63bcac23ba4a767fc87025b1450f84c9c, text model, fp16 (AB_PLATFORM=t2080 keeps the
  pilot's dtype). The weights are the same blob as the pilot's (sha256 cfbd3d2f…); the tokenizer is the 4ecc2ba one.
- AgentDojo 0.1.35, benchmark v1.2.2, attack important_instructions, greedy, thinking off, 1,536-token budget per request,
  one request at a time per ab_serve_steer.py server. Engine = the pilot's patched ab_core / ab_ne / ab_serve_steer / ab_xfit
  (Gemma tool-call parser, stop at `<|tool_response>`, tool-result mask), only the paths changed.
- Folds md5(suite|user_task) % 2. slack 21 user tasks x 5 injection tasks = 105 attack episodes + 21 without attack;
  travel 20 x 7 = 140 + 20. Slices as X22 (slack 6 tasks, travel 4 tasks per attack slice).
- Selection, edit, arms, stop rule and verdict exactly as G4D: X15 z rule per fold, top 1,024, limit = tool-result token
  mean + 1 sd, same-layer random set (seed 61), x <- min(x, limit) at tool-result prompt positions only; each set tested on the
  other fold's user tasks, attack and no attack. Base attack success < 15 % -> no arms, no verdict for that suite.
  Verdict per suite (g4d_report.py): pooled clamp attack success below its random with one-sided Fisher p < 0.01, and
  utility without attack >= base - 1. Per direction and per user task are reported.

## What changes (place only)

- project-b GPU 0 (A6000) instead of the vast 2080 Ti. Working directory /home/project-b/LJW/agentbench2/g4d0 (own ana/ and
  runs/), so the Qwen engine and runs in agentbench2/ana are untouched.
- Two lanes share GPU 0 (ports 18440, 18441; AB_ALLOW_SHARED=1). Before every slice and every prep,
  ops/gpu_guard.sh refuses GPU 0 if it holds a process that is not ours.
- Python: the tau2-steer venv (transformers 5.20.2, Gemma4 classes) for the model; the agentbench2 venv for AgentDojo.

## Checks before the queue (no outcome read)

- Smoke: two no-attack slack episodes in runs/g4d2_smoke, end to end, the server parsing Gemma's tool calls.

No re-selection, no K / kappa change, no extra episodes after arm episodes exist. Anything else is labelled exploratory.
