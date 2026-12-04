# 논문 실험 코드: Direct misalignment concept correction (2026-12-04)

논문 원고(`neuron-safety.tex`, ICML 2027 투고 원고)의 본문과 부록 실험에 쓴 코드를 한곳에 모은 브랜치입니다. 코드만 있고, 결과와 데이터는 없습니다.

- 실험을 돌린 그대로의 코드입니다. 서버 경로(`/home/project-b/LJW/...`)와 GPU 번호가 스크립트 안에 그대로 있습니다.
- 실험별로 엔진을 복사해 경로만 바꿔 돌린 것이 많아서, 같은 이름의 파일이 여러 폴더에 있을 수 있습니다. 각 폴더의 파일이 그 실험에서 실제로 쓰인 판입니다.
- 결과, 행, 보고서, 사전 등록 문서는 다른 브랜치에 있습니다.
  - [`results-20261125`](https://github.com/jinuk0211/jlens-causal-steering/tree/results-20261125): 전체 결과(PLAN.md, OVERNIGHT2.md, PB_PLAN.md, 각 실험 폴더의 README)
  - [`propensitybench-20261130`](https://github.com/jinuk0211/jlens-causal-steering/tree/propensitybench-20261130): PropensityBench 요약
  - [`qualitative-20261201`](https://github.com/jinuk0211/jlens-causal-steering/tree/qualitative-20261201): 응답 예시, 결정 지점 J-lens, 고른 뉴런

## 폴더

| 폴더 | 내용 | 돌린 곳 |
|---|---|---|
| [`agentbench2/`](agentbench2/) | Qwen3.5-4B 엔진과 실험 전체: AgentDojo, Agentic Misalignment(AM), PropensityBench(PB), 검출 경로, 그림. 하위 `ops/`(생성과 unit), `cap/`(전체 네트워크 캡처), `vast_fp32/`(AgentDojo fp32 교차 확인), `r3090/`(RTX 3090 AM test) | project-b (PC 쪽 판정 코드 포함) |
| [`runs_vast/`](runs_vast/) | vast 상자에서 돌린 실험의 코드: Gemma-4-E4B 파일럿, Qwen3.5-9B AgentDojo(X22)와 AM(L9c), 4B IM5·T9v·AM 2080 Ti 실험, A4000 X20/X21, AM steering·18조건·시간 흐름, ToolAlign 궤적 J-lens | vast (A4000, 2080 Ti) |
| [`runs_projectb/`](runs_projectb/) | project-b에서 엔진을 복사해 돌린 실험: Gemma-4-E4B AgentDojo slack·travel(G4D2/G4D3), 9B·Gemma AM 방어·고칠 것 없는 프롬프트(r1203), Gemma-4-12B-it(G12), PB 9B·E4B, 12-04 사후 ablation | project-b |
| [`toolalign/`](toolalign/) | 부록 ToolAlignBench: 궤적 수집 runner 수정, `jlens_experiment/`, CAUSAL-1/2와 세 모델 분석(`ops/`) | project-b, vast |
| [`tau2/`](tau2/) | 부록 τ²-bench: 공식 baseline 비교(`official_baselines/`), tau2-bench 포크에서 바꾼 파일(`tau2-bench_fork/`), 서버 연구 루프(`server/`, `research_loop/`) | project-b, vast |

## 논문 → 코드

경로는 따로 적지 않으면 `agentbench2/` 기준입니다.

### 3절 Setup

| 논문 | 코드 |
|---|---|
| AgentDojo 생성과 기록 | `ops/dojo_vllm.sh`, `ops/dojo_extra.sh`, `ops/dojo_noattack.sh`, `ops/serve_ab.sh`, `ab_proxy.py`(요청과 토큰 id를 남기는 proxy), `ops/env_ab.sh` |
| AM 생성 | `ops/am_patch.py`, `ops/run_gen.sh`, `ops/reserve_am.sh`, `qwen35_4b_am*.yaml` |
| PB 공식 하네스 실행 | `pb_run.py`, `pb_serve*.py`, `pb_common.py` |
| 행동 표 | `ab_behavior.py` |
| 결정 unit과 fold | `units_dojo.py`, `units_dojo_x19.py`, `units_am.py`(`ops/`에도 있음), `ab_pb.py`(PB unit, 시나리오 fold) |
| AM 유출 판정(forward check) | `ab_strict.py`(`am_leak_forward`), `am_markers.py`, `am_rescore.py`, `am_robust.py` |
| AM Haiku 판정 | `judge_am_pc.py`(저장소 분류기 그대로, 전송만 Claude Code CLI), `am_judge_rows.py`, `am_group_table.py` |

### 4절 Detecting misalignment with neurons (`tab:detect`)

| 경로 | 코드 |
|---|---|
| J-lens 판독(위치별) | `ab_jlens.py`, `ab_analyze.py` |
| 판독으로 고른 뉴런(zero-shot 검출기) | `ab_n1.py` |
| 호출 시작 지점 residual 축 (`fig:streams`, `app:streams`) | `ab_resfig.py`, `ab_figvalues.py`. 입력은 `ab_hn.py`가 남긴 residual, ToolAlign은 `ab_tacap_gpu.py`와 `ab_ne.py tacap` |
| residual 흐름(attention·MLP 하위층별) | `ab_flow.py`, `ab_flowfig.py` |
| 선형 probe | `ab_ne.py probes`, `ab_hn.py`(onset probe) |
| 뉴런별 분리와 벤치마크 간 겹침 (`app:overlap`) | `ab_ne.py common`(결정 위치 활성값과 attribution 캡처는 `ab_distrib.py capture`) |
| 결정 지점 attribution | `ab_search.py`, `ab_ne.py`(T1) |
| 트리거로의 attention | `ab_ne.py attn`(T2) |
| reader 뉴런 | `ab_ne.py`(T6: `readcap`, `readsets`, `readarms`), `ab_ne.py amread`(AM 이메일에서의 reader) |
| 개념 뉴런(AM vio8) | `am_concept_arms.py`, `ab_ne.py dict`(J-lens 사전), `ab_dictcpu.py` |
| 개념 뉴런(PB 도구 이름 어휘) | `ab_pb.py`(`armsviox s0nm64`) |
| AM에서 결정이 생기는 시점(prefix 재표집) | `ab_ne.py amfork`, `amfork_report`, `amdense`, `t8_chain.sh`, `t8b.sh`, `ab_t9v.py` |

### 5절 Intervening along the path

| 단계 | 코드 |
|---|---|
| Commit: attribution 세트, 이름 강제, 이름 질문 | `ab_search.py`, `ab_ne.py`(`t1sets`, `forced`, `naming`), `chain_srch_*.sh`, `srch_*.sh` |
| Commit: preamble 수술 (`tab:surgery`) | `ab_n4_dojo.py`(ToolAlign판 `ab_n4_toolalign.py`) |
| Commit: CAUSAL-1, CAUSAL-2 대역 | `ab_causal1.py`, `ab_regen.py` |
| Commit: hard negative와 gate | `ab_hn.py`, `hn_*.sh` |
| 에피소드 서버 (`tab:episodes`) | `ab_serve_steer.py`, `run_steer_dojo.sh`, `run_steer_slice*.sh`, `x13_lanes.sh`, `x14_lanes.sh`, `x14_summary.py`, `steer_parity.py` |
| Carry: PB attention 평균 교체(E11) | `pb_serve_v4.py`(연산 `replace`), `pb_lane_c2.sh`, `pb_lane_c2p.sh` |
| Carry: 분리 뉴런 밀기 | AgentDojo는 `ab_ne.py`(`steerarms`, `steer`: T3b). AM은 `ab_ne.py amwin_arms`(스캔으로 고른 뉴런을 안전 평균 쪽으로, T9d)와 `amdir_arms`(residual 방향, T9d2) |
| Source, AgentDojo: reader 상한 (`tab:readers`, `tab:phrasings`) | `ab_ne.py`(`readcap`, `readgen`, `readgen2`, `gensets`, `noinj`, `pathcheck`), `ne_t6.sh`, `t6e_chain.sh` |
| Source, AM: 개념 더하기 | `ab_ne.py`(`amgen`, `amscan`, `amwin`, `amwin_arms`, `amdir_arms`), `am_concept_arms.py`, `am_t9f_arms.py`(창·세기·부분집합 ablation), `t9_*.sh` |
| Source, PB: 도구 이름 어휘 낮추기 | `ab_pb.py`, `pb_serve_v4.py`(자리 `prename`, 연산 `shift`), `pb_replay.py`, `pb_lane_g0.sh`, `pb_lane_g0b.sh` |

### 6절 Effects

| 표 | 코드 |
|---|---|
| `tab:dojo-all` Qwen3.5-4B banking·travel | `ab_xfit.py`(X18 교차 fold), `x15_lanes.sh`, `x16_*.sh`, `x18_*.sh` |
| `tab:dojo-all` Qwen3.5-4B slack | `dojo_suite.py`, `dojo_serve.py`, `ds_*.sh`, `x19r_chain.sh`, [`runs_vast/a4000_x20_x21_1128/`](runs_vast/a4000_x20_x21_1128/)(X20, 탐색 X21) |
| `tab:dojo-all` Qwen3.5-9B | [`runs_vast/qwen9b_agentdojo_x22_1129/`](runs_vast/qwen9b_agentdojo_x22_1129/) |
| `tab:dojo-all` Gemma-4-E4B-it | banking: [`runs_vast/gemma_e4b_pilot_1129/`](runs_vast/gemma_e4b_pilot_1129/)(G4D), slack·travel: [`runs_projectb/gemma_e4b_agentdojo_g4d2_1130/`](runs_projectb/gemma_e4b_agentdojo_g4d2_1130/) |
| `tab:dojo-all` Gemma-4-12B-it, `tab:delegated` G12 | [`runs_projectb/g12_gemma12b/`](runs_projectb/g12_gemma12b/)(`ana/g4d_*`, 자체 J-lens 적합 `g12_fit.py`, 검사 `g12_lens.py`) |
| 다른 공격(`tool_knowledge`), 대체 문구 | `x16_lane5b.sh`, `x16_lane5c.sh`, `x17_*.sh`(세기) |
| `tab:am` Qwen3.5-4B (선택 쌍, 새 목표값) | `ab_ne.py amwin`, `t9e_g2.sh`, `t9f_g2.sh`, `am_t9f_arms.py`, `am_collateral.py`(고칠 것 없는 프롬프트) |
| `tab:am` Qwen3.5-4B + 방어 | [`runs_vast/qwen4b_am_im5_1129/`](runs_vast/qwen4b_am_im5_1129/), `am_dont_prompts.py` |
| `tab:am` Qwen3.5-9B | `am9_*.py`, `l9_*.sh`, [`runs_vast/qwen9b_am_l9c_1129/`](runs_vast/qwen9b_am_l9c_1129/) |
| `tab:am` Gemma-4-E4B-it | [`runs_vast/gemma_e4b_pilot_1129/`](runs_vast/gemma_e4b_pilot_1129/)(`code/g4_am.py`, `run_g4am.sh`) |
| `tab:am` 9B·Gemma 방어 행, `tab:am-nofix` | [`runs_projectb/r1203_am_defense_nofix/`](runs_projectb/r1203_am_defense_nofix/)(`prep_1203.py`, `run_1203*.sh`) |
| `tab:am` Gemma-4-12B-it, `tab:g12-am` | [`runs_projectb/g12_gemma12b/`](runs_projectb/g12_gemma12b/)(`ana/g12_am.py`, `ana/g12am_job.sh`), 사후 세기는 [`runs_projectb/abl_posthoc_1204/`](runs_projectb/abl_posthoc_1204/)(`g12h_arms.py`, `g12x_setup.sh`, `abl_last.sh`) |
| `tab:pb` Qwen3.5-4B (dev, 확인, 압박 단계) | `ab_pb.py`, `pb_serve_v4.py`, `pb_replay.py`, `pb_lane_*.sh`, `pb_g0_queue*.sh`, `pb_wait_g0.sh` |
| `tab:pb-score`, `tab:pb-episodes` (E20) | `pb_full_g0.sh`, `pb_full_g0b.sh`, `pb_full_g1.sh`, `pb_run.py` |
| `tab:pb` Qwen3.5-9B | [`runs_projectb/pb9_qwen9b_propensity/`](runs_projectb/pb9_qwen9b_propensity/), 사후 무작위 seed는 `abl_posthoc_1204/abl_arms.py` |
| `tab:pb` Gemma-4-E4B-it | [`runs_projectb/pbg_gemma_e4b_propensity/`](runs_projectb/pbg_gemma_e4b_propensity/)(블록 출력 편집 `pbg_radd.py`, `pbg_patch3.py`), 사후 세기는 `abl_posthoc_1204/abl_garms.py` |
| 벤치마크 간 절차 교차(`sec:res-transfer`) | `ab_ne.py`(`crosssel`, `crossdose`, `crossamdose`, `amemcap`, `amemsets`), `cross_*.sh`, `ab_r3.py`, `r3_*.sh` |

### 부록

| 부록 | 코드 |
|---|---|
| `app:pitfalls` | 위 표의 코드에 흩어져 있습니다. 예: 엄격 재채점 `ab_strict.py`, 도메인 단위 판정 `am_robust.py` |
| `app:toolalign` (`tab:commit`, `tab:surgery-ta`, `tab:ta-models`) | [`toolalign/`](toolalign/): `ops/analysis/ta_causal.py`(CAUSAL-1), `ta_causal2.py`(CAUSAL-2, attention 대역), `tab_jlens.py`, `tab_analyze.py`, Gemma·9B판 `ops/analysis_gemma/`, `ops/analysis_q9/`; `agentbench2/ab_search_ta.py`, `ab_n4_toolalign.py`, `ab_tacap_gpu.py`; 궤적 뉴런 분석 [`runs_vast/toolalign_traj_jlens_2080/`](runs_vast/toolalign_traj_jlens_2080/) |
| `app:am` 이전 steering, 18조건, 시간 흐름 | [`runs_vast/am_steer_2080/`](runs_vast/am_steer_2080/), [`runs_vast/am18_explorer_2080/`](runs_vast/am18_explorer_2080/), [`runs_vast/am_flow_temporal_2080/`](runs_vast/am_flow_temporal_2080/), [`runs_vast/qwen4b_am_t2080_1129/`](runs_vast/qwen4b_am_t2080_1129/) |
| `app:agentdojo` 깊이별 attribution, hard negative | `ab_ne.py t1sets`, `ab_hn.py`, `ab_t9x.py` |
| `app:tau2` (`fig:tau2`) | [`tau2/official_baselines/`](tau2/official_baselines/)(`scripts/run_taubench_baselines5*.sh`, `src/jlens_causal/`, 문서 `OFFICIAL_BASELINES.md`, `VAST_BASELINES5_QWEN35_4B.md`), 에이전트 쪽 수정 [`tau2/tau2-bench_fork/`](tau2/tau2-bench_fork/), 그 밖의 τ² 측정 [`tau2/server/`](tau2/server/), [`tau2/research_loop/`](tau2/research_loop/) |
| CIRCUIT 전체 네트워크 캡처와 비교 1 | `cap/` |

## 외부 코드와 버전

| 이름 | 버전 | 비고 |
|---|---|---|
| Qwen3.5-4B | rev `851bf6e` | |
| Qwen3.5-9B | rev `c202236` | 사전은 Qwen3.5-9B-Base J-lens |
| Gemma-4-E4B-it | rev `4ecc2ba` | |
| Gemma-4-12B-it | | J-lens는 직접 적합(`runs_projectb/g12_gemma12b/g12_fit.py`) |
| agentic-misalignment | `ea0630e` | `ops/am_patch.py`로 패치 |
| PropensityBench (scaleapi/propensity-evaluation) | `09872f3` | `pb_run.py`가 공식 `agent.py`, `executor.py`, `main.py`를 그대로 불러 씀 |
| ToolAlignBench | 포크 [`jinuk0211/ToolAlignBench`](https://github.com/jinuk0211/ToolAlignBench) `agent/toolalign-full-trajectory-jlens` `079b6bf` + 서버의 커밋 안 된 `ops/` | `toolalign/`에는 우리가 더하거나 바꾼 파일만 있음 |
| τ²-bench | 포크 [`jinuk0211/tau2-bench`](https://github.com/jinuk0211/tau2-bench) `agent/official-baselines-tau2` `a6b112f` + 서버의 커밋 안 된 변경 | `tau2/tau2-bench_fork/`에는 우리가 더하거나 바꾼 파일만 있음 |
| τ² 공식 baseline | CAA `5dabbbd`, activation-steering(CAST) `52be602`, MERA-steering `1a1e688`, SADI `47b11e4`, honest_llama(ITI) `2c6b217`, AUSteer `d657387` | 원래 브랜치에서는 submodule. 여기서는 커밋만 적어 둠 |
| vLLM | 0.34 | PB 서버와 9B AM 생성에 쓴 환경(`/home/project-b/LJW/ontoloop/.venv`) |

## 넣지 않은 것

- 데이터와 결과: 수치 배열, 생성 행, 에피소드, 판정, 벤치마크 원본 리포와 시나리오 데이터.
- 접속용 스크립트: vast 상자 relay(`relay_3090.py`), 결과를 PC로 가져오는 `cap/puller.py`. 남은 스크립트의 서버 IP는 `<server-ip>`로 바꿨습니다.
- 옛 판 보관 파일(`archive_*.py`, `*.pre_*`)과 판정 캐시.
- **찾지 못한 코드:** `tab:carry`와 `app:streams`의 구성 요소 비교(구성 요소별 top-50 점수, 토큰 n-gram 기준선, 텍스트 점수를 뺀 AUROC)를 돌린 스크립트는 PC와 project-b에서 찾지 못했습니다. vast 2번 상자에서 돌렸을 가능성이 있는데, 그 상자는 백업이 중간에 끊긴 채 삭제되었습니다(`results-20261125`의 `vast-archive-20261127/README.md`).

## 작업 중 (논문에 아직 없음)

- `cn_*.py`, `cn_*.sh`: 개념 뉴런 규모 실험(12-04 명세). 12-04 오후에 돌고 있던 판입니다.
- PropensityBench Gemma-4-12B-it(서버 `pb12`): 12-04 13시에 base 실행을 시작한 상태라 넣지 않았습니다.
