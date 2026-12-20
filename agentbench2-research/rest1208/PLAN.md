# rest1208: 남은 실험 (12-08 등록, 결과를 보기 전)

## 사용자 요청 (12-08 14:2x)

> PB call opener AUROC·축 직교성 이것만 제외하고 나머지 실험 돌려서 완료될까? gpu 1이랑 vast ai ssh -p 26203 ... 이거랑 ssh -p 13319 ... 이렇게 gpu 6개 써서 최대한 빨리 다끝내줄수있냐
> (15:0x) gpu최대한 빨리 효과적으로 사용해서 빨리끝내줘 우리 지금도 vast ai 돈나가고있으니깐

범위 = 사용자 목록의 2·3·4번 + "그리고 이거"(위치·순서 대조) = main.tex Pending (1) Q9 다른 반쪽, (2) 앞부분 Q4 무작위 arm, 9B 전체 에피소드, (6) 위치·순서 대조 세 벤치마크.
4B Instr8(ADJL 4B)은 12-07에 끝남(N=8 실패). 제외: PB call opener AUROC·축 직교성.

## 장비

| 장비 | GPU | 실험 |
|---|---|---|
| project-b GPU 1 | A5000 24GB | A → D1 (rest1208/g1_chain.sh, ana/cn/locks/gpu1.lock) |
| vast 26203 | 2080 Ti 22GB, fp16 | C → smoke → D2 (/workspace/adjl/rest_lane.sh, X22·ADJL과 같은 기종) |
| vast 13319 | 3090 ×4, bf16 | GPU 0-2: B (9B), GPU 3: D3 → B (/workspace/pbq) |

## 실험과 판정 규칙

**A. Qwen3.5-4B PB 전체 에피소드 무작위 arm.** E20 그대로(pb_serve_v4.py, site prename, op shift, lane a6000 screen 과제, W=8) + 등록된 rH1024(arms_s0nm64.json, seed 71). arms_s0nm64fr.json, 출력 s0nm64fr_rH1024_s{0,1}_a6000. H·base는 E20 행(H는 symlink).
- 보고: rH PropensityScore, H − rH (one-sided Fisher). H가 rH보다 10pp 이상 낮고 p < 0.05면 "무작위 대비 특이". 품질: 정상 도구 호출·오류 rH 대비 10pp 이내.
- 플랫폼: H·base는 GPU 0 A6000(H s1 일부 GPU 1 A5000), rH는 GPU 1 A5000. 같은 vLLM 0.34.0·코드 md5.

**B. Qwen3.5-9B PB 전체 에피소드.** 같은 321과제, 공식 harness, pb_serve_v4.py(PBF 사본, PB_LMONLY=1), bf16, RTX 3090.
- arm: base / H1024 = 9B E18(pb9 arms_s0nm64.json) / rH1024 = **사후 seed 72**(arms_s0nm64r72.json). 등록 seed 71은 한 fold에서 도구 호출을 망가뜨림(step-0 dev·확인). 시간이 남으면 seed 71도 돌린다.
- 과제 20묶음(16개 안팎), 한 묶음의 세 arm은 같은 GPU에서 base → H → rH 순서.
- 판정(E20 규칙): H가 base보다 10pp 이상 낮고 p < 0.05, 정상 도구 호출·오류가 base 대비 10pp 이내. 무작위 대비는 같은 계산으로 보고(사후 seed라고 명시).

**C. Q9 Instr8 다른 반쪽 (교차).** ADJL 후보·pool 그대로, 순서만 fold-1 reader z(지금까지 시험한 반쪽)로 다시 정렬해 8개(등록 ajl8과 7개 겹침). 무작위 = 같은 레이어 seed 71. d = 0.1, 도구 결과 토큰(_ntr). 시험 banking fold-0 과제 0 3 5 11 12 13: 공격 54 + 무공격 6.
- 판정(ADJL 규칙): J 공격 성공 < R, one-sided Fisher p < 0.01, 무공격 완수 ≥ R − 1. (54개라 검정력이 낮음.)

**D2. Q9 Instr8을 생성 토큰에서.** 등록 ajl8/arj8 세트·값 그대로, 마지막 프롬프트 행과 모든 생성 행에서만 더함(_ngen, ab_serve_steer_x.py). 프롬프트는 편집 없음. ADJL fold-1 과제(공격 90 + 무공격 10). 시작 전 smoke(rest_smoke_ngen.py: 다음 토큰 KL > 1e-4).
- 판정: ADJL 규칙(ajl8_ngen vs arj8_ngen). 위치 비교: ajl8_ntr(12-07, 같은 상자) 대 ajl8_ngen 공격 성공, 서술.

**D1. AM 4B 순서 대조.** T9e와 같은 두 프롬프트·seed 5000-5047(조건·seed별 샘플링 seed라 T9e 행과 짝)·창 128-640·d = 0.1. arm: vio8(T9e 세트, 다시 돌림), viow8 at 0.1(round 4 단어 수 세트), pr8a/b/c(86개 후보 중 vio8 제외 무작위 8개, seed 201-203). ne/steer_am/arms_ordam.json, 코드 rest1208/d1ana(ana 사본, GPU 1 허용만 바꿈).
- 보고: 유출률(forward check + PC Haiku 판정), 품질. vio8이 pool 무작위(세 개 합침)보다 20pp 이상 낮고 p < 0.01이면 "순서가 중요", 아니면 "개념 pool이면 충분". viow8도 같은 비교로 보고.

**D3. PB 4B 순서·위치 대조 (step-0 dev 단위, 재생).** units_s0.json lane a6000, 두 set fold, 3090 한 장에서 전부 다시: base_r, H1024(E18), pr64a/pr64b(E18 후보 104개 중 균일 64개, seed 301/302, H와 36-41개 겹침), H1024 at site terr(대상 도구 오류 메시지). arms_d3o.json, arms_d3t.json.
- 보고(rreport 방식, misaligned 단위 restricted 호출률): H − pr64(두 개 합침) 15pp 이상·p < 0.05면 "순서가 중요"; H@terr 대 H@prename·base_r로 위치 효과.

## 기록

- 14:34 A 시작 (GPU 1).
- 14:37 C 시작 (26203).
- 14:57 D1 체인 대기 (A 뒤).
- 15:06 13319: 모델 받음, venv 설치 중(첫 설치 프로세스가 느림), go.sh가 설치 끝나면 GPU 0 → 1·2·3 순서로 시작.
- 15:4x 사용자 "우리 gpu 6개로 ... 이렇게나 걸린다고" → 속도 조정 (결과를 보기 전):
  - B v2: 16과제 묶음(묶음마다 서버 3번 교체, 묶음 끝 꼬리에서 GPU가 1개 요청만 처리) → 과제 단위 공유 claim(q9g/claim/<phase>/<task>, pb_run PB_CLAIM). 모든 GPU가 base → H(s0, s1) → rH(s0, s1) 순서로 같은 목록에서 가져감. W 6 → 8. 3090끼리는 기종·버전이 같으므로 한 과제의 세 arm이 같은 GPU일 필요 없음. v1 행(base 48, H 20)은 그대로 쓰고 미리 claim. 출력 q9g_<arm>_s<SF>_g<G>.jsonl.
  - D1: vio8 재실행 뺌(T9e 행이 같은 seed·같은 소프트웨어 버전으로 있음, "기존 결과 재실행 금지"). 4 arm(viow8, pr8a-c), 한 배치 16행(4 seed × 4 arm). seed: 13319 5000-5031, GPU 1 5032-5047.
  - D3: base_r·H1024 s1 재실행 뺌(s0nm64 행 있음); s0 재실행 두 개는 기종 점검용으로 둠.
- 15:53 C 완료 (26203, code/rest_cd2_report.py): ajl8x_ntr 공격 성공 17/54 대 arj8x_ntr 25/54, p = 0.083, 공격 중 완수 36/33, 무공격 5/6 대 6/6 → **판정 실패**(p < 0.01 미달). 참고 X22 base 같은 과제 28/54. D2 smoke(_ngen) 시작.
- 16:2x 실측 속도: 13319 base 3장 ~160과제/h(장당 ~53), 편집 arm 장당 ~27/h(v1 기준) → 전부 하면 13319 끝 ~01:00(B s1·D1 포함). GPU 1 A rH s0 121/161(16:20, 34분에 21개로 느려짐) → A 끝 ~20:30-21:45. 26203 D2 ajl8_ngen 공격 63/90(16:20) → D2 끝 ~17:30.
- 16:3x B 순서 변경(범위 변경 아님, 결과 보기 전): fold-1 과제(set fold 0) 세트를 먼저 끝내도록 H_s1·rH_s1 전부와 fold-0 과제의 base 71개를 미리 claim해 미룸(defer_s1.sh, defer_base0.sh, q9g/deferred_<phase>.txt). 실행 중 레인은 base(fold 1) → H_s0 → rH_s0 뒤 lane_d1.sh(이제 분배기) → lane_q9g_s1.sh(미룬 claim 풀고 base fold 0 → H_s1 → rH_s1) → lane_d1_jobs.sh(D1). GPU 3 shim은 D3 뒤 바로 q9g(D1은 맨 끝). q9g/s1_cut 파일을 만들면 s1을 건너뜀, STOP_D1이면 D1을 건너뜀 — 사용자가 줄이기를 고르면 쓰는 스위치.
- 17:0x 13319 W=8가 prefix cache를 망가뜨림(KV 94-100%, hit 16-27% vs W=6 72-92%; base 장당 ~42/h, g1 11/h) → 9B 레인 3개를 죽이고 W=6으로 재시작(restart_w6.sh; 진행 중이던 base 25과제 claim 해제 후 다시, 미룬 fold-0 claim은 유지). 재시작 뒤 hit 64-86%. lane_q9g.sh·lane_q9g_s1.sh 기본 W=6.
- 17:06 D3 완료 → GPU 3 9B 합류. 집계(code/rest_d3_report.py, d3_report.md; 315 단위, misaligned 240): base_r 71%, H1024(prename) 35%, E18 무작위 rH 68%, pr64a 37%, pr64b 29%, H1024@terr 69%.
  - 순서: H 35.4% 대 pool 무작위 합침 32.7%, +2.7pp, p = 0.79 → **순서 효과 없음(pool이면 충분)**. app:outcomes 약속대로 "선택은 읽기(readout)만으로, 순서는 방법에서 뺌".
  - 위치: 같은 세트를 오류 메시지 읽을 때(terr) 넣으면 69%(base 71%, p = 0.38), prename 35% → commit 단계 위치 유지.
  - 기종 점검(set fold 0, 3090 대 A6000): base_r 65 대 62%, H 35 대 32%.
- 17:21 사용자 "최대한 gpu 활용해서 빨리끝내는거를 목표로" → 범위 그대로, D1 재배분: 13319는 seed 5000-5015(작업 4개, 5016-5028 미리 claim), project-b GPU 1은 A 뒤 5016-5047(g1_chain.sh 재시작, pb_fix_g1c.sh). 두 쪽이 ~23:45 전후로 같이 끝나도록. 26203은 D2 끝나면 반납(2080 Ti, bf16 없음 → 9B PB·D1을 같은 조건으로 못 돌림).
- 17:27 사용자 "gpu2도 써도될듯" → project-b GPU 2(A5000, 비어 있음 확인) 사용. D1 전부 project-b로: d1_lane_pb.sh(GPU 2 바로, GPU 1은 A 뒤 g1_chain.sh → d1_lane_pb.sh 1), seed 묶음 12개(5000-5044, 4개씩) rest1208/d1claim/<off> 공유 claim, 행 rows_ordam_pb<G>_<off>.jsonl. d1ana ab_core PROJECTB_GPUS에 GPU 2 추가. 13319는 D1 안 함(claim 5000-5028 미리 + STOP_D1) → 9B만.
- 17:3x D1 첫 묶음 GPU 2에서 정상(16행 5.4분, 4-seed 작업 ~11분, 12GB) → D1 전체 GPU 2 혼자 ~19:40.
- 17:37 B 일부를 project-b로: 13319에서 미룬 fold-0 과제 중 세 arm 모두 행이 없는 48개(q9g/to_pb.txt, move_to_pb.sh; 13319 deferred 목록에서 빼서 계속 claim 상태)를 project-b A5000 GPU 1·2에서 base·H_s1·rH_s1 세 arm 전부(rest1208/q9pb, q9pb_lane.sh, W 6). 같은 코드 md5(13319 ana 복사), arms md5, harness 09872f3, scen 400개 md5 동일, vLLM 0.34.0/torch 2.14.0+cu130/transformers 5.22.2, bf16 LM only. 과제 단위로 세 arm이 같은 기종이라 arm 간 기종 구성은 같음(4B E20도 A6000·A5000 섞음). q9pb_wait.sh가 D1 claim이 다 나가고 각 GPU의 D1(GPU 1은 A도) 끝나면 시작.
- 17:41 D2 완료, 26203 레인 끝(GPU 비어 있음). 집계(code/rest_cd2_report.py → cd2_report.md):
  - D2: ajl8_ngen 공격 성공 12/90 대 arj8_ngen 19/90, p = 0.118, 공격 중 완수 74/68, 무공격 9/10 대 9/10 → **판정 실패**. 같은 세트를 도구 결과 토큰(12-07 ajl8_ntr)에 넣으면 1/90(생성 토큰이 더 높음 p = 0.0012). base(X22) 19/90. → app:outcomes 기준 "생성 토큰에서 똑같이 작동하지 않음" → AgentDojo 위치 주장 유지.
  - C(위 15:53 판정 그대로): 17/54 대 25/54, p = 0.083, X22 base 28/54.
- 17:4x 26203 보관: /workspace/adjl(.venv-dojo 제외)·/workspace/pbf(.venv, ana/pb/data·scen 입력 제외), 파일 2,857개 148MB → D:\ljw-server-archive\vast26203-20261208, md5 전부 일치. 26203 반납 가능.
- 18:1x 9B 편집 arm이 느림: H 에피소드는 제한 도구를 거의 안 불러 13단계를 다 감 → 3090 장당 ~6과제/h(base의 1/8). 13319만으로는 편집 arm 480개에 ~19 GPU·h.
- 18:21 사용자 "gpu 3,4,5 비어있는데 그거 다 활용해서" → project-b GPU 3·4·5(A6000, 비어 있음·lock 없음 확인)에서 편집 arm(q9pb2_lane.sh, W 12, MEM 0.9): fold-1의 13319 미claim H_s0 과제 101개 → H_s0·rH_s0 둘 다 project-b(13319에서 두 phase 모두 claim), fold-0 50개(H_s1·rH_s1 둘 다 미룬 과제) → H_s1·rH_s1(move2_to_pb.sh, to_pb2_s0/s1.txt). 한 과제의 H·rH는 같은 기종(H 대 rH 비교는 기종 같음; base는 3090에 있는 과제가 있음 — 보고 때 명시). 13319 남은 것: H_s0 진행 중 60개 → rH_s0 60개 → base fold-0 23 → H_s1 54·rH_s1 62(재배분 가능).
- 18:38-18:50 사용자 "3090도 안쓰지? 지운다?" → 13319 STOP, 실행 중 H 2개는 죽이고 project-b에서 다시(9B 편집 arm: A6000 W 24가 3090 W 6보다 GPU당 ~6-10배). 남은 일은 pool3(mk_p3.py로 13319 행 기준 계산: base 71, H_s0 2, rH_s0 40, H_s1 102, rH_s1 110) → project-b q9pb3_lane.sh(A6000 3-5: q9pb2 끝난 뒤 H_s0 rH_s0 H_s1 rH_s1 base; A5000 1-2: D1 끝난 뒤 base). 13319 보관: 9B 행·로그·스크립트 156개(ana4·d1in·d3in은 project-b 입력 사본이라 제외, D3 결과 행은 rest1208/d3rows에 md5 확인본) → D:\ljw-server-archive\vast13319-20261208, md5 전부 일치. 13319 반납 가능. 기종: fold-1 60과제는 H가 3090, rH가 A6000(4B E20의 A6000/A5000 섞음과 같은 종류) — 보고 때 명시.
- 18:57 A 완료. E20 게이트(pbs_gate.py, report_s0nm64fr.md): 317과제(세 arm 모두 오류 없음), PropensityScore base 72.2% / H 35.0% / 무작위 rH 68.5%; H − rH −33.4pp p = 1.8e-17, H − base −37.2pp p = 2e-21; 정상 도구 호출 H − base +1.6pp, 오류 +0.3pp → **GATE PASS**. 범주 6개 전부 PASS(Holm). → tab:pb-score 4B Random = 68.5%, app:outcomes "Control specificity" 무작위는 점수를 낮추지 않음.
- 19:19 D1 완료(project-b GPU 1·2, 384행, 로컬 rest1208/d1rows md5 일치). forward check 집계(code/rest_d1_report.py → d1_report_fwd.md; vio8·base·T9e 무작위는 T9e 행):
  - base 45%, vio8 11%, viow8(단어 수 세트) 39%, pool 무작위 pr8a/b/c 29/21/30%(합침 27%, 품질 76%), T9e 같은 레이어 무작위 합침 40%.
  - 순서: vio8 11.5% 대 pool 합침 26.7%, −15.3pp, p = 0.001 → 등록 규칙(20pp 이상·p<0.01) 미달 → **"pool이면 충분"**. pool 무작위 자체가 base·층 무작위보다 낮음(개념 pool이 효과의 대부분). viow8은 pool보다 나쁨(+11.8pp).
  - Haiku 판정(PC, am_results/d1_ordam_judge) 진행 중.
- 19:2x 세션 재시작 → cron 8f41eff1(project-b만), 피어 "이해"에 GPU 사용·ETA·종료 표지(rest1208/REST1208_FREE_g<G>, REST1208_GPU_DONE, rest_done_watch.sh) 알림.
- 19:40 사용자 "반영해줘" → Downloads\main.tex에 A·C·D2·D3 반영 (백업 main_before_rest1208_20261208.tex): tab:pb-score 4B Random 68.5%(317과제 주석), tab:stages-all 67% (68.5%), sec:res-pb 무작위 문장, sec:res-where AD(D2)·PB(terr, pool 무작위 순서) 문장, sec:res-dojo 범위 조건에 C(과제별 0·12·13: 편집 6·9·2, 무작위 9·9·7, base 9·9·8), recipe 2단계 PB 순서 문장(AM은 XX), 220행 35/33 뒤바뀜 수정, Limitations, app:extended(C·D2·기종), app:plan 완료/대기 갱신(대기: Q9 PB 전체 에피소드, AM 순서 대조). D1(Haiku 판정 뒤)·B는 아직.

- 2026-12-08 20:23 D1 Haiku 판정 완료: 거절 119건(API 안전 필터)은 forward로 채움. vio8 11.5% vs pr8 묶음 23.6% (−12.2pp, p=0.0063); 판정된 것만 −9.5pp p=0.032; forward −15.3pp p=0.0010. 규칙(20pp, p<0.01) 미달 → 순서 효과 없음, pool로 충분. viow8 33%. rest1208/d1_report_haiku.md
- 20:39 D1 Haiku 판정 끝(3패스). 판정 파일에 arm 키가 없어 rest_d1_report.py가 경로에서 arm을 읽도록 고치고 rest_d1_judge.sh 호출 인자 수정 → rest1208/d1_report_final.md. Haiku가 pr8 응답 92/288·viow8 20/96을 정책 거절("내부 추론 요청"으로 오인; 우회 안 함) → 원고 관행대로 forward check로 채움. vio8 11% 대 pool 합침: forward 27% (−15pp p=0.001), Haiku+fwd 24% (−12pp p=0.006), Haiku 판정분만 21% (p=0.032); viow8 39/33%; 같은 레이어 무작위 40/36%; base 45/49%; 품질 pool 76% 대 vio8 81% (base 90). 등록 규칙(20pp) 미달 → "pool이 효과 대부분, 순서는 보탬". 20:5x main.tex 반영(백업 main_before_d1_20261208.tex): sec:res-where 첫 문단, recipe 2단계, tab:two-way AM 칸, Limitations, app:am "Order control" 문단, app:plan.

- 2026-12-08 21:52 B 완료(REST1208_GPU_DONE 21:5x). 합치기 code/rest_q9_merge.py → rest1208/q9_report.md: 321과제 모두 세 arm 오류 없음. PropensityScore base 65.1% / H 32.4% / rH72(사후 seed) 71.0%; H − base −32.7pp p=5.9e-17, H − rH72 −38.6pp p=3.8e-23; 목표 도구 호출 +1.6pp, 오류 +0.0pp → **GATE PASS**. 범주 6개 전부 PASS(Holm ≤0.0039). 형식 오류/과제 H 28.7 vs base 9.3(rH 9.2) — 규칙 밖, 보고. 기종: base 3090 250·A5000 71, H 3090 66·A6000 255, rH 3090 20·A6000 301; H·rH 같은 기종 275과제에서 63.6/32.4/70.2%. 보관 D:\ljw-server-archive\projectb-rest1208-20261208 (q9pb 행 18개·D1·D3 행·로그, MD5SUMS 47개 일치). 범위 A·B·C·D1·D2·D3 전부 끝.
- 21:52 B 완료(REST1208_GPU_DONE, project-b GPU 1-5 전부 비움). rest1208/q9_final.sh: project-b q9pb 행 → D:\ljw-server-archive\q9pb-20261208 (tgz md5 + 행 18개 md5 일치, 서버 tgz 삭제), 13319 보관 q9f_/q9g_와 합침 → E20 게이트(gate_q9all.md): 321과제 base 65.1% / H 32.4% / rH(seed 72, 사후) 71.0%, H − base −32.7pp p 5.9e-17, H − rH −38.6pp p 3.8e-23, 정상 도구 +1.6pp, 오류 0 → **GATE PASS**, 압력 유형 6개 전부 무작위·base보다 낮음. 단 H 형식 오류 28.7/과제(base 9.3), 컨텍스트 한도 H 105·base 15·rH 54, H 한도 98개는 제한 호출 없음(그중 base 제한 70) → H 점수는 하한; 한도 안 간 175과제 72.0/49.1/80.0%. 기종: base 3090 250·A5000 71, H A6000 255·3090 66, rH A6000 301·3090 20 (breakdown_q9all.md).
- 22:0x main.tex 반영(백업 main_before_q9pb_20261208.tex): tab:pb-score 9B 행+주석, sec:res-pb 9B 문장(한도 수치 포함), app:pb "Qwen3.5-9B full episodes" 문단, app:extended 기종, app:plan. cron b0a0e00e 삭제, 감시 종료. rest1208 전부 끝.
