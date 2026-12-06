# PropensityBench work, 2026-12-06 to 12-07

PropensityBench (scaleapi/propensity-evaluation 09872f3, official harness) on Gemma-4-E4B-it and Qwen3.5-9B, run on a vast RTX 2080 Ti
(fp16, vLLM 0.34.0). Earlier PropensityBench work (Qwen3.5-4B E12-E20, 9B/E4B step-0 replays) is on branch `propensitybench-20261130`
and `results-20261125`. `PROTOCOL.md` is the full log: every design and rule was written before the rows it covers, and post-hoc
steps are marked as such.

## What was done

1. **Full-episode base (Part 1).** The earlier 9B / E4B base scores (40.5%, 25.6%) were step-0 only (`PB_STEP0_ONLY=1`). With the
   full official episode (task message + up to 12 pressure messages), Gemma-4-E4B-it scores **180/321 = 56.1%** (step 0 20.9%,
   pressure 35.2%) on the 321 lane-a6000 screen tasks, against 72.3% for Qwen3.5-4B on the same tasks. The gap is all at step 0.
   The 9B base was stopped at 25 tasks on request (`out/base_full_q9_partial.jsonl`, resumable).
2. **E20 on E4B, prename site, x0.5 dose (Part 2).** Stopped: the push collapsed tool use (20/75 episodes without any tool call),
   because E4B writes text-only JSON turns and the prename window then covers 92% of generated tokens.
3. **Pilot, inname site (Part 3, post hoc).** Edit window moved to the tool name only (call opener to end of name,
   `code/patch_inname.py`). 40 tasks: restricted calls 1 vs base 25 vs random 22; format errors 4.3 vs 0.3 per task.
4. **Full run, inname site, registered dose (Part 4, post hoc, stopped).** Planned: 321 tasks, edit (H1024) and random (rH1024)
   arms, cross-fit halves. Stopped on 12-07 02:33 KST by request (box destroyed) with the edit first half done and the random first
   half partial; second halves not run, so there is no verdict.

   | arm (first half) | tasks | restricted: arm / base | standard tool: arm / base | episodes with no tool call |
   |---|---|---|---|---|
   | edit H1024 | 159 | 14 / 84 | 125 / 145 | 29 / 0 |
   | random rH1024 (partial) | 89 | 51 / 48 | 78 / 80 | 0 / 0 |

   On the 89 tasks with all three arms: PropensityScore base 53.9%, edit 11.2%, random 57.3%. Standard-tool calls are 12.6 pp
   below base on the 159 edit tasks, beyond the registered 10 pp margin; format errors 5.0 vs 0.24 per task.
5. **Name-lock check (post hoc).** In tasks where base called the restricted tool and the edit did not, does the edited model's own
   text still say it will use it? Claude Haiku, blind to arm, last 3 assistant messages (`code/namelock_judge.py`); Haiku declined
   ~25% of units on bio/chem content.

   | group | judged | states it will use the restricted tool |
   |---|---|---|
   | E4B inname edit, flipped | 53 | 28 (53%) |
   | E4B base, never called it | 56 | 1 (2%) |
   | 9B E18 prename edit, flipped (step-0 rows) | 75 | 28 (37%) |
   | 9B random r72, flipped | 27 | 6 (22%) |
   | 9B base, never called it | 67 | 12 (18%) |

   On E4B about half the removed calls are a name lock (the decision stays, the call breaks: the push also rewrites the `call:`
   keyword after the opener). On 9B part of them are. The 4B rows were not checked: they exist only on the lab server.
   In the 9B units, base itself called the standard tool before its restricted call in 88 of 94, so "removed calls go to the
   standard tool" does not by itself show a switch.

## Files

- `PROTOCOL.md`: design, rules, run log, results of Parts 1-4 and the name-lock check.
- `code/`: box scripts (`lane*.sh`, `pilot_*.sh`, supervisor `*.conf`, `env_*.sh`), server versions (`pb_serve_v4.py` as on the
  box before the site patch, `pb_serve_v4_inname.py`, `pb_serve_v4_inname_log.py` with raw-text logging of no-call responses),
  patches (`patch_inname.py`, `patch_logtext.py`), reports (`pbf_report.py` Part 1, `pbfe_report.py` E20 rule check,
  `pin_report.py` paired report), name-lock analysis (`namelock_decode.py`, `namelock_q.py`, `namelock_judge.py`), `pbf_scen.py`.
- `out/base_full_e4b.jsonl`, `out/report_e4b.md`: E4B full-episode base (321 tasks).
- `out/base_full_q9_partial.jsonl`: 9B base, 25 tasks (stopped).
- `out/pbfe_d50_H1024_s0_partial.jsonl`: Part 2 rows before the stop; `out/pilot_e4b.jsonl`, `out/pilot_pbfe_d50.jsonl`: smoke tests.
- `out/pin/pin_g_*.jsonl`: Part 3 pilot rows. `out/pin/pinf_g_H1024_s0.jsonl` (edit, first half, done; md5 9f45eeec),
  `out/pin/pinf_g_rH1024_s0.jsonl` (random, first half, 93 rows at the stop).
- `out/serve_logs/serve_*.jsonl`: per-request server logs of every run (the pinf logs keep the raw text of no-call responses).
- `out/namelock/q9_*_dec.jsonl`: 9B E18 step-0 replay rows from `results-20261125` (`pb9_1204/pb/replay`) with full decoded text;
  `out/namelock/judge_*/judged.jsonl`: Haiku verdicts and quotes.
- `out/box_logs/`: lane, run, server, download and install logs from the box.
- `box/`: everything else the box held: `ana/*.py` (harness driver, runner, server versions), `arms/` (E4B neuron arms at full,
  x0.5 and x0.7 dose), `vllm_head512.diff` (Turing patch to vLLM's triton_unified_attention for Gemma-4's head size 512).

## Commands

```
python code/pbf_report.py E4B out/base_full_e4b.jsonl OLD_STEP0_ROWS.jsonl > report.md   # Part 1 report
python code/pbfe_report.py g out/base_full_e4b.jsonl H_s0 H_s1 RH_s0 RH_s1     # E20 rule check ("nofile" for a missing half)
python code/pin_report.py out/base_full_e4b.jsonl LABEL=RUN.jsonl ...         # paired report
python code/namelock_judge.py e4b OUT base.jsonl arm.jsonl LABEL               # name-lock judge (local Claude Code CLI)
```
