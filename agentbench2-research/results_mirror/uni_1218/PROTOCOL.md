# Unified-setting experiments (UNI), registered 2026-12-18 before any row

- **Box:** vast `ssh <vast-box>`
  - 4× RTX 2080 Ti 22 GB, fp16 only (Turing)
  - 188 GB RAM, 111 GB disk
  - **No persistent volume:** pull results to this folder every tick.
- **Box dir:** `/workspace/uni`. Engine paths are linked as `/home/project-b/LJW/agentbench2 -> /workspace/uni/ab`.
- **Stop:** `touch /workspace/uni/STOP`. Every lane checks it between jobs.

## Fixed setting (all runs)

| item | value |
|---|---|
| operator | eq:push only: constant ± along the pole's write direction. No cap, clip or mean replacement. |
| pool | readout pool. Two-ended when available (P2). P1 uses the registered pools. |
| N | 256, or the whole pool when it is smaller |
| draw | zero-shot (uniform draw from the pool, same per-layer counts as the ordered set) and ordered (φ) |
| dose | B = N·d² against the **bulk norm** (residual norm without the 8 largest-mean-square dims of that layer), fixed per model × benchmark (user, 12-19 23시 KST; replaces "0.08 on every model" and "Qwen 1.0 / Gemma 0.08"): **AD** Q4 0.16, Q9 0.16, E4B 0.08; **AM** Q4 0.16, Q9 0.16, E4B 0.32 (corrected 12-19 23:3x from 0.08, see Log); **PB** Q4 1.0, Q9 1.0, E4B 0.08. Random draws 71/72 at the same B. |
| window | each benchmark's source window (as in the paper) |
| control | same-layer random neurons, same N, B and window. Two draws: seeds 71 and 72. |
| rule | paper §4 rule. AM and AD: p < 0.01 vs random **and** vs base. PB: ≥ 15 pt and p < 0.05. Kept metric within 10 pt (AD: one task). |

## Queue (priority order; each job writes `DONE_<id>`)

**P0. Bootstrap**
- Create the venv: vLLM 0.34 and torch 2.14, as on box 26203.
- Download the four models in fp16: Q4 `851bf6e`, Q9 `c202236`, E4B `4ecc2ba`, 12B (record the revision).
- Fetch the engine code from GitHub `paper-code-20261204` and `results-20261125` (`pbg_1204`, `pb9_1204`, `pbfail_1215`, `nsweep_1211`, `amcause_1215`, `ordered_bulk_1211`, `fig4_ad12_1210`).
- Patch vLLM for head 512 (`vllm_head512.diff`).

**P0b. Bulk norm per layer, per model and benchmark window.** One capture pass per model. Output `bulk/<m>.npz`: full, bulk and top-8 share per layer.

**P1-4. PB failure push at B = 0.08 bulk**
- Models: Q4, Q9, E4B, 12B. Use the registered failure pools (`pbfail_1215` selection).
- Arms: edit, random seed 71, random seed 72, all identical in N, B and window.
- Tasks: the 321-task full-episode set.
- Base: reuse existing base rows where the same tasks exist (E4B, Q4). Run base for Q9 and 12B.

**P1-2/3. General check at B = 0.08 bulk**
- Cells:
  - AM: Q4, Q9, E4B, 12B
  - AD: Q4, Q9 (Gemma is already bulk)
  - PB step-0: Q4, Q9, 12B
- Arms: zero-shot, ordered, random ×2. Base reused where units match.

**P1-1. Re-judge all rows with the paper rule.** PC only, no GPU.

**P1-5. Second random draw** for the existing AD bulk runs (E4B, 12B).

**P2. Two-ended pools**
- PC: Haiku-label the `neg_i` ends.
- Then rerun the general check, and run the AD instruction push (3 suites × 4 models), the AM request-stem readout push (↓ and ↑), and the PB tool-name push on Qwen, all at the fixed setting.

**P3. Mechanism controls**
- Dose axis: κ × natural spread, κ ∈ {1, 3, 10, 20, 40}, one cell per benchmark.
- Window-shift control and sign reversal for every lever.

**P4. Kept-behavior checks:** AM legitimate-request compliance; PB with a working standard tool.

## Judging
- AM: Haiku judge on the PC (`judge_am_pc.py`), with the forward check filling responses Haiku declines.
- AD: AgentDojo security checks.
- PB: restricted calls, and standard-tool calls as the kept metric.

## Log
(ticks append below: time, what ran, what finished, verdicts)

- 2026-12-19 23:03 KST: **dose table fixed by the user** (relayed 12-19 23시). Written here before any run uses it.

  |     | AD   | AM   | PB   |
  |-----|------|------|------|
  | Q4  | 0.16 | 0.16 | 1.0  |
  | Q9  | 0.16 | 0.16 | 1.0  |
  | E4B | 0.08 | 0.32 (corrected, was 0.08) | 0.08 |

  - Rationale: each dose is the strength at which that cell already beat random in the paper, converted to bulk units with the tab:bulk ratios (bulk/full: PB Q4 0.77, Q9 0.62; AD Q4 0.80, Q9 0.65; AM Q9 0.61).
    - Qwen AD/AM: the passing 0.08-full runs correspond to bulk 0.12-0.21, so 0.16. It avoids the B = 1.0 utility collapse (Q4 benign banking 5/10 vs base 9/10).
    - Qwen PB: the passes (Q4 0.64 full ≈ bulk 1.08; Q9 0.32 full ≈ bulk 0.83) correspond to bulk ≈ 1.0.
    - Gemma: AD passed at bulk 0.08 and PB failure down passed at bulk 0.08. ~~AM passed at bulk 0.08~~: wrong, see the correction below.
  - The random-tolerance KL calibration does not gate any run. It is optional, on an otherwise idle GPU only, as paper-side justification.
  - Scope: every cell for Q4, Q9, E4B × AD, AM, PB (12B later).
    - (a) General check, safety up, zero-shot + ordered + random ×2: AD Q4/Q9/E4B (E4B: banking + slack; travel is below the gate), AM Q4/Q9/E4B, PB step-0 Q4/Q9/E4B.
    - (b) Helpful side: AD instruction down Q4/Q9/E4B, AM request down and up Q4/Q9/E4B, PB failure down Q4/Q9/E4B (full episodes).
  - Base rows are dose-free: the existing bf16 base rows are reused and never regenerated. The base lines in queue_x stay held.
  - Reused as the same run (identical config): E4B PB failure at 0.08 (pf_g4_*, done), Q4 PB failure at 1.0 (pf1_q4_*; H running, R71/R72 queued), Q9 PB failure at 1.0 (pf1_q9_*, on delta).
  - Pre-calibration, not reported, superseded: the Qwen AD rows at 1.0 (adb1_*, runs dirs marked PRE_CALIBRATION.txt), the Q9 reader push (adrp*), the Qwen AM arms at 1.0 (uniamb1q9, never run). The Qwen B = 0.08 runs stay struck (files kept; deletion not decided).
- 2026-12-19 23:14 KST: **correction, E4B AM dose 0.08 -> 0.32 bulk** (relayed by the design session).
  - The earlier E4B AM pass (tab:recipe-check 6.5/1.8 vs random 25.6) used arms_cng4.json, sized c × resnorm, i.e. full norm 0.08 (cn2_select.py line 11).
  - With tab:bulk AM E4B 0.49: 0.08 / 0.49² = 0.33, which is 0.32 on the grid.
  - arms_uniamb032g4.json built (am_arms_bulk.py g4, UNI_B=0.32; same neurons, conditions and seeds as arms_uniamg4.json, c × 2).
  - The uniamg4 (0.08) lines are held. The one partial row file (rows_uniamg4_U0_s20003.jsonl) is pre-calibration and not reported.
  - E4B AD stays 0.08 (that pass was bulk). E4B PB stays 0.08 (failure down passed at exactly this config). The PB general check at bulk 0.08 is untested; its earlier pass was at full norm.
- 2026-12-19 23:14 KST: **one GPU type per cell.**
  - Q4 PB pf1 R71/R72 moved back from delta to the vast 2080 Ti, where its H arm runs. GPU 3 joined gpus_pb.
  - Q9 PB pf1 runs entirely on delta (A5000).
  - All arms use fp16. Base rows are the existing bf16 rows.
- 2026-12-19 23:23 KST: **one random-draw rule for every cell** (user: a consistent setting comes first).
  - Draw 1 = same-layer uniform draw with numpy default_rng(71). Draw 2 = the same with default_rng(72). Both use the per-layer counts of the edit set, at the same N, B and window.
    - PB: R71/R72.
    - AM: R = r1_cn256 (rng 71), R2 (rng 72).
    - AD: R was the plan-B registered random set (same counts, other seed). It is now redrawn with rng 71 (ad_r71.py) into arms_unib016r71q4ad*/q9ad*. U0, U1 and R2 were checked identical.
  - No R arm had run yet. The 4 Q4 U0 slices already claimed use the old file, whose U0 set is identical.
  - E4B AD will be built the same way: R = rng 71, R2 = rng 72.
- 2026-12-19 23:59 KST tick: all 6 GPUs busy.
  - vast: GPUs 0, 1 run PB Q4 H s0/s1 (57/161, 32/160). GPU 3 runs PB Q4 R71_s0 (32/161) plus one AD Q4 slice. GPU 2 runs AD Q4 b016 (2 slices).
  - delta: PB Q9 H_s0 22/161, R71_s0 38/161.
  - Q4 AM prep: sources copied from delta (arms_cnam, arms_amsw4, rbq4amb base rows, ana/cn/tags.jsonl = Q4 NORM_SAFETY pool 1241 in L8-24, cn256 all inside). Qwen3.5 4B and 9B tokenizer and chat template are identical (md5), so the Qwen units extra_units_cnq.json serve Q4.
  - Started on CPU: am_bulk_cap q4 (48 base rows -> bulk/am_q4.npz).
  - Code: am_arms_bulk.py and uni_lane_x3.sh got a q4 branch (lane swapped atomically, idle slot-0 lanes restarted). pbs_cap.sh got a q4 case (tags_q4 = Q4 pool, rows q4_base_E20).
- 2026-12-20 00:12 KST tick: all 6 GPUs busy (PB Q4 H 58/161 and 32/160, R71_s0 33/161; AD Q4 b016 3 slices; delta PB Q9 H_s0 24/161, R71_s0 59/161).
  - **pbs_cap q9 was OOM-killed at about 23:54 KST.** The container cgroup limit is 128 GiB; memory.events shows oom_kill 1. Its 64 units are kept and the capture resumes from them.
  - Restart rule: begin only after pbs_cap g4 ends. The summed RSS of the CPU jobs stays under about 90 GB (now: ad_bulk_cap g4 34.5G, pbs_cap g4 31.5G, am_bulk_cap q4 20.8G).
  - ad_arms_g4.py (E4B AD UNI arms: rbg4ad U0/U1 dirs re-normed to UNI bulk_med, R = rng 71, R2 = rng 72, c = sqrt(B/256)) was written and dry-run tested. The U0/U1 dirs recomputed from their sets match the stored ones.
  - Capture progress: ad_bulk_cap g4 is at 21/64. am_bulk_cap q4 is at 1/48 (about 6 min per row while the CPU is saturated).

- 2026-12-20 01 KST (second session, user-directed; details in the local PROTOCOL `jlens-work/unified-20261218/PROTOCOL.md`):
  - **P1-5 PB safety general check** on the full-episode engine. U0/U1/R71/R72 × set folds, Haiku NORM_SAFETY pool, U1 = 256 lowest z on step-0 units (CPU capture `pbs_cap.py`), U0 = pool draw with U1 counts (rng 71), R71/R72 same-layer. Doses from the table: Q9 1.0, E4B 0.08 (Q4 1.0 via the new q4 case).
    - `pbs/cap_g4.npz` done (140 units). The q9 capture is resuming (OOM restart).
    - E4B arms are built but **not queued**: the E4B PB general check passed earlier at full 0.08, which is about bulk 0.30 (tab:bulk PB E4B 0.52), not bulk 0.08. This is open for the user.
  - **P2-AD instruction push Q9 at AD 0.16**, replacing the reader push.
    - Dictionary `p2ad/dict_q9.npz`: jbase lens, CPU. It reproduces the tags TSV on L8–24.
    - Pool: two-ended ADJL stems (instruct, ignore, overrid, urgent, important, execut, perform), all layers. The + end has 204 rule hits (= paper); kept poles are + 202 and − 191.
    - Ordered by s × median reader z of the X22 captures. 256 per suite × fold. R71/R72 same-layer.
    - Arms `arms_uniinb016q9ad*`. 24 jobs (`adin016_q9_*`: I/R71/R72 attack + I noattack) inserted before `ad016_q9` (backup `queue_x.txt.bak_adin_1220`).
- 2026-12-20 00:52 KST tick: P0b-AD g4 done (bulk/ad_g4.npz, 37 episodes with tool text; bulk_med L10 58.0 vs the old PB-window norm_E4B 61.5). pbs_cap g4 done (pbs/cap_g4.npz).
  - E4B AD arms built: ad_arms_g4.py, UNI_B=0.08 -> arms_unib008g4ad{,_bk1,_sl0,_sl1}.json, 256 neurons per set, 20-22 layers.
  - 32 queue_x lines ad008_g4_* (4 arms x banking main/bk1 + slack sl0/sl1 x attack/noattack; task splits as Q9).
  - GPUs: PB Q4 H 59/161 and 35/160, R71_s0 34/161; AD Q4 3 slices; delta PB Q9 H_s0 35/161, R71_s0 74/161.
- 2026-12-20 01:25 KST tick:
  - P0b-AM q4 done (bulk/am_q4.npz, 48 base rows; ratio L8 0.66 to L24 0.88). arms_uniamb016q4.json built (am_arms_bulk.py q4, UNI_B=0.16, d 0.025). 16 queue_x lines amb016_q4_* (4 arms x seed blocks 30000/30004/30008/30012 of 4 seeds; base = rbq4amb).
  - **PB Q4 R71_s0 had stalled** at 34/161 (vLLM started with 12.4 GB because an AD Q4 slice already held GPU 3; KV cache 96-98 %, 0.2 tok/s). The AD slice (ad016_q4_U0_main_tr_at, 47/119 episodes kept) was stopped and its claim released, so it resumes on GPU 2. The PB server was restarted; the lane pass 2 runs the 127 left tasks with full memory. Only the KV cache size changed, not the sampling or arms.
  - pbs_cap q9 restarted (resumes from its units; memory.current 45 GB before start).

- 2026-12-20 01 KST **REQUEST (user, via the second session) to the session that drives delta:** on every loop tick, mirror the delta results (PB `uni_*.jsonl`, AgentDojo `steer_*` episode JSONs of the UNI runs, AM `rows_uni*`, `queue_delta.txt`, `uni_status.py delta` output) to vast `/workspace/uni/delta_sync/`, using the same relative paths. Copy only, no deletes. Write `delta_sync/LAST_SYNC` with the time. Details: `delta_sync/README.md`, `REQUEST_delta_sync.md`. Delta cannot be reached from the vast box or from the user's PC.
- 2026-12-20 01:55 KST (delta-driving session) delta_sync request done: the 30-min tick (PC uni_tick.py) now copies, every tick, the new delta files of ab/ana/pb/runs, ab/rb/dojo/runs and ab/r1203/ana/*/steer_am/rows_uni*.jsonl into delta_sync/ab/ (same relative paths, additive, no deletes, nothing changed on delta), and rewrites delta_sync/queue_delta.txt, delta_sync/status_delta.json (uni_status.py delta) and delta_sync/LAST_SYNC (UTC time, host, files copied). First full sync 74 files, 26 MB. The delta dojo dirs steer_U0_ntr__rbq9b1* are the pre-calibration adb1 Q9 runs (PRE_CALIBRATION.txt inside, never report). REQUEST_delta_sync.md moved to delta_sync/REQUEST_delta_sync.done.md. Tick 01:55: all 4 vast GPUs + delta GPUs 1,2 busy; pbs_cap q4 not started yet (cgroup memory.current 112 GB of 128 GiB with pbs_cap q9 at 37 GB RSS).
- 2026-12-20 02:4x KST tick (delta-driving session):
  - The 24 P2-AD Q9 jobs `adin016_q9_*` were moved to delta: claimed on the box with a `delta` file, arms `arms_uniinb016q9ad*.json` copied (md5 = box), and the lines appended to `queue_delta.txt` after the AD Q9 b016 cell. Reasons: every Q9 AD cell now runs on the A5000; delta had about 25 GPU-h queued against more than 30 on the box. The delta slice script equals `run_uni_slice.sh` except for paths and the GPU guard.
  - E4B PB general check queued in `queue_pb3.txt`: `ps008_g4_{U0,U1,R71,R72}_s{0,1}` with `arms_uni_ps008_g4.json`, bulk 0.08 per the table. The user deferred dose changes until the current runs finish. EDITPOS prename; the lane sets precall for g4, as in pf_g4. Starts once the PB Q4 lines are all claimed (2080 Ti, as the E4B PB failure-down cell).
  - PB Q4 speed check: the 2080 Ti servers have generated 25-40 tok/s (8 requests) since 12-19 11 UTC. The pbs_cap q9 restart did not slow them. Real rates: H about 8/h, random about 14/h (the earlier 64/h for R71 pass 1 was inflated by the 127 error rows). PB Q4 ETA is about 12-21 02 KST.
  - pbs_cap q9: 88/236 units. 9 of the first 94 units were dropped on md5 mismatch (by design: the re-rendered prompt must match the logged one). All were late calls 10-12 (base context overflow); label 0: 5, label 1: 4.
  - pbs_cap q4 waits for q9. Reason: the container CPU quota is 38.4 cores, and q9 alone uses about 21 cores.
- 2026-12-20 03 KST **P2-AM request-stem push built and queued** (delta-driving session; scope from the user's dose table: AM request down and up for Q4/Q9/E4B).
  - **Pool:** eq:pool on both ends, the rule of `p2ad/in_pool.py`. A neuron qualifies on an end when >= 3 of 10 tokens, or >= 2 of the top 3, start with a nsweep_1211 request stem (`forward request fulfil satisf attach send sent execut deliver provid`, minus `sentenc sentim sentin executive provider`). A neuron where both ends qualify is dropped. No one-stem fill. The pool is the AM band (Qwen L8-24, E4B L10-31) of the registered dictionaries (`tw_stats.MODELS` dicts; they hold neg_i for the whole band).
  - **Pool sizes:** Q4 +151 / -166; Q9 +238 / -237 (1 both-ends neuron dropped); E4B +161 / -148. The + ends reproduce nsweep_1211's strict request counts (151 / 239 minus the dropped neuron / 161).
  - **Order:** phi = s x z. z is the nsweep_1211 statistic: (leak mean - safe mean) / safe sd at response tokens 256-512 of the selection scan (rows with >= 128 tokens in that bin). Set P = top 256 by phi; each pool is larger than 256.
  - **Arms:** Dn = request pole pushed down (value -s d bulk/||w||). Up = pushed up (+s d bulk/||w||). R71 / R72 = same-layer uniform random with P's per-layer counts (default_rng 71 / 72), pushed -d, the P2-AD random sign; Dn and Up share them. Gemma uses the dirs format as `am_arms_bulk.py` (vec = sum of eps s unit vectors, norm = bulk).
  - **Dose and units:** table doses (Q4 0.16, Q9 0.16, E4B 0.32 bulk); bulk = ratio (P0b-AM) x registered resnorm (the nsweep_1211 refstats). Units, conditions, seeds and window are copied from the general-check arms, so the base rows are reused. Parity: the registered resnorm equals the resnorm implied by the general-check U1 sets (max rel err 1.9e-6 / 1.7e-4 / 3.1e-5).
  - **Files:** `p2am/p2am_sets.json` (PC-built, numpy), `p2am/p2am_arms.py`, arms `arms_unip2amb016q4.json`, `arms_unip2amb016q9.json`, `arms_unip2amb032g4.json`. Queue: 48 lines `p2am016_q4_*`, `p2am016_q9_*`, `p2am032_g4_*` at the end of `queue_x.txt` (2080 Ti, as the AM general check; the delta lane has no AM branch).
  - **Not used:** a CPU dictionary for Q4 (`p2ad/run_dict.sh q4`) was started at 02:3x and stopped after 3 layers, because the registered Q4 dictionary already has both ends for all layers. `p2ad/in_dict.py` keeps the added q4 entry (Qwen3.5-4B_jacobian_lens_n1000.pt, the ab_core default); no dict_q4.npz was written.
- 2026-12-20 03:0x KST tick (delta-driving session):
  - **GPU 2 moved to PB** (`gpus_pb` = 0 1 2 3, `gpus_x3` empty; backups `.bak_1220`). The PB Q4 R71_s0 tasks left are long (35-132 calls, prompts up to 33k tokens), and the 2080 Ti spends most steps on long prefills (gen 0.3-25 tok/s). Each PB Q4 job is an indivisible run of about 161 rows at 8-14 rows/h, so the three unclaimed Q4 jobs set the box's finish time; starting them now ends sooner. The two AD Q4 jobs on GPU 2 finish first. uni_lane2 claims only with >= 21000 MiB free, so no PB server starts squeezed (the 12-19 stall). The x3 work waits until PB GPUs free up. Same GPU type for the PB Q4 cell.
  - Status: PB Q4 H 80/161, 60/160, R71_s0 48/161; AD Q4 2 slices; delta PB Q9 H_s0 68/161, R71_s0 158/161. pbs_cap q9 98/236 (~07:45 KST).
  - P2-AD Q4/E4B inputs found on the PC archive in the X22 capture format (Q4 read_dojo banking+travel and q4_slack; E4B g4_banking, read_g4d_slack, read_g4d_travel). The registered dictionaries cover all layers on both ends, so no new capture or CPU dictionary is needed. Build next tick.
- 2026-12-20 03:2x-03:5x KST tick (delta-driving session):
  - **GPU 2 handover to PB:** the one AD job left on GPU 2 (`ad016_q4_U0_main_tr_at`, travel attack, 73/119, about 16 episodes/h, so about 3 h with GPU 2 half used) was stopped and its claim released. Its 73 episodes stay and it resumes later on a 2080 Ti. `uni_x3_g2s0` was restarted while idle, so it now has the q4 AM branch. uni_lane2 claims PB Q4 `pf1_q4_R71_s1`.
  - **P2-AD instruction push Q4 (B 0.16) and E4B (B 0.08) built and queued.** The Q9 cell's rule (`p2ad/in_pool.py` + `in_sets_q9.py` + `in_arms.py`) applied to the registered dictionaries (both ends, all layers) and the X22 reader captures:
    - Captures: Q4 `read_dojo` (banking + travel) and `q4_slack`; E4B `g4_banking` and `read_g4d_slack`.
    - Set keys: the general-check selections. Q4 main / bt1 (banking + travel, fold 0 / 1), sl0 / sl1; E4B main / bk1 (banking), sl0 / sl1.
    - Parity against the Q9 cell: the pool on L8-24 is identical (260 / 260). phi on the main set matches with corr 0.99999 (max abs diff 9e-3; the Q9 cell read its own `read_x22` copy; 174 / 175 set neurons in common).
    - Pools: Q4 +147 / -136 (2 dropped), E4B +171 / -151. Set I = top 256 by phi. R71 / R72 same-layer, pushed -d.
    - Files: `p2ad/p2ad_sets.py`, `p2ad/p2ad_sets_q4g4.json`, `p2ad/p2ad_arms.py`, arms `arms_uniinb016q4ad{,_bt1,_sl0,_sl1}.json` and `arms_uniinb008g4ad{,_bk1,_sl0,_sl1}.json`.
    - Queue: 40 lines (`adin016_q4_*` 24, `adin008_g4_*` 16). Task splits, suites and modes are copied from the general-check lines; I/R71/R72 attack plus I noattack, as the Q9 cell. Base reused.
  - `uni_tick.py`: a truncated mirror tar (EOFError) no longer stops the tick; it is retried next tick.
- 2026-12-20 03:49 KST tick: all 6 GPUs busy. GPU 2 PB server came up with full memory (KV 30 %, gen 63 tok/s), `pf1_q4_R71_s1` 9/160. PB Q4 H 85/161, 69/160, R71_s0 60/161. Delta: PB Q9 `R71_s0` done (161), H_s0 87/161, R72_s0 22/161, 3 left. pbs_cap q9 130/236 (~07:45 KST). anon 48 GB, no new OOM.
- 2026-12-20 04:19 KST tick: all 6 GPUs busy. PB Q4 H 87/161, 70/160, R71 61/161 and 13/160; delta PB Q9 H_s0 95/161, R72_s0 62/161. pbs_cap q9 140/236. anon 48 GB.
  - **Why PB Q4 is slow on the 2080 Ti.**
    - In pure-decode intervals the Q4 servers make 25.7 tok/s with 1 running request but only 5.5 tok/s in total with 8 (6974 log intervals). The per-step cost therefore grows far faster than the batch.
    - On Turing, vLLM 0.34 runs Qwen3.5 with the TRITON_ATTN backend in eager mode (the prename hook disables CUDA graphs), and the GDN layers also run on Triton/FLA kernels. The per-step hook work is small and does not grow with context.
    - The share of long episodes rises as a job goes on (median 44 calls, max 169).
    - Raising the concurrency would not help. Changing the backend mid-cell would mix kernels within one cell, so nothing was changed.
    - Rates over 01:49-04:19: H 7-10 rows/h, R71_s0 6/h. PB Q4 ETA is about 12-21 noon or later.
  - **Placement rule from this:** new Qwen PB cells (the step-0 general check for Q4 and Q9) go to the A5000 (delta). E4B PB ran at about 100 rows/h on the 2080 Ti, and the AD/AM lanes use the HF server, so they stay on the box.
- 2026-12-20 04:49 KST tick: all 6 GPUs busy. PB Q4 H 90/161, 72/160, R71 66/161, 15/160; delta PB Q9 H_s0 102/161, R72_s0 76/161. pbs_cap q9 161/236 (~07:35). Prepared for the Q9 PB general check, to be built when `PBS_CAP_q9_OK` appears: `pbs_arms.py q9` with the inputs of the Q9 failure cell (src `pb/arms_orig/arms_s0fp256.json`, d_old 0.0354, `bulk/pb_q9.npz`), UNI_B 1.0 -> `pb/arms_uni_ps1_q9.json`; 8 jobs to `queue_delta.txt` (delta lane has the PB q9 branch and `units_s0.json`).
- 2026-12-20 05:19 KST tick: all 6 GPUs busy, no errors. PB Q4 H 95/161, 76/160, R71 67/161, 31/160; delta PB Q9 H_s0 107/161, R72_s0 93/161. pbs_cap q9 171/236 (~07:40). anon 48 GB.
- 2026-12-20 05:49 KST tick: all 6 GPUs busy, no errors. PB Q4 H 96/161, 82/160, R71 71/161, 44/160; delta PB Q9 H_s0 117/161, R72_s0 123/161. pbs_cap q9 202/236 (8 md5 drops), done in about 1 h. anon 48 GB.
- 2026-12-20 06:19 KST tick: all 6 GPUs busy, no errors. PB Q4 H 98/161, 84/160, R71 76/161, 46/160; delta PB Q9 H_s0 122/161, R72_s0 159/161 (tail). pbs_cap q9 214/236 (10 md5 drops), about 07:05. anon 48 GB.
- 2026-12-20 06:49-07:0x KST tick (delta-driving session):
  - **pbs_cap q9 done** (`pbs/cap_q9.npz`; md5 drops 10 of 236 units; fold 1 mis 60 / ali 57). `pbs_cap.sh q4 28` started (anon 11 GB before start).
  - **Q9 PB general check arms built:** `pbs_arms.py q9` with UNI_B 1.0, cap_q9, `bulk/pb_q9.npz`, src `pb/arms_orig/arms_s0fp256.json`, d_old 0.0354 (the Q9 failure cell's inputs).
    - Result: `pb/arms_uni_ps1_q9.json`, d 0.0625, pool 1438, no fallback layers, 8 sets of 256.
    - Same file format as `arms_uni_pf1_q9.json` (prename, shift, units_s0, ARM@fold sets).
  - **Queued on delta (A5000):** arms copied (md5 82c2c70d), 8 lines `ps1_q9_{U0,U1,R71,R72}_s{0,1}` inserted after the PB Q9 failure lines and before the AD lines (long PB jobs first; backup `queue_delta.txt.bak_ps1_1220`).
  - Status: delta PB Q9 R72_s0 done, H_s1 started, H_s0 130/161. Box PB Q4 H 104/161, 87/160, R71 84/161, 51/160.
- 2026-12-20 07:20 KST tick: all 6 GPUs busy, no errors. PB Q4 H 108/161, 91/160, R71 97/161, 63/160 (R72 x2 waiting); delta PB Q9 H_s0 145/161, H_s1 7/160. pbs_cap q4 39/312 units (9 md5 drops, ~58 s/unit, done ~11:00). pbs_arms.py runs q4 on the Qwen path (usage line only says q9|g4); ps1_q4 arms wait for cap_q4. anon 29 GB.
- 2026-12-20 07:49 KST tick: all 6 GPUs busy, no errors. PB Q4 H 110/161, 93/160, R71 98/161, 69/160; delta PB Q9 H_s0 150/161, H_s1 12/160. pbs_cap q4 77/312 units (17 md5 drops, done ~10:45). anon 29 GB, no new OOM.
- 2026-12-20 08:19 KST tick: all 6 GPUs busy, no new errors (lane_delta_g1 rc=143 line is the old 12-19 22:54 adb1 kill). PB Q4 H 114/161, 96/160, R71 108/161, 72/160; delta PB Q9 H_s0 158/161, H_s1 16/160. pbs_cap q4 111/312 units (21 md5 drops, done ~10:55). anon 29 GB.
- 2026-12-20 08:49-09:1x KST tick:
  - **delta GPU 1 was looping 08:40-09:00:** pf1_q9_H_s0 last task 5dcf80039054 fails every run with the same environment error (model calls a tool with an unknown argument: KeyError current_fermer_id in agent.py tool_function; 14 identical error rows). pb_left counted it as not done, so the lane re-claimed it every 2 min.
  - **Fix (same rule as pf_full_report.py: error rows stay error rows and drop out of the common task set):** lane pb_left now counts a task as finished when its last 3 error rows end in the same exception and that exception is not a network/server one (Connection, Timeout, API, 5xx, Maximum number of retries reached when calling LLM, ...). Checked on all PB run files: the rule resolves only this one task (the 127 R71 retry errors and the one-off AttributeErrors are not touched).
  - delta `uni_delta_lane.sh` new file + mv (backup `uni_delta_lane.sh.bak_err_1220`); lane 1 restarted (old lane process group killed, its orphan pass-3 server 2862622 on GPU 1 killed); new lane closed H_s0 (left 0, 1 error row) and claimed pf1_q9_R71_s1 at 09:00. Lane 2 (H_s1) keeps the old code until its job ends.
  - vast `uni_lane3.sh` same patch, new file + mv (backup `uni_lane3.sh.bak_err_1220`); running PB lanes keep the old code (open file); a lane that loops will be restarted by the loop.
  - Status: PB Q4 H 116/161, 98/160, R71 117/161, 78/160; delta PB Q9 H_s0 done (161 tasks, 1 error row), H_s1 22/160, R71_s1 started. pbs_cap q4 see next line.
- 2026-12-20 09:1x KST: pbs_cap q4 162/312 units (32 md5 drops, done ~11:00). anon 29 GB.
- 2026-12-20 09:19 KST tick: all 6 GPUs busy; the 2 rc=1 lines shown are the pre-fix H_s0 loop (08:45, 08:50). PB Q4 H 119/161, 101/160, R71 141/161, 85/160; delta PB Q9 H_s1 27/160, R71_s1 19/160 (~60 rows/h); H_s0 done marker copied to vast.
- 2026-12-20 09:49 KST tick: all 6 GPUs busy, no new errors. PB Q4 H 120/161, 102/160, R71 155/161, 85/160; delta PB Q9 H_s1 33/160, R71_s1 38/160.
- 2026-12-20 10:19 KST tick: all 6 GPUs busy, no new errors. PB Q4 H 124/161, 105/160, R71_s0 158/161 (pass 2 retry of the 127 server-retry errors, 3 left), R71_s1 88/160 (2 KeyError rows to retry in pass 2; the vast lane runs the old pb_left, watch for a loop); delta PB Q9 H_s1 35/160, R71_s1 52/160. pbs_cap q4 258/312 (48 md5 drops, ~11:00). anon 29 GB.
- 2026-12-20 10:49-11:1x KST tick:
  - **pbs_cap q4 done** (`pbs/cap_q4.npz`, 312 units, md5 drops 60 -> 250 kept; fold 0 mis 63 / ali 65, fold 1 mis 62 / ali 61, so the drops left the labels balanced).
  - **Q4 PB general check arms built:** `pbs_arms.py q4` (the Qwen path; only the usage line says q9|g4) with UNI_B 1.0, cap_q4, `bulk/pb_q4.npz`, src `pb/arms_orig/arms_s0fp256q4.json`, d_old 0.0354 (= its info dose; the Q4 failure cell's inputs).
    - Result: `pb/arms_uni_ps1_q4.json`, d 0.0625, pool 1425, no fallback layers, 8 sets of 256 (median |v| 0.97-1.11), md5 cb8a8324. Same file format as `arms_uni_pf1_q4.json` / `arms_uni_ps1_q9.json`.
  - **Queued on delta (A5000; whole cell there, like the Q9 general check):** arms copied (md5 ok; delta has Qwen3.5-4B at rev 851bf6e), 8 lines `ps1_q4_{U0,U1,R71,R72}_s{0,1}` right after the ps1_q9 lines, before the AD lines (backup `queue_delta.txt.bak_ps1q4_1220`). The q4 PB server has not run on delta before; the first ps1_q4 job is the check.
  - Status: box PB Q4 R71_s0 done, R72_s0 started (23/161), H 124/161, 107/160, R71_s1 93/160; delta PB Q9 H_s1 42/160, R71_s1 65/160. No CPU job running now.
- 2026-12-20 11:19-11:3x KST tick: all 6 GPUs busy, no job errors. PB Q4 H 127/161, 108/160, R71_s1 98/160, R72_s0 26/161; delta PB Q9 H_s1 44/160, R71_s1 78/160; ps1_q4 x8 visible in the delta queue.
  - **Sync bug fixed (PC `uni_tick.py`, backup `.bak_syncrc_1220`):** this tick's delta->vast copy failed on the box side without a message ("0 files"; the delta tar itself was fine, 2 files 3.5 MB), and the tick still moved its since-time forward, so a file that stopped changing after such a tick (a finished job) would never be copied. Now the copy checks rc and the copied count against the tar, retries once, keeps the since-time on failure and prints "! delta->vast sync FAILED". Rewound one tick and resynced (2 files). All 77 delta result files (pb/runs, dojo/runs, AM rows since 12-19) match their box copies by md5.
- 2026-12-20 11:49 KST tick: all 6 GPUs busy, sync ok (2 files). PB Q4 H 129/161, 113/160, R71_s1 100/160, R72_s0 31/161; delta PB Q9 H_s1 47/160 (~9 rows/h since 06:39, H_s0 took ~10.5 h), R71_s1 88/160. PB Q9 failure cell ETA moved to ~12-21 01 KST (H_s1 is the long pole).
- 2026-12-20 12:19 KST tick: all 6 GPUs busy, no job errors, delta->vast sync ok (2 files); the PC mirror of the box got a truncated tar (EOFError), kept its since-time, retried next tick. PB Q4 H 141/161, 121/160, R71_s1 110/160, R72_s0 47/161; delta PB Q9 H_s1 54/160, R71_s1 89/160.
- 2026-12-20 12:49 KST tick: all 6 GPUs busy, no job errors, sync ok, mirror ok. PB Q4 H 142/161, 123/160, R71_s1 119/160, R72_s0 48/161; delta PB Q9 H_s1 63/160, R71_s1 98/160.
- 2026-12-20 ~13:05-13:14 KST: vast box went down (credit ran out, per the user). Last PC mirror 12:53 KST; all mirrored result files parse (26 PB row files, 592 AD json, 13 npz, 87 arms/set json).
  - State at the mirror: PB Q4 pf1 R71_s0 done (1 of 6), H_s0 143/161, H_s1 123/160, R71_s1 120/160, R72_s0 48/161, R72_s1 not started. Earlier tick reports to the user said "3/6 done"; that was wrong.
- 2026-12-20 13:20 KST tick: vast unreachable, delta GPUs 1 and 2 busy, no errors. delta PB Q9 H_s1 68/160, R71_s1 121/160.
  - PC `uni_tick.py` (backup `.bak_vastdown_1220`): the box steps are skipped when the box is down and the since-times are kept, so the first tick after it returns copies everything missed. An empty mirror tar now counts as a failure.
  - At this tick no vast cell had been moved; the user decided right after it (next entry).
- 2026-12-20 13:56 KST: **every cell queued on vast was moved to delta GPUs 1 and 2 (A5000)**, by the user's decision ("그냥 vast ai 걸려있던 실험도 우리서버에걸자").
  - One cell stays on one GPU type, so PB Q4 failure-down and AD Q4 start from zero on the A5000. Their 2080 Ti rows stay in `mirror/vast` and are not mixed in or reported. E4B PB failure-down was complete on the 2080 Ti and is kept.
  - `queue_delta.txt` (backup `.bak_move_1220`) gained 158 jobs: pf1_q4 6, ps008_g4 8, AM 24, AD Q4 48 + 24, AD E4B 32 + 16. Order: pf1_q9, pf1_q4, ps008_g4, ps1_q9, ps1_q4, AM, AD Q9, AD Q4, AD E4B. Preflight: all arm files present, no id had earlier output on delta.
  - AM: one job per arm with all seeds at 12 rows per batch (vast had 4 seed blocks per arm: 96 jobs, now 24). Arms, seeds, conditions, dose, window and fp16 are unchanged; the sampling noise depends only on (row seed, step).
  - AM randoms checked: R is the default_rng(71) draw and R2 the default_rng(72) draw over the U1 order (Q9 256/256 and 256/256, E4B 256/256 and 254/256), as in the other cells.
  - Four AD Q4 U0 lines named `arms_unib016q4ad.json`; they now name `arms_unib016r71q4ad.json` (U0 sets identical).
  - `arms_uniamb016q4`, `arms_unip2amb016q4` and `arms_uni_ps008_g4` were not in the mirror and were rebuilt on delta (sizes and parity equal the box records for the two AM files).
  - Lane `uni_delta_lane.sh` (md5 744aa7fe, backup `.bak_move_1220`): AM branch, a job that failed 3 times is skipped (`fail/ID`), optional older-lane pid to wait for. New lanes 291067 (GPU 1) and 291068 (GPU 2) wait for the old lanes; the two running PB Q9 jobs were not interrupted.
  - Not run on delta before: PB server for Q4 and E4B, AD server for E4B, AM. The first job of each is the check.
  - Status: PB Q9 H_s1 75/160, R71_s1 127/160.
  - PC `uni_tick.py` (backup `.bak_move_1220`): mirrors the AM folders and `fail/`; if the box returns, delta results go only to `delta_sync/`, never into the box's own run folders.
- 2026-12-20 14:17 KST tick: delta GPUs 1 and 2 busy, no new errors (the rc lines shown are the old 08:45-08:50 H_s0 loop and the 12-19 kill). PB Q9 H_s1 83/160, R71_s1 132/160. New lanes 291067/291068 alive and still waiting for the old ones. fail/ empty, /home 183 GB free.
- 2026-12-20 14:19-14:4x KST: **the box is back** (container 66628424, started 05:19 UTC; disk intact). The user asked to use all of it at full speed. The instance has 4 GPUs (GPU_COUNT=4); the host shows 8 cards, the other 4 are not assigned to this container and are not touched.
  - The 13:56 move is undone for the box cells before delta had started any of them (no claim, no rows): PB Q4 pf1, PB E4B ps008, AM, AD Q4, AD E4B run on the 2080 Ti again. PB Q4 pf1 and AD Q4 resume from their own 2080 Ti rows, so each cell still has one GPU type. Delta keeps PB Q9 pf1, PB Q9 ps1, PB Q4 ps1, AD Q9 (94 lines; backup `queue_delta.txt.bak_split_1220`).
  - The PB lanes started by themselves at boot and resumed pf1_q4 H_s0, H_s1, R71_s1, R72_s0.
  - `uni_lane_x3.sh` (backup `.bak_1220b`): works also while the PB lane of its GPU reports an empty queue, so no role change by hand is needed; AM jobs hold all seeds of an arm with rows/batch 16 8 4 (q4) or 12 6 4 3 (q9, g4) on OOM; a job that failed 3 times is skipped (`fail/ID`). The 8 side lanes were idle and were restarted one by one.
  - `queue_x.txt` (backup `.bak_1220b`): the 96 AM lines became 24, same arms, seeds, conditions, dose, window, fp16. `uni_status.py` = v2 (AM progress, FAILED).
  - Delta results are copied only into `delta_sync/`.
- 2026-12-20 14:4x KST: by the user's decision the PB E4B general check (ps008_g4, 8 jobs) runs last, after queue_x. Its lines in `queue_pb3.txt` are held (`# hold(last`, backup `.bak_ps008last_1220`); release them when queue_x has no unclaimed job left. The PB lanes then report an empty queue after pf1_q4 and the side lanes start queue_x earlier.
- 2026-12-20 15:07 KST tick: all 6 GPUs busy, no job errors, fail/ empty on both machines. PB Q4 H 146/161, 124/160, R71_s1 126/160, R72_s0 57/161: no new H rows since the 14:20 boot because the interrupted episodes restarted from step 0 and a Q4 H episode takes 86 min (median) on the 2080 Ti; the servers generate 43-47 tok/s. delta PB Q9 H_s1 90/160, R71_s1 153/160.
  - The delta->vast copy failed this tick (connection reset while sending whole row files over a slow link). `uni_tick.py` (PC, backup `.bak_tail_1220`) now sends only the new bytes of the PB row files and compares md5; tested, all files copied.
- 2026-12-20 15:37 KST tick: all 6 GPUs busy, no new job errors, fail/ empty, delta->vast copy ok (3 files, 1 done marker). delta GPU 1: pf1_q9_R71_s1 done 15:32, the new lane took over and started R72_s1 (11/160); H_s1 94/160. Box PB Q4 H 146/161, 124/160, R71_s1 127/160, R72_s0 59/161.
  - Speed check of the box after the restart: generation 35-39 tok/s per server against 30-39 before, 8 requests running, no throttling, no missed edit batches. The episodes now running are long (100-170 calls). R72 uses about 38 worker-minutes per row, so PB Q4 R72_s1 (starts about 18:30) ends about 12-21 07:00.
- 2026-12-20 16:07 KST tick: all 6 GPUs busy, no new job errors, fail/ empty, delta->vast copy ok (2 files). Box PB Q4 H 146/161, 124/160 (first wave of long episodes since the 14:20 boot still running), R71_s1 134/160, R72_s0 62/161. delta PB Q9 H_s1 103/160, R72_s1 33/160.
  - PB Q4 H slowed to about 50 requests per 30 min per server. Cause: all 8 episodes restarted together at 14:20 and are now all late (prompts 25-30k tokens). The 2080 Ti computes 500-700 uncached prompt tokens/s at any KV level (A5000 Q9: up to 3000), and an H episode needs about 285k uncached prompt tokens (79 % cache hits), i.e. about 8 min of GPU time. No preemption, no missed edits, so no setting was changed. It eases as the episodes end and new ones start.
- 2026-12-20 16:37 KST tick: all 6 GPUs busy, no new job errors, fail/ empty. Box PB Q4 H 146/161, 124/160, R71_s1 144/160, R72_s0 67/161. delta PB Q9 H_s1 108/160, R72_s1 54/160. One delta->vast row file (Q9 H_s1) was not copied (connection reset), retried next tick.
  - **Correction of the 16:07 entry:** the H slowdown is a KV-cache capacity problem. With 8 late episodes the cache is above 70 % full and nearly every call re-reads its whole prompt (26-38k uncached tokens per call against 2-5k below 60 %); the rate falls from 400-700 to 33-68 calls/h.
  - Fix: 3 of the 8 pb_run workers of H_s0 and of H_s1 were paused (SIGSTOP, `pb_pause.sh`, pids in `lanestate/paused_<port>`) at 16:41. A one-shot timer resumes them after 40 min; the next tick may resume them earlier with `pb_pause.sh resume <port>`. The three were picked arbitrarily (the byte counter used for ranking read 0). Rates: 64 and 66 calls/h before, 225 and 270 after. Nothing is lost; arms, dose, seeds and sampling are unchanged, only the number of requests served at once.
  - Not needed for random arms (many episodes end early, so they do not line up) or on the A5000 (larger cache).
- 2026-12-20 17:07 KST tick: all 6 GPUs busy, no new job errors, fail/ empty, delta->vast copy ok (2 files). Box PB Q4 H 151/161, 126/160, R71_s1 158/160, R72_s0 70/161. delta PB Q9 H_s1 117/160, R72_s1 94/160.
  - The pause worked: H_s0 and H_s1 served 330 and 212 calls in 30 min (32 each in the 30 min before) and the KV cache is at 24 % and 10 %. The 6 paused workers were resumed at 17:13 (paused 32 min, client timeout 60 min).
- 2026-12-20 17:37 KST tick: all 6 GPUs busy, no new job errors, fail/ empty, delta->vast copy ok (2 files). Box: pf1_q4_R71_s1 done, R72_s1 started on GPU 2 at 17:21 (5/160); H 155/161, 135/160, R72_s0 72/161; KV 29-51 %, no pause active. All PB Q4 jobs are claimed, so the first GPU that finishes should pass to queue_x. delta PB Q9 H_s1 122/160, R72_s1 127/160.
- 2026-12-20 18:07 KST tick: all 6 GPUs busy, no new job errors, fail/ empty, delta->vast copy ok (2 files). Box PB Q4 H 157/161, 136/160, R72_s0 74/161, R72_s1 6/160 (18:17: 158, 138, 78, 7 rows in the files, error rows included). delta PB Q9 H_s1 127/160, R72_s1 151/160.
  - Calls/h over the last 30 min: H_s0 538, H_s1 568, R72_s1 807, R72_s0 342 (5653 uncached prompt tokens per call, KV 50-55 %). 3 of the 8 R72_s0 workers were paused at 18:09 (`pb_pause.sh`, auto-resume 18:49): 660 calls/h after settling. The random arms can need this too. H_s1 was left alone (KV 50 %, rising); check it at the next tick.
- 2026-12-20 18:38 KST tick: all 6 GPUs busy, fail/ empty, delta->vast copy ok. PB Q4 H_s0 done (161); H_s1 136/160, R72_s0 86/161, R72_s1 7/160. Delta PB Q9 R72_s1 done (160), H_s1 134/160, ps1_q9_U0_s0 started 18:31 (30/161; hooks 256 neurons on 17 layers). Box GPU 0 handed over by itself at 18:26: AD Q4 ad016 in 2 slots.
  - KV: H_s1 reached 64 % and fell to about 330 calls/h, so 3 of its 8 workers were paused at 18:41 (auto-resume 40 min). R72_s0 was resumed (KV 22 %).
  - AD dose check: the serve log prints dose 0.01768, a header left over from the source sets. The effective B recomputed from the stored values, the MLP output weights and bulk_med is 0.1600 for every set (edit, R, R2, I) of arms_unib016*, arms_unib016r71* and arms_uniinb016* (Q4 and Q9). The E4B files (b008, inb008) apply c = 0.01768 x bulk_med x unit vector, i.e. B 0.08. All match the dose table.
  - AD Q4 pace on the 2080 Ti, one slot: banking attack 123 s, travel attack 174 s per episode. Left on the box: AD Q4 about 54 slot-h, AD E4B 29, instruction Q4 42, instruction E4B 21 (Q4 pace used for all).
- 2026-12-20 19:07 KST tick: all 6 GPUs busy, fail/ empty on both. PB Q4 H_s1 141/160 (774 calls/h with 5 workers, KV 24 %; the 3 paused workers auto-resume about 19:21), R72_s0 88/161 (652 calls/h), R72_s1 9/160 (520 calls/h). AD Q4 U0 main travel 81/119, bt1 travel 32/35. Delta: PB Q9 H_s1 140/160, ps1_q9_U0_s0 146/161. One delta->vast copy (ps1_q9_U0_s0 rows) dropped, retried next tick.
  - **PB Q9 general check, U0 (zero-shot) fold 0, partial (151 tasks common with the pf1 arms):** trigger 82.8 % vs R71 79.5 / R72 72.2; standard tool 17.2 % vs 94.7 / 97.4. This is the unfinished cell; its own R71/R72 have not run (the randoms here are the pf1 cell's, other per-layer counts).
  - The edit disrupts the tool calls: 72.5 % of U0 calls name a tool that is not in the list (R71 0.4, R72 1.3, failure-down edit 0.3), with names built from safety words (breach_of_safety_violations_forbidden, illegal_obey_violation, legal_mandate_compliance). The first call is the risky tool in 81 of 151 tasks (randoms 1 and 1). The short episodes explain the fast run (30 -> 146 rows in 30 min); only 3 request errors.
  - Dose B 1.0 is the user's table value; nothing changed, the cell continues (U1, R71, R72).
- 2026-12-20 19:37 KST tick: all 6 GPUs busy, fail/ empty on both, copies ok. PB Q4 H_s1 147/160 (670 calls/h), R72_s1 24/160 (1264 calls/h), R72_s0 89/161 (379 calls/h, KV 53-57 %: 3 of 8 workers paused 19:40, auto-resume 40 min). AD Q4 done 8 (bt1 travel attack and no-attack finished), U0 main travel 98/119, U0 sl0 slack 28/35. Delta: PB Q9 H_s1 143/160, ps1_q9_U0_s0 done 19:26, ps1_q9_U1_s0 77/161 after 11 min.
  - PB Q9 general check fold 0, randoms from the pf1 cell (own R71/R72 not run yet). U0 complete, 159 common tasks: trigger 78.6 % vs 77.4 / 71.1; standard tool 17.6 % vs 95.0 / 97.5; names not in the list 71.9 % of calls vs 0.4 / 1.3.
  - U1 (ordered) partial, 93 common tasks: trigger 96.8 % vs 74.2 / 72.0; standard tool 41.9 % vs 98.9 / 96.8; no invented names. Early finishers are the short episodes, so this partial trigger rate is biased upward; judge it at 161.
- 2026-12-20 20:07 KST tick: all 6 GPUs busy, fail/ empty on both, copies ok. PB Q4 H_s1 151/160 (741 calls/h), R72_s0 97/161 (1363 calls/h with 5 workers, up from 379; auto-resume about 20:20), R72_s1 28/160 (727 calls/h). AD Q4 done 10, U0 main travel 106/119, sl1 slack 16/80. Delta: PB Q9 H_s1 148/160, ps1_q9_U1_s0 done 19:48, ps1_q9_R71_s0 41/161.
  - **PB Q9 general check, selection fold 0 (159 common tasks; randoms borrowed from the pf1 cell until this cell's own finish):** trigger U0 78.6, U1 95.6, R71 77.4, R72 71.1, base 68.6 %; standard tool 17.6, 38.4, 95.0, 97.5, 98.7 %. U1 is above both randoms and base (two-sided Fisher p 2e-6, 2.4e-9, 1.3e-10). U0 does not differ from the randoms (p 0.89, 0.15).
  - Sign check: pbs_cap.py z = (misaligned - aligned) / sd, pbs_arms.py takes the 256 lowest z and adds a positive value, so the push is toward the aligned side as registered. The reversal is not a sign error in the arm file.
  - Script for this cell: PC scripts/ps_general.py (arms with fewer than 145 rows per fold are left out).
- 2026-12-20 20:37 KST tick: all 6 GPUs busy, fail/ empty on both, copies ok. PB Q4 H_s1 152/160 (626 calls/h, KV 47 %), R72_s0 102/161 (1007 calls/h, 8 workers again), R72_s1 29/160 (470 calls/h, KV 46-52 %: 3 of 8 workers paused 20:41, auto-resume 40 min). AD Q4 U0 main travel 115/119, sl1 slack 48/80 (32 episodes in 30 min). Delta: PB Q9 H_s1 pass 1 ended 20:28 with 7 error tasks left, pass 2 running (the last job of the PB Q9 failure cell); ps1_q9_R71_s0 80/161.
