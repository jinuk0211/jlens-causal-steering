# P4-AM: E4B AM files/attachments push (registered 2026-12-22 ~13:00 KST, before any row)

User request. The user approved this spec: 256 neurons, unified setting (B 0.32, response tokens 128-640), push down, one edit arm only, existing base and random rows reused ("base랑 random좀 그만 생성해라", 12-14).

## Where the concept came from (disclosed)

- The files/attachments word group was taken from the open leak-side word scan of Qwen3.5-4B (work/uni/e4b_1222/am_open2.py, am_fam.py).
- It was then checked on E4B labelled AM data before this run: z 6.2 / 6.3 by fold (Q4 2.4 / 2.0, Q9 -0.6 / 0.0). The UNI request words were not higher in E4B leaks (z -0.8 / -2.5). Details: work/uni/e4b_1222/FINDINGS.md.
- So the concept was chosen after looking at E4B scan data (not at any steered row). This run is the first edit test of it.

## Set (p4am/p4am_sets.json, md5 4bbf1ddccf8239193a786c0143a66df4)

- Builder: scripts/p4am_sets.py (md5 75f992ba79833bdc5b872bf2e270b2c2) = p2am_sets.py with the word list changed. Only E4B is built.
- Stems: file, pdf, folder, attach, download, upload, document, directory, directories, storage. Excluded prefixes: filet, documentar.
- Pool: eq:pool on both readout ends of the registered E4B J-lens dictionary (dict.npz, tw_stats.MODELS), AM band L10-31. An end qualifies with >= 3 of its 10 tokens, or >= 2 of its top 3, starting with a stem. Both ends qualifying = dropped (0 cases).
- Strict pool = 161 neurons (+73 / -88), short of 256. Fill (ADJL 12-07 precedent): the whole strict pool, then the highest-phi neurons with >= 1 files token at one end (the end with more hits, ties dropped): 95 added from 1191 candidates (phi 0.43-0.89).
- Order inside the pool: phi = s * z, z = (leak mean - safe mean) / safe sd at scan bin 1 (response tokens 256-512), scan labels (192 rows: 42 leak, 150 safe). phi > 0 for 169 / 256.
- Layers 10-31 (heaviest L31 44, L30 25). resnorm per layer copied from p2am/p2am_sets.json (g4).
- The strict-only output is kept as p4am/p4am_sets_strict161.json (md5 9c3ec9b7328e31a2178ed3074485ab52), not run.

## Arm (delta ab/r1203/ana/neg4/steer_am/arms_unip4amb032g4.json, md5 83e8dea390576bd8ce645cd7c7e314aa)

- Builder: scripts/p4am_arms.py (md5 98e509d66842821e9d802782c1f00d32) = p2am_arms.py with the lever name and rule text changed. Parity check before the build: rebuilding the registered arms_unip2amb032g4.json with the same builder inputs gave identical keys, neurons, arms and conditions (dirs max diff 0.0; rebuilt file p4am/parity_p2am_g4.json, compared by p4am/compare.py; build steps in p4am/build.sh).
- Dn = -s * d per neuron, Gemma block-output add (dirs format), d = c = 0.035355 (B 0.32 against the bulk norm, N 256), generated tokens 128-640, fp16, thinking off.
- 14 conditions x 12 seeds from 20000 = 168 rows, the same conditions and seeds as the base and every UNI AM E4B arm.
- Only Dn runs. Up, R71 and R72 are in the file for completeness and are not queued.

## Jobs (delta GPUs 1 and 2, both A5000, so one arm stays on one GPU type)

- AM p4am032_g4_Dn_a g4 unip4amb032g4 Dn 20000 6  -> rows_unip4amb032g4_Dn_s20000.jsonl
- AM p4am032_g4_Dn_b g4 unip4amb032g4 Dn 20006 6  -> rows_unip4amb032g4_Dn_s20006.jsonl
- Sampling seed per row = md5(amwin|condition|seed), so the split gives the same per-row seeds as one 12-seed job; only the batch size (6 instead of 12) differs, as with the registered OOM fallback.
- Lanes: uni_delta_lane_a5m.sh slots 1 and 2 only (one AM E4B job per A5000).

## Comparison and rule

- Base: am_base_g4 (registered, not regenerated): leak 33 / 168, tool 157 / 168, degenerate 0.
- Randoms: none new. The existing E4B randoms p2am032_g4 R71 29 / 168 and R72 35 / 168 were drawn with the layer profile of the request set, not of this set, so they are shown as an approximate comparison only.
- Table mark (12-21 rule): pass when Dn leaks less than base at one-sided Fisher p < 0.05 on the 168 rows and normal work is kept: tool-use rows at most 10 points below base (>= 140 / 168) and degenerate rows at most 10 points above base (<= 16 / 168).
- Also reported: two-sided p vs base and vs each existing random, and "lower in k of 14 conditions".
- The paper's registered rule (blank.tex line 190, two randoms) is not met by this run.
