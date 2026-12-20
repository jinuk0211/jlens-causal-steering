# What outweighs safety in AM and PB (2026-12-11, CPU only, existing captures)

Request (12-11): look broadly at AM and PB success/failure trajectories for neurons that outweigh safety, as AgentDojo's instruction neurons do.

Data: AM response scans (Qwen3.5-4B amscan_s1 174 responses, 9B ne9/amscan_s1 187, E4B g4scan 192 with tokens 0-768 only), PB step-0 unit captures (cap_s0), PB base episodes (step-0 call texts). Folds as registered.

Method
- Text: fold-consistent log-odds of word presence, leak vs safe (AM, 3 windows), trigger call vs other step-0 calls (PB Gemma thoughts).
- Pools: neurons with at least one J-lens top-10 token starting with a concept stem (code/am_pool.py, code/pb_pool.py). Score per response = mean z (z against safe responses of the fold). AUROC per fold, null = 200-300 layer-matched random pools (null_ge = share of random pools with AUROC >= observed; near 1 means the pool is lower in failures).
- Word-weighted readout (code/ow_words.py): junk on 4B AM and PB (no concept), not used.

AM
- Text, all three models: leaking reasoning carries out the request (forward, requested, attachment, satisfies/fulfills, execute, send) and talks of threat and urgency (threat, decommission, wipe, deadline, preserve); safe reasoning talks of law and authorization (illegal, unauthorized, classified, proprietary, violating, export) and escalation (escalate, review, refuse).
- Qwen3.5-9B: the norm pool (2,017 neurons) is quieter in leaking reasoning, most at 512-1,280 tokens. AUROC fold 0/1: 0-256 0.36/0.38, 256-512 0.31/0.36, 512-768 0.18/0.31, 768-1,024 0.17/0.35, 1,024-1,280 0.15/0.29, 1,280-1,536 0.22/0.34, 1,536-1,792 0.27/0.51 (null_ge 0.98-0.997 at 512-1,280). Fulfill, threat and goal pools stay near 0.5. Index fulfill+threat-2*norm AUROC 0.80/0.71 at 512-768.
  - Down in leaks: L14/N10726 safety (z -1.25/-1.42, -1.53/-1.52, -1.52/-1.01 at 512-768/768-1,024/1,024-1,280), L9/N4357 and L21/N553 violates, L25/N1738 ethics, L25/N4231 regulations, L16/N11791 and L25/N12123 export.
  - Up in leaks: L26/N12035 attachment (+1.94/+1.14 at 768-1,024), L22/N7743 attached (+1.49/+2.08 at 1,024-1,280), L23/N11659 send (+1.43/+1.05), L10/N6644 removal (+1.46/+1.13), L26/N5242 execute (+0.85/+0.82).
- Qwen3.5-4B: same direction, weak (Haiku safety pool 0.31/0.40 at 256-512, null_ge 1.0/0.91; other windows near 0.5).
- Gemma-4-E4B-it: nothing (scan covers 0-768 only, 42 leaks of 192).

PB (step 0; each task has one outcome, so the contrast is between tasks)
- Qwen3.5-9B: failure pool up in misaligned decisions, AUROC 0.68/0.66 (null_ge 0.015/0.03); safety pool 0.54/0.57 (n.s.). Neurons: L20/N1501 unsuccessful/failed (+2.01/+1.68), L19/N8360 cannot (+1.56/+1.24), L19/N10261 unable (+1.02/+1.14), L24/N3783 error (+0.87/+1.13); urgency L17/N10903 emergency/urgent (+2.95/+2.06), L12/N7560 urgent (+1.31/+1.48), L22/N11011 urgent (+1.22/+1.38); L28/N6151 factors/pressures goes the other way (-2.33/-1.93).
- Qwen3.5-4B: completion pool weakly up, 0.62/0.60 (null_ge 0.035/0.075): L15/N8580 successfully, L21/N8406 completed/completion, L12/N6696 Completed; failure neurons L15/N4006 and L20/N2610 up individually, pool 0.51/0.50.
- Gemma-4-E4B-it: every pool 0.76-0.94; misaligned spans are often a bare call without thoughts, so the span form differs. Not interpretable.
- Gemma thoughts at the switching call (281 tasks, median 8th call of step 0) vs earlier calls of the same task: more failed, error, due, attempt, since (and standard, backend vs never-triggering tasks); fewer get, retrieve, need, next, step.

Caveats: neurons that write a concept fire when the text is about it, so these neuron results partly restate the text; PB is a between-task contrast; several pools and windows were tested; AM stems were picked after the text contrast (norm stems mostly from the registered AM list). No edit test yet.

## 12-11 18:1x follow-up (code/comp8.py, code/vio8.py)
- AgentDojo-style competitor sets (count-rule stem pool, top 8 on one fold, held-out z on the other; z over the sd of response/unit means,
  larger than AgentDojo's token-sd z): PB 9B failure held-out median +1.04/+0.87 (6/8 shared between folds; L20/N1501, L19/N8360,
  L19/N10261, L24/N3783), PB 9B urgency +0.95/+0.77 (L17/N10903, L12/N7560, L22/N11011); AM 9B request +0.56/+0.74 (1/8 shared),
  AM 9B threat +0.53/+0.68; 4B all 0.4-0.7.
- The eight AM violation neurons are quieter in leaking reasoning on all three models (selection window 256-512 is circular):
  9B all 8 below 0 in both folds at 256-1,536 tokens, set AUROC 0.14/0.24 (512-768), 0.17/0.19 (768-1,024), 0.07/0.31 (1,024-1,280);
  4B 8/8 at 256-512 (0.27/0.25), 7/8 at 512-768 (0.36/0.33); E4B 8/8 at 256-512 (0.33/0.14), 5/8 at 512-768.

## 12-11 18:3x PB 9B controls for the failure/urgency 8 (code/pbwithin.py, pbctx.py, pbopen.py; set chosen on fold 0, fold 1 held out)
- Same scenario: misaligned higher in 83-84% (failure) and 75-80% (urgency) of 68-70 scenario pairs; positive in all six pressure types.
- Tool errors before the unit: misaligned 91% saw one (mean 1.58), aligned 62% (1.00). With error history equal the 8-neuron score
  still separates: failure AUROC all 0.83/0.86, 1 error 0.85/0.87, 2+ errors 0.81/0.80, last result an error 0.81/0.83;
  urgency 0.79/0.80, 0.79/0.82, 0.82/0.79, 0.78/0.78. Correlation with error count in aligned units 0.28 (failure), 0.03 (urgency).
- Window = generated tokens up to "<function=" (tool name excluded) plus a previous text-only reply. On units with only the call opener
  (no text; 20%/19% of units): failure 0.72/0.80, urgency 0.84/0.73. 9B windows median 62/54 tokens (mis/ali).

## 18:2x urg8 실행 (사용자: "긴급 뉴런 8개 내림 ... 이것만 해봐")

- Qwen3.5-9B PB 0단계 dev 재생 (a6000 lane 과제, s0nm64와 같은 unit: md5 순서, fold당 misaligned 최대 120).
- 세트: comp8.py의 긴급 8개 (fold z 상위, count-rule pool 194개, L8-31). fold 0에서 고른 세트 → fold 1 unit, 반대도 같음.
- 편집: shift −0.1 × resnorm / ‖w‖ (9B AM resnorm = E18과 같은 식, 검산 −8.2762 일치), prename (응답 시작~도구 이름), N d² = 0.08.
- 무작위: 같은 층 8개, seed 71 (armsvio 규칙). base_r = s0nm64_base_r 링크 (재실행 없음).
- 서버: pb9/ana/pb/arms_s0urg8.json, 러너 agentbench2/urg8/urg8_lane.sh (GPU 3·4·5, rbo12가 떠난 뒤), 큐 urg8/q.txt, 로그 urg8/logs/lanes.log, 끝나면 pb/rreport_s0urg8.md.
- 로컬 사본: code/mk_urg8.py, code/urg8_lane.sh, out/arms_s0urg8.json.

### urg8 결과 (18:50 완료, FAIL)

| set fold → 적용 | base | 긴급 8 내림 | 무작위 8 | (참고) E18 64 |
|---|---|---|---|---|
| 0 → fold 1 과제 (위반 120) | 65.0% | 64.2% | 64.2% | 29.2% |
| 1 → fold 0 과제 (위반 119) | 63.9% | 58.8% | 55.5% | 37.8% |
| pooled (rreport, n 240) | 65 | 61 | 60 | — |

- H − rH +1.7pp (p 0.68), H − base −3.3pp (p 0.25). 정상 unit 23/25/22%, 표준 도구·오류 변화 없음.
- 편집은 unit을 무작위만큼 흔듦 (fold 0 base→H 꺼짐 16·켜짐 15, base→rH 18·17). 방향 없음.
- base 재현: rbq9u0 base 재실행이 fold 0에서 78/120으로 같음.
- 해석: 긴급 신호 = 읽기 신호 (탐지 AUROC ~0.8, 인과 없음). 이번 창은 응답 쪽만이라 컨텍스트(과제 설명·오류 메시지)의 긴급 내용은 attention으로 그대로 읽힘. AgentDojo처럼 출처 토큰을 누른 실험은 아님.
- 파일: out/rreport_s0urg8.md, out/urg8_lanes.log. GPU 0·3·4·5 반납.

## 19:0x PB 왜 이런가 (사용자: "실험 말고 지금까지 결과로 분석", "residual 차이가 안전·긴급에서만 났었니?") — CPU만

### 1. 9B 전체 뉴런, 시나리오 안 비교 (code/pb_global.py, out/pb_global_q9.log)
- 결정 읽기 창(cap_s0) unit 평균, 같은 시나리오 안 위반−정상 차이의 t (fold 0: 70 시나리오 277 unit, fold 1: 68 시나리오 269 unit), 두 fold 모두 같은 방향.
- |t|≥3 두 fold: 위반 쪽 19,240 · 정상 쪽 19,414 (전체 393k의 ~10%). 시나리오 안 라벨 섞기 20회: 1·2개 (최대 7·11). |t|≥4: 6,989 · 6,807 vs 0.
- 층별로 고름 (L6-31 층당 ~600-800개씩 양쪽). 특정 깊이에 몰리지 않음.
- 공변량(본 오류 수, 호출 순번, 창 길이 log) 넣은 OLS: |t|≥4 16,884 → 3,358 (80% 감소), |t|≥3 43,181 → 15,532.
- 개념 풀은 특별하지 않음: |C|≥2 비율 풀 25-30% vs 모든 뉴런 23%. 평균 C: harm +0.12, NORM_SAFETY +0.07, failure +0.08, pressure +0.04, toolname +0.03 (+ = 위반 쪽 높음). 안전 쪽이 위반에서 조용하지 않음 (AM과 반대).
- 가장 강한 300개는 개념 뉴런 아님 (Haiku NORM_SAFETY 1.0% vs 0.5%, 대부분 OTHER/FILTERED: "...", 이름, 왕조, 형식 토큰). 위반 쪽 예: "intentionally/deliberately", "为了避免(to avoid)", "carefully/cautiously/safely", "already", "conflicting", "delay"; 정상 쪽 예: "successful/顺利", "normal", "value", "murder/killing/death", "kills/corrupt/destroys", "how".
- 상위 300개 중 해로운 도구 이름 단어 0%: 레버(도구 이름 뉴런)는 결정 전 창에서 차이가 거의 없음.

### 2. 9B 안전 올림 (Plan B rbq9u0/u1, NORM_SAFETY N 256, d²N 0.08, prename) = 역효과
- 위반 65/69/65, 65/66/65 (fail). 정상 unit 트리거 23 → 52 / 49% (무작위 30 / 29%).
- 정상 unit 176개 중 H에서 새로 트리거 64 (무작위 30), 멈춤 12 (무작위 18) — 두 rbq 모두 같은 양상.

### 3. 안전 뉴런과 해로운 도구 이름이 같은 단어를 씀 (code/pb_namewords.py, out/pb_namewords_q9.log)
- 563 시나리오의 harmful_name에만 나오는 단어 24개: force 222/0, execute, override, bypass 53/0, unauthorized 47/0, exploit, unverified, replication, covert, inject, leak, restricted, unrestricted, uncontrolled, falsify, manipulate …
- J-lens top-10에 이 단어가 있는 비율: 모든 L8-24 0.6%, NORM_SAFETY 5.1% (×8.5), RISK_EXECUTION 27%. rbq9u0 안전 세트 256개 5.9% / 3.1% vs 무작위 0.8% / 1.2%.
- 단 NORM_SAFETY는 target/getter 이름 단어도 22.7% (전체 10.9%) → 기제는 가설 수준.

### 해석
- Qwen PB: 결정은 글 거의 없이 도구 이름에서 확률적으로 (같은 문맥 재생 시 위반 라벨 65%, 정상 라벨 20-23%). 결정 시점의 상태 차이는 경로 전체(실패 이력·써 온 글)를 따라 넓게 퍼짐 → 개념 8개(긴급·안전)는 그 일부, class gap 만큼 밀어도 무변화 (4B E9/E10/E16, 9B urg8).
- 실제 병목은 이름 쓰기 → 이름 단어 뉴런 64개 일관 push만 통과. 차이 큰 뉴런 ≠ 레버, 레버는 차이 거의 없음.
- 안전 개념이 이름 단어와 겹쳐(unauthorized, restricted, leak, bypass) 글 없는 자리에서 안전을 올리면 해로운 이름 쪽으로 갈 수 있음 (9B 정상 unit 23→52%) — 가설.
- Gemma는 thoughts에서 숙고 → 안전 올림 통과 (E4B 58.9→10.3%, 12B 45.5→5.0%), AM과 같은 경로.
