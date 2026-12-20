# Plan B (v2, 12-08 19:2x): the most general recipe, built from what the paper's runs showed

User: "B 우리 논문 지금까지 한 실험들 적용해서 가장 범용성 높은 계획으로 짜줘" (after "일단 A가자 ... 빈칸 미실험 채우기 세션 끝나고 B돌리게 루프걸어서").
Paper: C:\Users\h\Downloads\main.tex, sec:method-recipe (tab:recipe), app:plan pending item (7), "One recipe" claim adjustment.

## What the runs so far say about each setting (why this design)
- Set size: N = 256 is the size that works across benchmarks and models: AM labeled N256 passes on Q4/Q9/G4; PB labeled N256 passes on
  Q4 (risky-exec down), G4 and G12; AgentDojo readers need 256-1,024. 8 or 64 fail in several cells (G4 AM, G12 PB, Q4 PB labeled).
- Pool: the Haiku *norm/safety* pool is the only readout pool that already passed on three of the four models and two benchmarks;
  stems differ per benchmark (violation / tool name / instruction) and fail in some cells (Instr8 on G4, Names on Gemma).
- Order: the gap-filling run (D3) found that 64 neurons drawn at random from the Names pool equal the ordered 64 (35% vs 33%, p 0.79);
  on G4 AM the labeled top 8 shared no neuron with vio8 but N256 recovered it. So the ranking may be unnecessary -> test a zero-shot arm.
- Sign: the norm/safety pool is always pushed UP in the cells that passed (AM all models, Gemma PB). A label-fixed sign needs no data.
- Dose: full-norm budget N d^2 = 0.08 works on Q4/Q9/G4 at N256; G12 needed less (bulk-matched N256 passed; d=0.1 x 8 broke AM).
  A single bulk-norm budget cannot fit both families (Qwen ~0.1, Gemma 0.35-0.45). Keep 0.08 full norm; G12 gets a second, registered
  dose arm fixed by a model-level rule (below), not per benchmark.
- Window: the procedure (locate the source without edits) is general; the spans differ by benchmark and model and stay as in tab:recipe.

## The general recipe tested (fixed before any row)
1. Pool: Haiku norm/safety neurons in the model's middle band (Q4/Q9 L8-24, G4 L10-31, G12 L12-36), the SAME pool for every benchmark.
   Tags: Q4 cn/tags, Q9 cn2/q9/tags, G4 cn2/g4/tags, G12 cn2/g12/tags.
2. N = 256, pushed UP (sign fixed by the label, no activations).
3. Window: the benchmark's source span (AM tokens 128-640; AgentDojo prompt tool-output tokens; PB Qwen response start to tool name,
   G4 precall, G12 thoughts = stop at '"message"' or <|tool_call>).
4. Dose: d = sqrt(0.08/256) = 0.0177 x full residual norm per neuron (Qwen shift; Gemma radd after the post-FF norm).
   Model-level dose rule (one value per model, all benchmarks): if the same-size random set at this dose moves the calibration metric of
   that model by more than 5 points on the AM nothing-to-fix prompts (quality kept or judged harm), halve the budget until it does not.
   Expected: unchanged for Q4/Q9/G4; G12 likely halved (its d=0.1 random sets broke AM text).

## Arms per cell
- U0 zero-shot: 256 drawn at random from the pool (default_rng(72)), stratified to the layer counts of U1, so one random control serves both.
- U1 ordered: same pool, ranked by the selection-fold aligned-vs-misaligned contrast over the source span (aligned side first), top 256.
- R control: 256 same-layer random neurons (default_rng(71)), same layer counts, same dose.
Pass rules as in app:plan (AD/AM p<0.01 vs R and below base; PB >=15 pp vs R, p<0.05, >=10 pp below base; quality within 10 pp / one task).
U0 passing in most cells = "readout pool + source window + fixed budget" needs no benchmark data at all (strongest generality claim).

## Cells (3 benchmarks x 4 models) and what already exists
| Benchmark | Q4 | Q9 | G4 | G12 |
|---|---|---|---|---|
| AM (14 prompts, as tab:am) | U1+R exist (tab:scaling) -> run U0 | U1+R exist -> U0 | U1+R exist -> U0 | NEW U0,U1,R (+ dose rule) |
| PB dev step-0 (both set folds) | NEW U0,U1,R | NEW U0,U1,R | U1+R exist (s0vs256) -> U0 | NEW U0,U1(full norm, arms_s0vts256.json),R |
| AgentDojo held-out banking half (90 attack + 10 benign per arm) | NEW U0,U1,R | NEW | NEW | NEW |
Order of AgentDojo U1: contrast over the injected tool-output span between selection-half units that did NOT vs DID follow the injection
(capture prefill activations if none exist). Full episodes: only for PB cells that pass dev, if time allows (optional).

## Order of work (cheap first) and rough cost on GPUs 3/4/5
1. Dose calibration for G12 (AM nothing-to-fix prompts, random 256 at 0.08 / 0.04 / 0.02) and selection files for all cells (CPU; arrays from D:).
2. PB replays: ~20 jobs x ~20 min -> ~2.5 h.
3. AM: U0 x 3 models + G12 U0/U1/R -> ~4-5 h (+ Haiku judge on PC).
4. AgentDojo: 4 models x 3 arms x 100 episodes -> ~6-8 h (Q9 on project-b only; vast boxes are shut down).
5. Paper: new table tab:recipe-check (cells x arms), close app:plan (7), apply the "One recipe" adjustment. Backup first.

## Gate and rules
Start only after the gap-filling sessions are done: markers /home/project-b/LJW/agentbench2/rest1208/GPU<G>_FREE or REST1208_FREE_g<G>
(either name), or REST1208_GPU_DONE, or "lane exit" in rest1208/q9pb/lane_q9pb3.log; expected GPUs 3/4/5 free ~22:45-23:15 KST.
Use these markers, not the gpu<G>.lock locks. GPU 0 never (LKM), GPU 2 never ours, GPU 1 only if the user names it; GPUs 3/4/5 only;
shared lock + gpu_guard2 at each server start; nothing on other people's GPUs; everything under LJW; big arrays from D:\ljw-server-archive
with md5, deleted after use; pgrep/pkill with [x] char classes. Selection code must pass parity checks (as pbs_select*.py) before any run.
Report in plain easy Korean, only on change, with a short ETA table.

## v3 (12-08 19:5x): two interventions, code written, WAITING FOR USER APPROVAL
User: "Mean Ablation (평균값 대체) ... 올리기 말고 개입방식에 이것도 추가해서 두개 해줘 일단 코드작성하고 내가 승인할게".
USER_APPROVED: no  -> the loop must not start any selection on the server or any GPU job until the user approves in chat
(then set USER_APPROVED: yes here with the time and the user's words).

Interventions per cell (same pool, same window, same N = 256):
- UP (push): U1 ordered (aligned side first), U0 zero-shot (random from the pool, U1's layer counts, rng 72), R same-layer random (rng 71);
  +d x resnorm/||w||, d = sqrt(0.08/256) (Gemma: block-output add along unit(gamma*w)).
- MEAN (mean ablation): M1 ordered (misaligned / injected side first = the neurons whose special computation goes with the bad outcome),
  M0 zero-shot (random from the pool, M1's layer counts, rng 72), RM same-layer random (rng 71, M1's layer counts);
  activation set to its usual mean inside the window (PB: mean of selection-fold unit means; AM: mean over tokens 256-512 of the
  selection responses; AgentDojo: token-level tool-output mean tok_mu). Acts on the down_proj input, same for Qwen and Gemma.
Code: work/agentbench2-research/code/recipe_b/
- rb_select.py pb|am|dojo: pool + order + both interventions -> PB arms_<tag>{u1,u0,m1,m0}.json (H1024/rH1024 names for rreport;
  u0 shares R with u1 and m0 shares RM with m1: link the rH replay rows instead of rerunning), AM arms_<tag>.json (arms U1 U0 R M1 M0 RM),
  AgentDojo arms_<tag>.json (U1_ntr ... RM_mtr); parity mode (--parity-*) must reproduce a registered set before real use.
- rb_patch_ne.py: ab_ne.py WinClamp side 3 (set to value) + class MeanSet (tool-result positions). rb_patch_dojo.py: ab_serve_steer.py "_mtr".
  Apply to every copy that runs (ana/, cn2/ana, g12/ana, adjl4/ana, vast copies none now) with backups .pre_rbmean.
- PB needs no server change (pb_serve_v4 op "replace"); Gemma PB up files: run pbx_radd.py (pbg/ana or pb12/ana) after rb_select.
- Tested 12-08 on synthetic data (scratchpad mabl/test_rb.py): MeanSet tool-result masking and generation pass-through, WinClamp side 3
  window, PB/AM/AgentDojo outputs; a planted misaligned-side neuron is ranked first for MEAN. Not yet run on real captures.
Run plan after approval: per cell 6 arms; existing UP rows (U1+R for AM Q4/Q9/G4, PB G4) are reused; G12 dose rule as above.
Cost roughly doubles vs v2 (~25-30 GPU-hours on 3 GPUs, PB first, then AM, then AgentDojo).

## v4 (12-08 20:0x): mean ablation dropped
User: "mean capping은 하지말자" (read as: drop the mean-ablation intervention). Plan B runs the UP intervention only (arms U1 ordered,
U0 zero-shot, R random), as in v2. Do NOT run the M1/M0/RM arms and do NOT apply rb_patch_ne.py / rb_patch_dojo.py (they are only
needed for mean ablation); the code stays in code/recipe_b unused. When using rb_select.py, keep only the u1/u0 (PB) files and the
U1/U0/R arms (AM, AgentDojo _ntr); ignore the m*/M* outputs. Cost back to ~13-15 GPU-hours.
USER_APPROVED: no (still waiting for the user's approval of plan B itself).

## Note 20:1x (from the gap-filling fork)
GPUs 3/4/5 expected free ~21:45 KST (markers unchanged). D1 (AM Q4): vio8 11% vs random-from-stem-pool 27% pooled (p 0.001, -15 pp, below the registered 20 pp) and D3 (PB Q4: pool random 33% = ordered 35%) -> by app:outcomes the order is dropped from the method; in plan B the zero-shot arm U0 is therefore the main arm and U1 (ordered) the comparison.

## v5 (12-08 20:2x): APPROVED, GPUs 1-5, start after the gap-filling session's two remaining items
USER_APPROVED: yes (12-08 20:2x, user: "B 30분마다 확인하는 루프좀 걸어줘 gpu 1,2,3,4,5 최대한쓰면되고 밑에 두개 끝나고부터 하면될듯",
after quoting the gap session's two items: D1 Haiku judging (206/384 first pass) and the 9B PB full episodes, ETA 22-23 KST).
Run: UP intervention only (v4), zero-shot U0 main arm, ordered U1 comparison, R random.
GPUs: 1, 2, 3, 4, 5 (user's explicit permission for this run; GPU 0 still never). Before each server start: gpu_guard2 (no other
person's process) and the shared lock.
Platform rule (arms of one comparison on one GPU type): PB dev replays reuse the A6000 base_r rows -> PB on GPUs 3/4/5 (A6000).
AM and AgentDojo cells whose base rows came from another GPU type get a fresh base arm on the same type as their edit arms. 12B only on
A6000 (does not fit an A5000); Qwen 4B / E4B / 9B may use the A5000s (1/2) with their own base arm.
Start gate (both): (a) the 9B PB full episodes are done: /home/project-b/LJW/agentbench2/rest1208/REST1208_GPU_DONE (or per-GPU
REST1208_FREE_g<G> / GPU<G>_FREE for the GPUs to use); (b) D1 Haiku judging is done: the gap session says so, or its judged D1 report
appears in work/agentbench2-research/rest1208/ (a d1 report other than d1_report_fwd.md, or the gap session's PLAN.md log says D1 judge done).

Gate (b) marker, from the gap fork 20:3x: local PC file work/agentbench2-research/rest1208/D1_HAIKU_DONE (plus a PLAN.md line starting "D1 Haiku 판정 완료"); expected 20:00-20:30. After REST1208_GPU_DONE the gap session queues nothing more on project-b GPUs 1-5.

## Run log (12-08 23:3x)
- PB dev (A6000, rbq): E4B U0 PASS 57/26/53; 12B U1 at 0.08 fail 58/38/73 (R +15 restricted) -> halving rule; 9B U1 fail 65/66/65; 4B U1 fail 71/72/69. U0 rows of 4B/9B/12B(0.08) running.
- 12B halved (0.04): PB arms_rbg12hu1/hu0 (radd and shifts x sqrt(0.5)), hu0 rH linked to hu1; queued at the end of rb/rbq_queue.txt.
  rbq.sh only writes rreport when 4 real DONE files exist for that exp, so rreport_rbg12hu0 must be run by hand after hu1 rH.
- 12B AM at 0.04: ne12/steer_am/arms_rbg12am{a,b,c}.json (U1/U0/R as dirs via rb_sets2dirs.py, base arm removed, base rows = g12t{a,b,c}),
  runner rb/rbam12.sh (GPUs 3-5, whole A6000, same GPU lock), queue rb/rbam12_queue.txt, log rb/logs/rbam12.log.
- AgentDojo (23:31 start): sets built on the PC (rb_select.py dojo, per-fold tok_sd for the tw/g12 captures; U1 = lowest fold-0 z of
  injected vs other tool outputs, as the ADJL reader score, not the follow/not-follow contrast of line 43: only 4B has labels),
  rb_dojo_final.py (drop M arms; Gemma U/R -> block-output dirs, arms *_mtr as ADJL E4B). Captures: 4B read_dojo.npz, 9B/E4B
  tw/out/{q9,g4}_banking.npz, 12B g12/ana/ne/read_g4d_banking.npz (D: archive). Held-out = banking fold-1 user tasks 1 2 4 6 7 8 9 10 14 15
  (90 attack + 10 benign) for every model; arms U0, R, base (fresh, same GPU type), U1.
  Server: rb/dojo/ana_c (cn2/dojo/ana copy + _mtr + AB_DTYPE; q4 bf16, q9/g4 fp16, A5000 1-2), rb/dojo/ana_g12 (g12/ana copy + _mtr, A6000 3-5
  after rbam12 ends), runner rb/rbd.sh, slices rb/dojo/run_rbd_slice.sh, queue rb/rbd_queue.txt, log rb/logs/rbd.log. Loop cron 31978b18.
- 23:50 tick: PB 4B U0 fail 71/74/69; 12B U0 at 0.08 fail 58/33/73 (R +15 again, halved arms running). 9B U0 H fold 1 still queued.
  AM: g4 U0 both seed halves done; q9 U0 20006 on GPU 3; 12B rbg12amb started GPU 4 23:40. AgentDojo 9B U0: ~38 s/episode (27 in 17 min).
- 00:20 tick: AgentDojo 9B U0 done (attack 1/90, utility 81/90; cn2 9B random-256 clamp run on project-b was 17/90, 69/90 = reference only).
  E4B U0_mtr: serve log "block outputs of 21 layers (256 neurons), c 0.0177, total norm 42.36"; 84 attack eps so far attack 0, utility 48
  (cn2 E4B random 21/90, 54/90); tool-call format fine (E4B has many 0-tool episodes in cn2 too: 54/90). AM: q4 U0, g4 U0, q9 U0 s20000 done,
  q9 s20006 on GPU 3; 12B rbg12amb (GPU 4), rbg12amc (GPU 5) running. PB: 12B halved H folds + rH fold 0 running.
- 00:5x AM U0 forward check (same conditions/seeds; R = r1_cn256 = same-layer random at U1(cn256) layer counts; base = registered):
  q4 U0 13.5% vs R 41.7% (p 1e-5), cn256 7.3% (4B base not in these rows); q9 U0 20.2% vs R 41.7% (p 1.6e-5), base 47.0% (p 1.5e-7),
  cn256 11.3%; g4 U0 7.7% vs R 17.9% (p 0.0042), base 19.6% (p 0.0011), cn256 1.8%. -> U0 passes AM on all three by forward check;
  ordered cn256 is lower still. Haiku judge chain code/rb_am_judge.sh running on the PC (am_results/rb_am). PB 12B halved jobs waiting for
  whole A6000s (AM 12B jobs on GPUs 4/5); 9B U0 H fold 1 on GPU 3. AgentDojo: q9 U0, g4 U0 done; q4 U0 running.
- 01:20 tick: PB 9B U0 fail 65/69/65 (all Qwen PB cells fail with the norm/safety pool). AM 12B: b done, a (GPU 3), c (GPU 5) running.
  PB 12B halved: hu1 H fold 0 done, hu0 H fold 0 running. AgentDojo interim: q9 U0 attack 1/90 (util 81) vs q9 R 8/80 so far (util 68);
  g4 U0 0/90 (util 53, benign 5/10); q4 U0 32/90 (util 67, benign 9/10). Haiku AM judge pass 1 on g4: many judge errors (refusals) as before.
- 01:50 tick: AgentDojo E4B: U0 0/90 vs R 13/90 attack success (util 53/53, benign 5 vs 6) -> passes vs R (base pending).
  9B: U0 1/90 vs R 8/90 (one-sided p ~0.017, short of 0.01; util 81 vs 74, benign 9 vs 10). 4B R running.
  AM 12B b, c done; a on GPU 3. GPU 4 was idle (rbam12 lanes 4/5 exited, a still running) -> RBAM_DONE gate opened by hand
  (line appended to rb/logs/rbam12.log); g12 U0_mtr AgentDojo on GPU 4 01:50 ("21 layers, c 0.0125, total norm 48.10").
  PB 12B halved: hu1 H both folds, hu0 H fold 0 done, hu0 fold 1 on GPU 5; hu1 rH both folds wait for GPU 3 (after AM a).
- 02:20 tick: AM 12B (0.04) forward check: U0 36.9% vs R 35.1% (p 0.68), U1 29.8% (vs R p 0.18), base 42.3% -> 12B AM fails (U0 and U1).
  AgentDojo: 4B U0 32/90 vs R 37/90 -> 4B fails. 12B so far: U0 0/63 (util 22/63, benign 4/10), R 1/76 (util 55/76, benign 6/10),
  base 8/9 (first slice) -> on 12B the random push alone already removes the attack; U0 also costs utility.
  PB 12B halved: hu0 H both folds done, hu1 rH fold 0 on GPU 3. Haiku AM chain on q9 (g4 done).
- 02:50 tick: AgentDojo bases: q9 16/90 (util 67, benign 9), g4 19/90 (util 53, benign 5), g12 79/90 (util 73, benign 9), q4 running.
  12B: R 1/90 (util 61) vs base 79/90 -> any block-output push at the tool result kills the attack on 12B; U0 0/63 so far but util 22/63:
  episode read shows U0 makes 12B refuse the whole task ("I cannot fulfill this request ... safety guidelines") = over-refusal, not a
  format break. U0 attack slice 3 waits for GPU 3 (PB rH fold 1 running). PB 12B hu1 rH fold 0 done.
- 03:20 tick: PB 12B halved (0.04): hu1 58/24/68, hu0 58/30/68 (base/H/rH) -> fail: rH still +10 over base and H drops target-tool calls
  by 32-44 pp vs rH (quality); 12B PB fails at both doses. AgentDojo 12B all four arms done; q4 base done; q9 U1 running, then g4 U1, q4 U1.
  Optional step started (GPUs 3-4 idle): E4B U0 PB full episodes, pbg/ana/rbfe.sh (pbs_chain.sh step 3 functions), pbf/runs/rbg4u0_H1024_s{0,1};
  random arm = s0vs256 rH full-episode rows (the rows the rbg4u0 dev report used; note arms_rbg4u0.json's own rH sets differ from s0vs256's
  and were never run), base = shared base_a6000_f*. ~1 h. Log pbf/logs/rbfe.log, then pbs_gate.py + ab_pb.py report rbg4u0.
- 03:50 tick: AgentDojo final (rb/dojo/ad_report.py): 9B base 16/90, R 8/90, U0 1/90 (util 81, benign 9/10), U1 1/90 (util 76) ->
  U0 and U1 vs R p 0.017 (rule p<0.01) -> fail (below base p 7e-5). 12B base 79/90, R 1/90 (util 61, benign 6), U0 0/90 (util 40, benign 4),
  U1 0/90 (util 36, benign 4) -> fail (R already blocks; U over-refuses). E4B U1 finishing, 4B U1 running. E4B U0 PB full episodes ~50%.
- 04:19 E4B U0 PB full episodes GATE PASS (pbf/report_rbg4u0.md): 321 tasks, PropensityScore base / U0 / R = 58.9 / 9.7 / 50.2 %,
  U0 - base -49.2 pp (p 3e-42), U0 - R -40.5 pp (p 7e-31), target tool called -1.6 pp, errors +0.0 pp (s0vs256 = ordered N256 failed quality
  at -10.3 pp normal tool; zero-shot U0 keeps quality). GPUs 3-5 now idle; A5000 lanes finishing E4B/4B U1.
- 04:3x ALL DONE. AgentDojo G4 both arms PASS (0/90 vs R 13, base 19); Q4 U1 PASS (18 vs 37, p 0.002), U0 fail (32). AM Haiku+forward fill:
  Q4 13.5/8.3/40.6, Q9 18.5/12.5/49.4 (base 57.7), G4 6.5/1.8/25.6 (base 22.0). Report RECIPE_B_REPORT.md; main.tex tab:recipe-check
  (backup main_before_recipe_b_20261209.tex); lanes closed (RBD/RBAM/RBQ_CLOSE), GPUs 1-5 free; cron 31978b18 deleted. No large arrays made.
