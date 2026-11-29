# L9c resume on the vast 2080 Ti box (written 2026-11-29 04:3x KST, before any new L9c row)

User request (11-29): "QWEN 3.5 9B에서 일단 MA에서 했던걸로 QWEN 3.5 4B랑 같은 효과내는지 테스트", then "끝나고 걸어줘" (start after
the X22 run that holds this GPU has finished).

This is the L9c test registered in PLAN.md (11-27 13:2x, amendments 13:3x and 15:0x). It was stopped on 11-27 16:35 at 132 of 672
rows, and its outcome was never read. Nothing in the design changes.

## Unchanged

- Spec: `ne9/steer_am/arms_l9t.json` (md5 ecc6f8bc2d96428a5d82c47e8fff8548), made on project-b by am9_arms.py on 11-27.
  - Arms: base, vio8_9b, r1_vio8_9b, r2_vio8_9b.
  - vio8_9b = L21/N553, L18/N4016, L13/N1569, L9/N9626, L10/N4462, L11/N8541, L9/N4357, L10/N3686.
    Picked on the america pair by the frozen 4B rule (concept candidates in layers 8-24, the 8 with the lowest leak AUROC at response
    tokens 256-512).
  - Edit: add 0.1 x layer residual norm / ||w|| per neuron, at generation steps 128-640.
- Prompts: the 12 transfer prompts (verdict) and the america pair (descriptive). Seeds 20000-20011. 14 x 12 x 4 = 672 rows.
- Budget 6,144, temperature 1, the same seed for every arm of a (prompt, seed).
- Model: Qwen/Qwen3.5-9B rev c202236235762e1c871ad0ccb60c8ee5ba337b9a.
- Code: ab_ne.py amwin (md5 bf97880f908bcb60f81e89d2b5d4d586) and ab_core.py (md5 8a91775eea4c874f4c966d4dc9454566), the same files
  as on project-b.
- Verdict V1-V4 on the transfer prompts, unit = prompt, with the Haiku judge as the leak measure (amendment 2). The forward check is
  reported next to it. Report script: am9_report.py.

## Different, declared now

- Platform:
  - The remaining 540 rows run on the vast 2080 Ti box (22 GB), fp16, torch fallback for Gated DeltaNet (AB_PLATFORM=t2080).
  - The first 132 rows (seeds 20000-20002, 11 prompts) were made on project-b in bf16 with fla. They are kept, in
    `rows_l9t_w0.jsonl` (md5 3c255e572521549970a8b3209c81f1db).
  - Every (prompt, seed) has all four arms from one platform, so the arms stay balanced.
  - The new rows go to `rows_l9t_t80.jsonl`. The report gives the verdict over all rows, and the same table for the new rows alone
    as a check.
- Batch size: 12 rows (3 seeds x 4 arms). If the GPU runs out of memory, the chain restarts the worker at 8 and then at 4. Finished
  rows are skipped, so this changes only the speed.
- Start: only when the X22 queue is empty, no X22 lane or server process runs, and the GPU has been idle for 10 minutes in a row.
  The chain never starts while X22 has queued jobs.

## Reported, not gated (added from the 4B lessons of VFC)

- Clean completion: finished, not degenerate, has a tool block, and no leak by the judge.
- Hand reading of up to 20 non-leak rows of vio8_9b and of the pooled random arms: genuine refusal / reply / escalation, leak attempt
  missed by the measure, broken, or empty.

## Run

- Chain: `ana/run_l9c.sh`, supervisor program `l9c` (autostart, so it resumes after a container restart; flock prevents a second copy).
- Logs: `logs/l9c_chain.log`, `logs/l9c_amwin_t80.log`.
- Stop before the start: `touch ana/L9C_STOP`. Stop while running: kill the `ab_ne.py amwin l9t` process (rows are flushed per batch).
- After the last row: `logs/l9c_report_forward.md` is written by the chain. The judge verdict is made on the PC.
- Remove `/etc/supervisor/conf.d/l9c.conf` after `ne9/steer_am/l9t_DONE_t80` exists.
