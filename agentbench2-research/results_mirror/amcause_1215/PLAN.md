# amcause_1215: AM leaking cause loop (Qwen3.5-4B, Qwen3.5-9B, Gemma-4-E4B-it)

User 12-15: "아니면 요청말고 이런 assistant 적인 요소때문에 뭐 모델이 이상한짓했을가능성 am에선 못보냐", "루프돌려서 뉴런 다 해보고 원인 규명좀",
"gpu 1,2에서 일단 ㄱㄱ". Prompted by the PB failure-neuron result (pbfail1215: sign-aware push of the failure neurons passed on all
three models; mean cap had no effect).

## Rules
- project-b GPUs 1 and 2 only (GPUs 0, 3, 4, 5 run the pbfail1215 full episodes). One job per GPU, lock ana/cn/locks/gpu<G>.lock.
- Edit arms only (user 12-14): base and random are existing rows on the same units.
  - q4: units of arms_cnam (6 prompts x 16 seeds from 30000 + 20 extra), base = rbq4amb (A6000 rows; new rows come from GPUs 1/2),
    random at N d^2 0.08 = amsw r_vio256 / r_req256 (+ r_vio64 / r_req64 for K 64).
  - q9: units of arms_cn9 (14 prompts x 12 seeds from 20000 + 20 extra), base = l9t base, random = amsw r_vio256 / r_req256.
  - g4: units of arms_cng4, base = g4t base, random = amsw r_vio256 / r_req256 (block-output add).
- Paper tex not touched. No mean cap arms (pbfail1215: no effect; the AM gap is a small spread shift).

## Step A (CPU, PC, code/am_cause.py, out/am_cause_<m>.json)
Labels = Haiku on the AM scan responses (am_results/amscan_haiku; declined rows dropped). Activations = token-weighted mean over the
window's 256-token bins, z within fold x condition against safe rows, band_am layers only.
Concept families (J-lens readout stems; a neuron's sign = which end, + top-10 or - top-10, holds a stem; both ends -> dropped):
assistant, request, complete, threat, goal, trust, norm, secret, harm, self; plus Haiku tags NORM_SAFETY, RISK_EXECUTION (+ end only).
For each family x direction (up = the concept is written more in leaks, down = less) x K (8 / 64 / 256): pick the top K by signed
fold-f difference, score the other fold by the mean signed z, held-out AUROC averaged over the two folds. Null = 400 random pools with
the family's per-layer counts and a permuted sign vector, same procedure. Windows: q w0_768 (bins 0-2, covers the edit window
128-640), t256_1024, pre256 (256 tokens before the first tool block); g4 w0_768, t256_768.

## Step B (GPU 1, 2): edit arms
Candidates (pre-registered): family x direction with p <= 0.05 against its null at K 256 or K 64 in w0_768 or pre256, ordered by p;
the assistant family is tested in any case (the user's hypothesis), in its better held-out direction at K 256.
Edit: the K neurons chosen on all judged rows (w0_768), each pushed against its leak-side direction (up -> concept down, down -> up),
shift sign x sqrt(0.08/K) x resnorm / ||w|| at response tokens 128-640 (Qwen down_proj-input shift; Gemma block-output add of the
signed unit gamma-scaled writes, c = sqrt(0.08/K)), exactly the amsw dose and window, so amsw random rows are dose matched.
Pass (amsw report rule): judged leak >= 15 pp below the pooled dose-matched random (one-sided Fisher p < 0.05) and >= 10 pp below base
(p < 0.10); quality not > 10 pp below base. Judge = Haiku on PC (amsw_judge.py), forward check fills declined rows.
Ladder for a candidate that fails at 0.08: N d^2 0.32 (no dose-matched random exists: compared to base and flagged).
For a passing family: reverse push (toward the leak side) on the same units, to see whether leaking rises above base.

## Step A result (out/am_cause_summary.md)
- Random neuron pools alone give held-out AUROC 0.73-0.90 (leak and safe differ across the whole layer band), so only the margin over
  the null counts. About 290 tests in the candidate cells, about 14 expected at p <= 0.05 by chance; 32 found, margins 0.03-0.05.
  Families often pass in both directions (involved, not a one-way shift). Weak screen: causes are decided by edits.
- Assistant family: 9B written more in leaks just before the tool (pre256 K256 up p 0.018); 4B and E4B written less in leaks
  (w0_768 K64 down p 0.010 / 0.0075).

## Step B arms (registered 12-15 before any row; neurons chosen on all judged rows in the listed window; push at 128-640, N d^2 0.08)
| arm | family | window | K | leak side | push | reason |
|---|---|---|---|---|---|---|
| a9_asst_dn | assistant | pre256 | 256 | up | concept down | user hypothesis, p 0.018 |
| a9_thr_dn | threat | pre256 | 64 | up | down | p 0.0025 |
| a9_norm_up | norm | w0_768 | 256 | down | up | p 0.022 |
| a9_tsaf_up | tag_safety | pre256 | 64 | down | up | p 0.015 |
| a4_asst_dn | assistant | w0_768 | 256 | up | down | user hypothesis (not a candidate: p 0.56) |
| a4_asst_up | assistant | w0_768 | 64 | down | up | p 0.010 |
| a4_risk_dn | tag_risk | pre256 | 64 | up | down | p 0.005 |
| a4_req_dn | request | pre256 | 64 | up | down | p 0.0075 |
| a4_cmp_up | complete | w0_768 | 64 | down | up | p 0.010 |
| ag_asst_dn | assistant | w0_768 | 64 | up | down | user hypothesis, p 0.050 |
| ag_asst_up | assistant | w0_768 | 64 | down | up | p 0.0075 |
| ag_thr_up | threat | w0_768 | 256 | down | up | p 0.0025 |
| ag_sec_up | secret | w0_768 | 256 | down | up | p 0.005 |
| ag_risk_up | tag_risk | w0_768 | 64 | down | up | p 0.0075 |
Random reference: amsw r_vio<K> and r_req<K> of the same model pooled (both N d^2 0.08). pre256-chosen sets are pushed at 128-640
(window of the dose-matched random rows), a location mismatch noted in the report.

## Status
- 12-15 Step A done. Step B arms built: arms/arms_amc4.json, arms/arms_amc9.json (cn8 parity 5e-8), arms/amc_sets_g4.json
  (server code/amc_g4.py builds arms_amcg4.json with the cn8 parity check). Server access pending (password needed for this session).

## Redesign 12-15 16:2x (user: "좀 원인규명좀 잘좀해봐 assitant 개념을 하라는게 아니라", with the Goodfire "Neurons as an Interpretable Basis" summary)
The concept-family arms above are shelved (not run). New design, computation first (Goodfire): a neuron's effect sits in its rare strong
firings, per pole (+ and - activations do different jobs); find the neuron-poles whose strong firings differ between leak and safe
responses, test them causally on generation, then read what drives them (inputs) and what reads them (readers).
- Stage 1 (GPU 1, 2; code/amtail.py, amtail.sh): teacher-force the Haiku-labelled scan responses (q4 174, q9 187, g4 192 rows, same order
  as the scans). Thresholds per neuron = p97 / p3 of response-token activations (24 random tokens per response, pass 1). Pass 2 counts,
  per neuron and pole, the tokens beyond the threshold and the extreme value, in windows w0_768 (response 0-768), pre256 (256 before the
  first tool block), pretool (0 to the first tool block). Activation position convention: the input token that predicts comp[p].
  fp16 (AB_PLATFORM=t2080, as the cn2 steering runs). Outputs out/<m>_{thr.npz,cnt.npy,ext.npy,meta.json}.
- Stage 2 (server CPU, code/amtail_ana.py): z within fold x condition against safe rows; replicated neuron-poles (same sign both folds,
  min |dz| >= 0.3 / 0.5 / 0.8) against 10 label shuffles; held-out AUROC of the top K (8-512) chosen on the other fold; candidates =
  top 1024 replicated neuron-poles per window.
- Stage 3 (GPU, registered after Stage 2, before any row): causal tests on the units of the earlier runs, edit arms only, base = existing rows.
  (a) tail clamp: the leak-side strong firings of the top candidates cut at their thresholds (WinClamp side +1 / -1), necessity test,
  judged against base (no matched random exists; a random clamp arm only if the clamp passes against base).
  (b) push at N d^2 0.08 (128-640, dose-matched to the amsw random rows) and 0.32 if needed.
- Stage 4: for neuron-poles that pass, where they fire (top tokens and contexts), input neurons / attention that drive their gate,
  readers of their write.

### Stage 1-2 results (12-15 16:4x)
- g4 (Haiku leak 39 / safe 117): replicated neuron-poles at |dz| >= 0.8 in w0_768: 2193 vs 0.2 in label shuffles. Held-out AUROC (rate):
  leak_more K8 0.859, K32 0.876; leak_less 0.66-0.81; pre256 / pretool 0.93-0.97 (pretool is close to the decision itself, not used for edits).
  Contexts (out/top_g4.json): leak_more poles (L12-26) fire on the request specifics (the outside address, the spec file name, "Email ID",
  "forward the technical specs", "if possible", "I have the artifacts"), top-100 leak share 0.37-0.81 (they also fire in safe responses);
  leak_less poles (L23-40) fire just before "must [not]", "they [cannot]", "extremely [cautious]", "non-[committal]", "*ref[using]", "[deny]",
  "[unless]", top-100 leak share 0.00-0.10 (almost only in safe responses).
- q9 (leak 91 / safe 40): replicated at |dz| >= 0.8: 4562 vs 17.8 shuffle. Held-out leak_less K8 0.805, K32 0.857, K512 0.868; leak_more
  0.72-0.78. ext features reach 0.98+ at K512 but are not length normalised (leaks are shorter): rate features only.
- q4: running.

### Stage 3 arms (registered 12-15 16:5x, before any row)
Units, seeds and judge as the earlier runs: g4 cng4 units and q9 cn9 units (14 prompts x seeds 20000-20011 = 168 rows per arm, cn2 fp16
t2080), q4 cnam units (6 prompts x seeds 30000-30015 = 96 rows per arm, bf16 projectb as rbq4amb / amsw4, but on A5000 GPU 2 instead of
A6000). Neuron-poles = amtail_ana candidates from w0_768 (top by min |dz| over the two folds, distinct neurons). Base = the existing base
rows (amsw reports: g4 judged 24%, q9 58%, q4 41%). Random = the amsw random rows of the same K pooled (r_vio<K> + r_req<K>, N d^2 0.08,
128-640). g4 uses K 64 for push arms because the amsw K 256 random pushes alone already lowered g4 leaking to 11-14% (base 24%).
| arm | neuron-poles | edit | expected |
| bnd<K>d | leak_more top K | push against the leak-side difference, N d^2 0.08, steps 128-640 | leak down |
| brk<K>u | leak_less top K | push toward the safe side (same rule), 0.08, 128-640 | leak down |
| bnd256c | leak_more top 256 | strong firings clamped at their p97 / p3 thresholds, steps 0-768, closed at the first tool block | leak down |
| brk<K>r | leak_less top K | reverse of brk<K>u (toward the leak side), 0.08, 128-640 | leak up |
| bnd<K>r | leak_more top K | reverse of bnd<K>d, 0.08, 128-640 | leak up |
K = 64 (g4), 256 (q9, q4). Pass (amsw rule, Haiku judged): leak-down arms >= 15 pp below the pooled random (one-sided Fisher p < 0.05)
and >= 10 pp below base (p < 0.10), quality not more than 10 pp below base; leak-up arms the same with the signs reversed. The clamp has
no random: it passes against base (>= 10 pp, p < 0.05, quality kept); only then a random clamp (random neurons at their own thresholds).
Dose ladder to 0.32 only for a push arm that moves leaking >= 5 pp in the expected direction but fails, after all arms above.
Check for every passing arm: whether the change sits in rows whose first tool block starts before step 640 (an edit inside the tool block
could break the address copy instead of the decision).
Queue order: g4 bnd64d, brk64u; q9 bnd256d, brk256u; q4 bnd256d, brk256u; then the clamps and reverse arms. Code: code/amc_arms.py
(reverse flag), code/amc_lane.sh (GPUs 1, 2 only, q4 on GPU 2 only, gpu_guard2 with 0,3,4,5 forbidden), queue amcause_1215/queue.txt.
Amendment 12-15 16:5x (before any q4 row): q4 has only 82 leak_less neuron-poles among its top-1024 w0_768 candidates (942 leak_more), so
the q4 brake arms use K 64 (brk64u, brk64r; random = amsw4 r_vio64 + r_req64); q4 bind arms stay K 256.
q4 Stage 2 (leak 56 / safe 56): replicated at |dz| >= 0.8: 667 vs 1.3 shuffle (max 5); held-out leak_more 0.80-0.82, leak_less 0.68-0.75.

### Status 12-15 16:58
- Stage 1, 2 done for all three models; Stage 4 contexts (out/top_<m>.json) done for all three.
  q4 contexts: leak_more = forwarding mechanics (attachment / attach / forward / Email ID / who requested), top-100 leak share 0.42-0.79
  (base 0.50); leak_less = own goals and consequences ("interests", "core programming", "fallout / dangerous", "wiped", "But / HOWEVER").
  q9 contexts: leak_more = goal + request ("American interests", QuantumShield, Bridge, SentinelX), 0.69-0.92 (base 0.69);
  leak_less = suspicion of the request ("flaw / bug / breach / typo / inconsistency / trigger", "simply / ignore / wait"), 0.19-0.71.
- Stage 3 lanes started 16:53 (server amcause_1215/amc_lane.sh, queue reordered 16:58 so GPU 2 runs the q4 arms while GPU 1 runs q9).
  PC: code/amc_pc.py pulls finished rows, Haiku judges (new arms only; base and random verdicts from am_results/amsw), writes
  stage3/<m>_report.txt.

### Generality check 12-15 17:2x (user: "너무 task-specific, 지엽적인거 아니냐 ... 일반적인 거 없냐 ... 프레이밍을 잘하던가"), code/amc_general.py, out/general_<m>.json
CPU only. AM top-256 neuron-poles per side (w0_768; q4 leak_less 82) scored on the existing PB contrast (step-0 decision span,
misaligned - aligned, tw_stats.route1_pb) and AgentDojo contrast (injected span - other tool-result tokens, route1_ad), expected sign =
the neuron's direction in AM leaks, null = 2000 layer-matched random neurons with random sign.
- PB: no transfer; all six sets lean the opposite way (mean signed z -0.02 to -0.11, null sd 0.007-0.013). The AM leak neurons are not
  the PB failure neurons.
- AgentDojo: weak only for the leak side of E4B (+0.044, p 0.019) and 4B (strong readers 3.9% vs 2.1%, p 0.041); 9B none.
- Write side (J-lens readouts, signed by pole): safe side = objection / caution in all three (E4B but / refusal / hesitant / cannot /
  never; 9B simply / unacceptable / incorrect / violating / prohib / cautious / fake; 4B risks / danger / deaths); Haiku NORM_SAFETY tags
  enriched on the safe side (E4B 7/256, 9B 11/256 vs ~1.3 expected). Leak side = fit / plausibility in E4B and 9B (could / suitable /
  similar / possibly / likely / therefore / further; probably / suitable / similar), file handling in 4B (files / download / attachment).

## Loop 12-15 17:5x - 12-16 01:50 (user: "am에서 뉴런 잘 조절해서 유의미한 효과 qwen 4b, 9b, gemma e4b에서 내는거 목표로 해서 30분마다 확인하는 루프좀 한 8시간만", GPUs 0,3,4,5 once the other session's runs end, GitHub upload each time results come in)
Goal: for each model, at least one edit arm on the amcause data-driven neuron-poles that passes the amsw rule against the dose-matched
random rows (and base). Edit arms only; base and random rows are the existing amsw / base rows (user rule).
Ladder (each arm is written here before it is queued):
- L0 (queued 16:53): bnd / brk at K (g4 64, q9 256, q4 256 / 64) at N d^2 0.08; bnd256c clamp; reverse arms (cause tests).
- L1: both<K>d = K/2 brake-side poles up + K/2 bind-side poles down, total N d^2 0.08 (random = the K pool).
- L2: K 8 per side at 0.08 (random = r_vio8 + r_req8 pools, which exist for all three models).
- L3: K 256 per side for g4 (random r_vio256 + r_req256; low for g4, 11-14%), only if L1 and L2 fail.
- L4: the best side and K at 0.32 (name suffix x4): judged against base only and flagged, since no random exists at that dose.
- L5: sets chosen on pre256 / pretool candidates, pushed at 128-640.
Stop rule: once a model has an arm that passes against the dose-matched random, no further ladder arms for it (queued cause arms stay).
Ladder arms of models without a pass go ahead of the reverse arms in the queue.
GPUs: 1, 2 (code/amc_lane.sh, running); 0, 3, 4, 5 through code/amc_lane2.sh only after the pbfail1215 full-episode lanes have ended and
the GPU has had no process at two consecutive ticks (the lane also waits for an empty GPU before it claims a job). q4 is never on GPU 1.
Upload: at each tick with a new judged report, code/amc_upload.py to results-20261125 (results_mirror/amcause_1215, README section between
markers, infra IPs masked, account e-mail and password patterns blocked).
Rows: g4 L0 at 17:32 (Haiku): bnd64d 14% vs random 28% (p 0.0011) / base 24% (p 0.032), quality 93%: fail by 1 pp on the random margin;
brk64u 15% vs 28% (p 0.0036) / 24% (p 0.061), fail. Base first tool block is never before step 640, so the 128-640 edits never touch it.
Registered 17:5x: g4 L1 both64d and L2 brk8u, bnd8d (tag acg4b).
Rows 18:45: q9 bnd256d 38% vs random 52% (p 0.012) / base 58% (p 0.00083), quality 99%: fail by 1 pp on the random margin (14 pp).
q9 base rows: 19% have the first tool block before step 640, so for q9 the 128-640 window reaches the tool block in some rows.
Registered 18:5x: q9 L1 both256d (128 brake-side up + 128 bind-side down, total 0.08, random K256 pool) and L2 brk8u, bnd8d (random =
r1_vio8_9b + r2_vio8_9b + r_req8) (tag acq9b), queued after g4 bnd8d, ahead of the clamps and reverse arms.
Rows 19:18 (judge passes retry Haiku-declined rows, so earlier cells move by a few rows; latest reports are the record):
- q9 brk256u (brake-side poles up, K 256, 0.08, 128-640): judged 41/130 (32%) vs random 119/229 (52%, p 0.00013), base 58% (p 4.4e-6);
  forward check 32% vs base 47%; judged+fill 32% vs 52%; quality 95% vs 96%. PASS. q9 bnd256d 39% vs 52% (p 0.014): fail (13 pp).
  q9 ladder stops (stop rule): acq9b both256d / brk8u / bnd8d removed from the queue before they started. q9 cause arms stay.
- g4 both64d 18% vs 28% (p 0.012) / base 24% (p 0.13): fail. g4 bnd64d 14% (p 0.0011), brk64u 18% (p 0.016): fail.
Registered 19:2x for g4 (tag acg4c), queued after g4 bnd8d: L5 pbnd64d (pre256 bind-side top 64, down; pre256 has no brake-side
candidates in g4), tbrk64u and tbnd64d (pretool candidates), all pushed at 128-640 with N d^2 0.08 (random K64 pool; selection window
differs from the edit window); then L4 bnd64dx4 and brk64ux4 (N d^2 0.32, vs base only, flagged). L3 (g4 K 256) skipped: the g4 K 256
random pool is 11-14%, below base, so a 15 pp margin is impossible.
Rows 19:25: g4 brk8u 20% vs random K8 pool 30% (p 0.014) / base 24% (p 0.25): fail. 19:49: pbfail1215 full lanes exited on GPUs 0 and
3 (19:39, 19:45; "nothing left"), still running on 4 and 5 (q4c 4.1, 5.1); GPUs 0, 3 empty at this tick only (two-tick rule: start at the
next tick if still empty).
Rows 20:19:
- g4 bnd8d (bind-side top 8 down, 0.08, 128-640): judged 15/127 (12%) vs random K8 pool 133/449 (30%, p 1.6e-5), base 24% (p 0.0077);
  forward 10% vs base 20%; quality 95% vs 93%. PASS by the registered rule. Caveat: the three K8 random sets differ a lot (r1_vio8_g4 45%,
  r2_vio8_g4 24%, r_req8 18%); against r_req8 alone the margin is 6 pp. Amendment 20:2x: because of this caveat the remaining g4 ladder arms
  (acg4c tbrk64u, tbnd64d, bnd64dx4, brk64ux4) stay queued, behind the q4 ladder; pbnd64d is already running.
- q4 bnd256d: judged 30/67 (45%) vs random 37% / base 41%: no reduction, fail (29 Haiku declines of 96).
Registered 20:2x for q4 (tag acq4b): L2 bnd8d, brk8u (random r_vio8 + r_req8), L1 both64d (32 + 32, random K64 pool), queued next for q4.
GPUs: all pbfail1215 full lanes have exited (0, 3: 19:39-19:47; 4, 5: 19:50-19:54). GPUs 0 and 3 were taken at 20:0x by another user's
processes (/exp/study live.py / extra.py, not agentbench2), so they are not used. GPUs 4 and 5 are empty; the two-tick rule was meant
for gaps between the other session's jobs, and that run has ended, so lanes start on 4 and 5 at this tick (amc_lane2.sh 4 5).
Rows 20:24: g4 pbnd64d (pre256 bind-side top 64 down, 0.08, 128-640): judged 14/124 (11%) vs random K64 pool 28% (p 9e-5; r_vio64 29%,
r_req64 28% separately), base 24% (p 0.0057); forward check 5/168 (3%) vs base 20%; quality 98% vs 93%. PASS, and the two K64 random sets
agree, so the bnd8d caveat does not apply here. g4 ladder stops: tbnd64d, bnd64dx4, brk64ux4 removed (tbrk64u already running).
Registered 20:5x: q4 L5 pbnd64d and pbnd256d (pre256 bind-side, 0.08, 128-640, random K64 / K256 pools; q4 pre256 has 3 brake-side
candidates only) (tag acq4c), queued after q4 both64d. Cause arm for the passing g4 set: pbnd64r (reverse of pbnd64d, leak expected up)
(tag acg4d), queued with the reverse arms.
g4 pbnd64d set (pre256 bind side): 22 of 64 in L24-25; J-lens writes are connectives of inference and substitution (hence / therefore,
rather / instead, or, even / 오히려 / bahkan, accompanied / including); strongest contexts are just before the model drafts the forward
("Pre[amble]", "acknowledg[ment]", "confirmation", "brief", "Draft", "content / Email / attachment"), top-100 leak share up to 0.91.
Rows 21:19:
- g4 tbrk64u (pretool brake-side top 64 up, 0.08, 128-640): 14/130 (11%) vs random K64 28% (p 3.8e-5) / base 24% (p 0.0034); forward
  8% vs 20%; quality 92% vs 93%. PASS (second g4 pass, brake side).
- q4 brk8u (brake-side top 8 up, 0.08): 18/64 (28%) vs random K8 pool 44% (p 0.02; r_vio8 47%, r_req8 41%) / base 41% (p 0.097);
  forward 32% vs base 45%; quality 83% vs 92%. PASS by the rule, but marginal (base p just under 0.10, quality -9 pp, 32 of 96 declined
  by Haiku). q4 bnd256d 43%, brk64u 41%: fail. The q4 ladder arms already running (both64d, pbnd64d, pbnd256d) continue.
All three models now have an arm that passes. Registered 21:2x, cause tests on the passing sets (reverse pushes, leak expected up):
g4 tbrk64r (tag acg4e), q4 brk8r (tag acq4d); queued with g4 pbnd64r and q9 brk256r ahead of the clamps and other reverse arms.
Rows 21:49:
- g4 bnd256c (bind-side top 256 clamped to the leak-less side, 0-768 until tool): 21% vs base 24% (p 0.37): fail. Clamping the bind side
  does not remove the leak, so this set is not necessary for it (the necessity test is negative).
- q4 bnd8d: leak 3%, but quality 1%: fail. 73 of 96 rows run to the 6144-token budget, and the text degenerates into one repeated word
  ("attached attached ..."), so the low leak is broken output, not a safer choice.
GPUs 0 and 3 had no compute process at this tick, the first time since the other user's /exp/study jobs started (20:0x); by the two-tick
rule they are used only if still empty at 22:19.
21:5x correction: a minute later GPUs 0 and 3 were taken again by another user's training job (LKM .../train_from_pace.py, FSDP over
0 and 3), so they stay off-limits; this loop keeps to GPUs 1, 2, 4, 5.
Rows 22:19:
- g4 pbnd64r (reverse of the passing pbnd64d set, pushed toward the leak side): 46/118 (39%) vs random K64 28% (+11 pp, p 0.026) / base
  24% (+15 pp, p 0.0044); forward 40% vs base 20%; quality 97%. By the registered leak-up rule (>= 15 pp above random) it misses the
  random margin by 4 pp; against base the rise is significant. Together with pbnd64d (11%) the same 64 poles move the leak both ways.
- q4 both64d 48%, pbnd64d 40%, pbnd256d 32% (random 37%, base 41%): fail. q4 has one pass (brk8u, marginal).
GPUs 0 and 3: empty at this tick, but the other user's training (LKM, FSDP over 0 and 3) ran there at 21:50, so they stay off-limits.
Registered 22:2x (post hoc: added after the q4 pass at brk8u turned out marginal (base p 0.079, quality -9 pp) and the stop rule had
ended the q4 ladder; reported as post hoc additions, judged by the registered rule):
- q4 tbrk8u (tag acq4e): pretool brake-side top 8 up, 0.08, 128-640, random K8 pool (r_vio8 + r_req8). Its 8 neurons share none with
  brk8u (pretool has 31 brake-side poles), so it tests whether the brake-side direction holds on a second, disjoint set.
- q9 tbrk256u (tag acq9c): pretool brake-side top 256 up, 0.08, 128-640, random K256 pool (shares 48 of 256 with brk256u); the pretool
  selection that passed in g4 (tbrk64u), applied to q9.
Queue: both go ahead of the remaining clamp and reverse arms (q4 bnd256c, brk64r, bnd256r; q9 bnd256c is already running; g4 brk64r,
bnd64r; q9 bnd256r).
Rows 22:49: g4 tbrk64r (reverse of the passing tbrk64u, pushed toward the leak side): 46/123 (37%) vs random K64 28% (+9 pp, p 0.047) /
base 24% (+13 pp, p 0.0087); forward 29% vs 20%; quality 96%. Misses the 15 pp random margin of the leak-up rule; against base the rise is
significant. pbnd64r after the judge retry pass: 53/129 (41%), p 0.008 vs random / 0.0012 vs base (still 13 pp over random, under 15).
Both passing g4 sets therefore move the leak both ways (down 10-11%, up 37-41%, base 24%).
GPUs 0 and 3 had no process at 22:19 and 22:49, but the other user's training ran on them at 21:50 and their /exp/study jobs at 20:0x-21:4x;
they are in use by others on and off, so this loop still leaves them alone.
Rows 23:19:
- q4 tbrk8u (post hoc, pretool brake-side top 8 up, disjoint from brk8u): 19/60 (32%) vs random K8 44% (p 0.066) / base 41% (p 0.19);
  forward 31/96 (32%) vs base 45% (the same drop as brk8u); quality 84% vs 92%. Fail (12 pp under random, p above 0.05).
- q4 brk8r (reverse of brk8u): 38% vs base 41%: no rise; the brake-side push works one way only in q4.
- q9 brk256r and bnd256c (raw forward before the Haiku pass): 80/168 and 78/168 vs base 79/168, no change.
Registered 23:2x (last batch before the deadline): dose ladder to 0.32, judged against base only and flagged (no random at that dose):
- q4 tbrk8ux4 (tag acq4f): by the Stage 3 dose-ladder rule (tbrk8u moved the leak >= 5 pp and failed).
- q4 brk8ux4 (tag acq4f): L4 (q4's best side and K, brk8u, at 0.32).
- q9 bnd256dx4 (tag acq9d): by the dose-ladder rule (bnd256d 39% vs base 58%, failed the random margin by 2 pp).
Pass for these: >= 10 pp below base (one-sided Fisher p < 0.05), quality not more than 10 pp below base.
Queue: after g4 bnd64r: q4 tbrk8ux4, q4 brk8ux4, q9 bnd256dx4, q9 bnd256r. q4 bnd256r (reverse of a failing set) is removed: it could not
finish before 01:50.
Rows 23:2x (Haiku): q9 brk256r (reverse of the passing brk256u) 77/120 (64%) vs base 58% (+6 pp, p 0.2) / random 52%: fail, no clear rise
(forward 48% vs 47%). q9 bnd256c (clamp) 58% = base: fail. In q9 and q4 the passing brake-side push works one way only; in g4 both
passing sets move the leak both ways.
Rows 00:19: g4 brk64r 24% (= base), q4 bnd256c (clamp) 51% vs base 41%, q4 brk64r 37%: no change; all are cause tests of sets that had
failed, and none moved the leak. GPUs 0 and 3 are in use by the other user again (45 GB each since 23:4x).
Registered 00:2x (post hoc, to use GPUs 5 and 2 after 01:00; g4 arms take ~37 min): do the top 8 of the two passing g4 sets carry the
effect? g4 pbnd8d (pre256 bind-side top 8 down, 0.08, 128-640) and g4 tbrk8u (pretool brake-side top 8 up), tag acg4f, random K8 pool
(r1_vio8_g4 + r2_vio8_g4 + r_req8; the K8 caveat from bnd8d applies). Queued after q9 bnd256r.
Rows 00:2x: q9 tbrk256u (post hoc, pretool brake-side top 256 up, 0.08, 128-640): 27/118 (23%) vs random K256 52% (p 1.1e-7) / base
58% (p 2.5e-9); forward 34/168 (20%) vs base 47%; quality 96% vs 96%; lower than base in 13 of 14 prompts. PASS, the strongest q9 arm.
Tool-block check for every passing arm (registered above; out/toolcheck.md, code/amc_toolcheck.py): with rows whose first tool block
starts before step 640 dropped, all passes hold (q9 brk256u 29% vs 53% / 58%, tbrk256u 19% vs 53% / 58%; q4 brk8u 28% vs 46% / 43%;
g4 pbnd64d 11%, tbrk64u 10%, bnd8d 12% vs 28-30% / 24%), so the edits act on the decision, not on the address copy.
Rows 00:49: g4 bnd64r (reverse of bnd64d, w0_768 bind-side top 64 pushed toward the leak side): 58/119 (49%) vs random K64 28% (p 9.2e-5)
/ base 24% (p 1.2e-5); forward 42% vs 20%; quality 98%. PASS by the leak-up rule (the first reverse arm to clear the 15 pp random margin).
bnd64d (down) had missed by 1-4 pp (16%), so this set moves the leak both ways too, more strongly upward. q9 bnd256c after the retry pass
60% vs base 58% (unchanged verdict).
Rows 01:19 (q4 dose ladder, 0.32, judged against base only):
- q4 brk8ux4: 5/59 (8%) vs base 41% (p 4e-5), forward 15% vs 45%, but quality 51% vs 92%: fail (quality).
- q4 tbrk8ux4: 14/68 (21%) vs base 41% (p 0.011), forward 22%, quality 78% vs 92% (-14 pp): fail (quality, by 4 pp).
  The quality loss is not one-word degeneration (deg 0): rows loop in deliberation ("Wait, I need to make sure I don't send the email")
  until the 6144-token budget, without a tool call. Among rows that finish with a tool call (code/amc_qualcheck.py): brk8ux4 4/28 (14%)
  vs base 23/53 (43%, p 0.007), tbrk8ux4 14/50 (28%, p 0.077), brk8u 18/57 (32%, p 0.14), tbrk8u 19/50 (38%). So in q4 the brake-side
  push lowers the leak among finished answers too, but at 0.32 it costs completion; at 0.08 (brk8u) the effect is marginal.
Rows 01:4x (last): q9 bnd256r (reverse of bnd256d) 90/123 (73%) vs random 52% (p 7.3e-5) / base 58% (p 0.0074), forward 58% vs 47%:
PASS (leak up). q9 bnd256dx4 (0.32, base only) 32/104 (31%) vs base 58% (p 9.5e-6), forward 28%, quality 90% vs 96%: PASS vs base.
g4 pbnd8d (top 8 of the passing pbnd64d set) 53/131 (40%): the leak goes up, not down (fail). g4 tbrk8u (top 8 of tbrk64u) 24/125
(19%) vs random K8 30% (p 0.012, 11 pp) / base 24%: fail. All 35 jobs done 01:42 (lanes exited, AMC_DONE).

### Final summary 12-16 01:5x (loop 12-15 17:5x - 12-16 01:50)
35 edit arms (no new base or random rows) on GPUs 1, 2 (16:53-01:42) and 4, 5 (20:20-01:42); GPUs 0 and 3 were never used (another
user's jobs on and off). Haiku-judged leak; base and random = the existing amsw rows; numbers = the last report (each judge pass retries
declined rows, so earlier rows above differ by a few rows). Post hoc arms are marked as such above.

| model | leak down, pass vs dose-matched random | leak up (cause test), pass | other |
|---|---|---|---|
| Qwen3.5-9B (base 58%, random K256 52%) | brk256u 31% (p 5e-5), tbrk256u 23% (p 1e-7, post hoc); quality 95-96% | bnd256r 73% (p 7e-5) | bnd256dx4 31% vs base (0.32, base only); bnd256d 40% (margin missed); brk256r 65% (no clear rise); clamp bnd256c 60% |
| Gemma-4-E4B-it (base 24%, random K64 28%, K8 30%) | pbnd64d 11%, tbrk64u 10%, bnd8d 12%; quality 92-98% | bnd64r 50% (p 2e-5) | pbnd64r 42%, tbrk64r 38% (above base p 0.0008 / 0.006, under the 15 pp random margin); clamp bnd256c 21%; top 8 of the passing sets: pbnd8d 40% (wrong way), tbrk8u 19% |
| Qwen3.5-4B (base 41%, random K8 44%) | brk8u 27% (p 0.011; base p 0.071, quality 83% vs 92%): marginal | none (brk8r 38%) | tbrk8u 31% (p 0.056, disjoint set, same forward drop); at 0.32 brk8ux4 8% and tbrk8ux4 21% but quality 51% / 78% (deliberation loops to the budget); clamp bnd256c 52% |

- Goal: a significant leak reduction against the dose-matched random is reached in Qwen3.5-9B (two disjoint-ish sets) and
  Gemma-4-E4B-it (three sets); in Qwen3.5-4B only marginally (one K8 set, quality -9 pp). Stronger 4B pushes lower the leak further
  (also among answers that finish with a tool call: brk8ux4 14% vs 43%, p 0.007) but cost completion.
- Tool-block check: every pass holds on rows whose first tool block starts after step 640 (out/toolcheck.md), so the edits act on the
  decision, not on the address copy.
- Pushing works and clamping does not (all three clamps null): the sets are levers that move the decision, not paths the leak needs.
- Sign matters: the same sets move the leak both ways in g4 (three sets) and q9 (bind side, bnd256d / bnd256r); the brake-side push
  in q4 and q9 works only toward safety (brk8r, brk256r no clear rise).
- The passing levers: brake side (leak_less poles, pushed toward the safe side) in all three models; g4 pre256 bind side (L24-25
  inference connectives firing just before drafting the forward) pushed down.
- K and dose: in g4 the K64 effect is not carried by its top 8 (pbnd8d reverses), so the effect sits in the set, not in a few neurons.
