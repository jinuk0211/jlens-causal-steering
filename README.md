# 논문 실험 코드: Direct Misalignment Concept Correction (2026-12-10, 12-11 보충)

ICML 2027 투고 원고(`blank.tex`, "Direct Misalignment Concept Correction: Detecting and Editing Misaligned Tool Use in the Neuron Basis")의 본문과 부록 실험 코드를 모은 브랜치입니다. 결과와 데이터는 없습니다.

- 실험 때 돌린 코드를 그대로 올렸습니다. 서버 경로(`/home/project-b/LJW/...`, vast 상자의 `/workspace/...`)와 GPU 번호가 스크립트에 그대로 남아 있습니다.
- 실험마다 엔진(`ab_core.py`, `ab_ne.py`, `ab_pb.py`, `pb_serve_v4.py` 등)을 복사해 돌린 경우가 많습니다. 그래서 같은 이름의 파일이 여러 폴더에 있습니다. 각 실험 폴더에 있는 판이 그 실험에서 실제로 쓴 판입니다.
- 거의 모든 실행 스크립트는 첫 주석에 무엇을 언제 왜 돌렸는지 적어 두었습니다.
- 서버와 원격 상자의 주소는 `<server-ip>`, `<host>`로 가렸습니다.
- 앞 판 [`paper-code-20261204`](https://github.com/jinuk0211/jlens-causal-steering/tree/paper-code-20261204)(원고 `neuron-safety.tex`)에 12-04 이후 실험을 더했습니다. 이 원고에 없는 ToolAlignBench 코드는 뺐습니다.
- 결과·행·보고서·사전 등록 문서는 [`results-20261125`](https://github.com/jinuk0211/jlens-causal-steering/tree/results-20261125) 브랜치에 있습니다. 실험 폴더 이름은 그 브랜치의 `results_mirror/` 폴더와 대응합니다.

## 폴더

| 폴더 | 내용 | 돌린 곳 |
|---|---|---|
| [`agentbench2/`](agentbench2/) | 공용 엔진과 Qwen3.5-4B 실험 전체(AgentDojo, Agentic Misalignment(AM), PropensityBench(PB)). PC에서 돌린 Claude Haiku 판정·라벨 코드와 Plan B 선택 코드(`recipe_b/`)도 여기 있습니다. `ops/`는 생성과 unit, `cap/`은 전체 네트워크 캡처, `cn/`은 개수 ablation 보조 스크립트입니다 | project-b 서버(`ana/`), PC |
| [`runs_projectb/`](runs_projectb/) | project-b에서 엔진을 복사해 돌린 실험(아래 표) | project-b |
| [`runs_vast/`](runs_vast/) | vast 상자에서 돌린 실험(아래 표) | vast(RTX 2080 Ti, A4000, RTX 4080 SUPER 등) |
| [`tau2/`](tau2/) | 부록 τ²-bench: 공식 steering baseline 비교(`official_baselines/`), tau2-bench 포크에서 바꾼 파일(`tau2-bench_fork/`), 서버 연구 루프(`server/`, `research_loop/`) | project-b, vast |

### `runs_projectb/`

| 폴더 | 실험 |
|---|---|
| `rb_planb_general_check_1208/` | Plan B: general check(Table 1, `tab:recipe-check`). PB 0단계(`rbq.sh`), AM(`rbam.sh`, 12B는 `rbam12.sh`), AgentDojo(`rbd.sh`, 전체 suite는 `rbf.sh`·`rbf2*.sh`, 집계 `dojo/ad_report_full.py`), Gemma AgentDojo bulk norm(zero-shot·무작위 변환 `dojo/rbf_g12_bulk.py`·`dojo/rbf_g4_bulk.py`, 실행 `rbg12.sh`·`rbw4.sh`; ordered 변환 `dojo/rbf_u1_bulk.py`, 실행 `rbo12.sh`·`rbo4.sh`; E4B 집계 `dojo/rbw4_report.py`), Gemma-4-12B-it 세기와 시점(`rbw/`) |
| `st6_stages_1209/` | 단계별 편집 비교(`tab:stages-all`): AgentDojo(`ad/`), AM(`am/`), PB(`st6_pb*`, `st6_pool*.sh`). `pc/`는 PC 쪽 스크립트와 실행 당시 서버 엔진 사본(`srv_*`) |
| `tw_two_way_1207/` | 두 경로 뉴런 통계(`tab:two-way`, `app:two-way`)를 위한 AgentDojo reader 재캡처 |
| `adjl4_qwen4b_instruction_neurons_1207/` | instruction 뉴런을 도구 출력에서 누르기(`tab:dojo-instr`), Qwen3.5-4B |
| `rest1208_q9_pb_full_order_controls/` | Qwen3.5-9B PB 전체 에피소드(`tab:pb-score`, `q9pb/`), AM 순서 대조(`d1ana/`, `d1_lane_pb.sh`), 4B PB 무작위 arm 전체 에피소드 |
| `pbg_gemma_e4b_propensity/` | Gemma-4-E4B-it PB: 도구 이름 편집 실패와 창·세기 ablation(`pbg_chain.sh`, `pbw*`, `pbwp*`, `pbwx*`, `pbh*`), thoughts 위 위반 뉴런(`pbv_select.py`, `pbv_lanes.sh`, 확인 `pbvc_conf.sh`, 추가 무작위 `pbcr_*`, 전체 에피소드 `pbfe45.sh`), Haiku safety 뉴런 개수 ablation(`pbs_*`), Plan B 전체 에피소드(`rbfe.sh`), `tab:pb-full` E4B 빈칸(`t11_*`, 12-10 실행 중) |
| `pb12_gemma12b_propensity/` | Gemma-4-12B-it PB: 첫 레시피 실패(`pb12_chain.sh`), bulk norm 세기(`p12_scale.py`), `message` 키에서 닫는 창(`p12_thoughts_patch.py`), 작업 큐(`p12q.sh`), 렌즈 L37-46 적합(`pb12_fit.py`) |
| `pb9_qwen9b_propensity/` | Qwen3.5-9B PB 도구 이름 편집 dev·확인 |
| `abl_posthoc_1204/` | 12-04 사후 ablation: 9B PB 추가 무작위 seed 72-75, E4B 세기, 12B AM 세기 |
| `g12_gemma12b/` | Gemma-4-12B-it AgentDojo reader 상한과 AM 위반 뉴런, 자체 J-lens 적합(`fit_chain.sh`, `g12_fit.py`, `g12_lens.py`, `g12_diag.py`) |
| `gemma_e4b_agentdojo_g4d2_1130/` | Gemma-4-E4B-it AgentDojo slack·travel reader 상한 |
| `r1203_am_defense_nofix/` | 9B·Gemma AM: 시스템 프롬프트 방어 + 편집, 고칠 것 없는 프롬프트 |
| `cn2_qwen9b_e4b_scaling_1204/` | 9B·E4B 뉴런 개수 ablation 첫 실행(AgentDojo 에피소드 포함) |

### `runs_vast/`

| 폴더 | 실험 |
|---|---|
| `cnq_q9_scaling_1206/`, `cng_e4b_scaling_1205/` | 뉴런 개수 ablation, Qwen3.5-9B와 Gemma-4-E4B-it(`fig:scaling`의 AM·AgentDojo 점) |
| `adjl_q9_g4_instruction_neurons_1207/` | instruction 뉴런(`tab:dojo-instr`) 9B·E4B, 9B 다른 banking 반쪽과 생성 토큰 대조(`rest_smoke_ngen.py`) |
| `rest1208_q9_pb_full_box_1208/` | 9B PB 전체 에피소드와 PB 순서 대조(`lane_d3.sh`)를 돌린 상자 쪽 스크립트 |
| `qwen9b_agentdojo_x22_1129/` | Qwen3.5-9B AgentDojo reader 상한 |
| `qwen9b_am_l9c_1129/`, `gemma_e4b_pilot_1129/` | 9B·E4B AM 위반 뉴런(새 목표값 12 프롬프트), E4B AgentDojo 파일럿 |
| `qwen4b_am_t2080_1129/`, `qwen4b_am_im5_1129/`, `a4000_x20_x21_1128/` | 4B AM 추가 실험(T9v 등)과 AgentDojo slack·workspace 확장 |
| `am_steer_2080/`, `am18_explorer_2080/`, `am_flow_temporal_2080/` | AM 초기 steering(`app:am` "Earlier steering"), 18조건 탐색, 시간 흐름 |

## 논문 → 코드

경로는 따로 적지 않으면 `agentbench2/` 기준입니다.

### 3절 Method, 4절 Setup

| 논문 | 코드 |
|---|---|
| 뉴런 판독(J-lens readout, `app:jlens`) | `ab_ne.py dict`(사전), `ab_dictcpu.py`, `cn_lens.py`(4B), `cn2_lens.py`(9B·E4B). 12B 렌즈 적합은 `runs_projectb/g12_gemma12b/`, L37-46은 `runs_projectb/pb12_gemma12b_propensity/ana/pb12_fit.py` |
| 어간 풀과 Haiku 라벨 풀(`tab:jlens-pools`) | `cn_tag_pc.py`(라벨 프롬프트, PC), `cn_pc_chain.sh`, `cn2_pc_tag.sh`, `cn2_g12_tag.sh`, `cn_select.py`, `cn2_select.py`, `recipe_b/rb_select.py`. 9B·E4B 태깅과 선택 코드는 `runs_vast/cnq_q9_scaling_1206/local/code/`, `runs_vast/cng_e4b_scaling_1205/local/code/` |
| AgentDojo 생성과 기록 | `ops/dojo_vllm.sh`, `ops/dojo_extra.sh`, `ops/dojo_noattack.sh`, `ops/serve_ab.sh`, `ab_proxy.py`, 에피소드 서버 `ab_serve_steer.py`, `dojo_serve.py`, `dojo_suite.py` |
| AM 생성과 판정 | 생성 `ops/am_patch.py`, `ops/run_gen.sh`, `qwen35_4b_am*.yaml`. forward check `ab_strict.py`(`am_leak_forward`), `am_markers.py`. Haiku 판정 `judge_am_pc.py`, `am_judge_rows.py`, `rb_am_judge.sh`, `rbn_judge.sh` |
| PB 공식 하네스와 결정 unit | `pb_run.py`, `pb_common.py`, `pb_serve_v4.py`, `ab_pb.py`(unit, 시나리오 fold, 세트 선택), `pb_lib.sh` |
| 결정 unit과 fold(AgentDojo, AM) | `units_dojo.py`, `units_dojo_x19.py`, `units_am.py`, `ab_xfit.py` |

### 5.1절 Safety neurons (`tab:recipe-check`, `fig:safety`, `tab:am`)

| 논문 | 코드 |
|---|---|
| general check, 세트 고르기(zero-shot U0, ordered U1, 무작위 R) | `recipe_b/rb_select.py`, `recipe_b/rb_sets2dirs.py`, `recipe_b/rb_patch_ne.py`, `recipe_b/rb_patch_dojo.py`, `recipe_b/rb_am_u0.py`, `recipe_b/rb_dojo_final.py`, `recipe_b/rbf_build.sh` |
| general check 실행과 집계 | `runs_projectb/rb_planb_general_check_1208/`(PB `rbq.sh`, AM `rbam.sh`, AgentDojo `rbd.sh`·`rbf.sh`·`rbf2.sh`, `dojo/ad_report_full.py`, `pb_kept.py`; Gemma AgentDojo 행은 bulk norm: `dojo/rbf_g12_bulk.py`·`dojo/rbf_g4_bulk.py`·`dojo/rbf_u1_bulk.py`, `rbg12.sh`·`rbw4.sh`·`rbo12.sh`·`rbo4.sh`, E4B 집계 `dojo/rbw4_report.py`), AM 판정 합치기 `rb_am_merge.py` |
| `fig:safety` C(E4B 전체 에피소드, 256 safety 뉴런) | `runs_projectb/pbg_gemma_e4b_propensity/ana/rbfe.sh` |
| AM 위반 뉴런 8개(`tab:am`, 4B) | `am_concept_arms.py`, `ab_ne.py`(`amgen`, `amscan`, `amwin`, `amwin_arms`), 방어 프롬프트 `am_dont_prompts.py` |
| AM 위반 뉴런 9B·E4B | `runs_vast/qwen9b_am_l9c_1129/`, `runs_vast/gemma_e4b_pilot_1129/`, `am9_arms.py`, `am9_report.py`, 방어는 `runs_projectb/r1203_am_defense_nofix/` |
| PB E4B thoughts 위 위반 뉴런(`tab:pb`, `tab:pb-score`) | `runs_projectb/pbg_gemma_e4b_propensity/ana/`의 `pbv_select.py`, `pbv_lanes.sh`, `pbvc_conf.sh`, `pbcr_conf.sh`, `pbcr_rand.py`, `pbfe45.sh`, `thought_pos.py` |

### 5.2절 Why the agents misbehave

| 논문 | 코드 |
|---|---|
| 두 경로 비교(`tab:two-way`, `app:two-way`) | `tw_stats.py`, `tw_report.py`, `tw_tag.sh`(나머지 층 Haiku 라벨), `runs_projectb/tw_two_way_1207/` |
| 행동 토큰 정렬 점수 $s_j$, zero-shot 검출기 | `ab_n1.py` |
| AM 결정 시점(`tab:am-where`): prefix 재표집과 창 ablation | `ab_ne.py`(`amfork`, `amfork_report`, `amdense`), `t8_chain.sh`, `t8b.sh`, `am_t9f_arms.py` |
| AM 프롬프트 단서(goal 문장, 이메일) | `ab_t9x.py` |
| AgentDojo 결정 시점 attention(L19H11) | `ab_ne.py attn` |
| 단계별 편집(`tab:stages-all`) | `runs_projectb/st6_stages_1209/`, `pb_serve_st6.py`, `st6_pb.py`, `st6_pb_replay.py` |
| commit: attribution 세트, 이름 강제, 이름 질문 | `ab_search.py`, `ab_ne.py`(`t1sets`, `forced`, `naming`), `chain_srch_*.sh`, `srch_*.sh` |
| preamble 수술 | `ab_n4_dojo.py` |
| hard negative와 gate, call-onset probe | `ab_hn.py`, `hn_*.sh`, `ab_ne.py probes` |
| carry: PB attention 평균 교체 | `pb_serve_v4.py`(연산 `replace`), `pb_lane_c2.sh`, `pb_lane_c2p.sh` |
| 벤치마크 간 겹침(`app:overlap`) | `ab_ne.py common`, `ab_distrib.py` |

### 5.3절 Acting on the cause

| 논문 | 코드 |
|---|---|
| AgentDojo reader 상한(`tab:dojo-all`, `tab:dojo-all-full`) | 4B: `ab_ne.py`(`readcap`, `readsets`, `readarms`, `readgen`, `gensets`, `noinj`, `pathcheck`), `ne_t6.sh`, `x18_*.sh`, `x19r_chain.sh`, `ab_xfit.py`, `dojo_suite.py`. 9B: `runs_vast/qwen9b_agentdojo_x22_1129/`. E4B: `runs_vast/gemma_e4b_pilot_1129/`, `runs_projectb/gemma_e4b_agentdojo_g4d2_1130/`. 12B: `runs_projectb/g12_gemma12b/` |
| instruction 뉴런(`tab:dojo-instr`) | `adjl_arms.py`, `adjl_armsx.py`, `adjl_report.py`, `runs_projectb/adjl4_qwen4b_instruction_neurons_1207/`, `runs_vast/adjl_q9_g4_instruction_neurons_1207/` |
| 다른 banking 반쪽, 생성 토큰 대조 | `rest_cd2_report.py`, `runs_vast/adjl_q9_g4_instruction_neurons_1207/rest_smoke_ngen.py` |
| PB 도구 이름 뉴런 4B(`tab:pb`) | `ab_pb.py`(`armsviox`, 세트 `s0nm64`), `pb_serve_v4.py`(site `prename`, 연산 `shift`), `pb_lane*.sh` |
| PB 전체 에피소드 4B(`tab:pb-score`) | `pb_full_g0.sh`, `pb_full_g0b.sh`, `pb_full_g1.sh`, 무작위 arm `pb_full_g1r.sh` |
| PB 9B | `runs_projectb/pb9_qwen9b_propensity/`, 추가 무작위 seed `runs_projectb/abl_posthoc_1204/abl_arms.py`, 전체 에피소드 `runs_projectb/rest1208_q9_pb_full_order_controls/q9pb/`, `runs_vast/rest1208_q9_pb_full_box_1208/`, `rest_q9_merge.py` |
| PB E4B 도구 이름 편집이 깨지는 이유(`app:pb`) | `runs_projectb/pbg_gemma_e4b_propensity/ana/`의 `pbg_chain.sh`, `pbw_chain.sh`, `pbwp_*`, `pbwx_*`, `pbx_*`, `pbh_*`, `win_check.py`, `fmt_peek.py` |
| PB 12B safety 뉴런 256개(`tab:pb`, `tab:pb-score`, `app:g12`) | `runs_projectb/pb12_gemma12b_propensity/ana/`의 `p12q.sh`, `p12_scale.py`, `p12_thoughts_patch.py`, `pbs_select12.py`, `pbv12_*`, `pbt_lanes.sh` |

### 5.4절 How many neurons, and which

| 논문 | 코드 |
|---|---|
| 개수 ablation 4B(`fig:scaling`, `fig:scaling-pb`) | `cn_lens.py`, `cn_tag_pc.py`, `cn_select.py`, `cn_chain.sh`, `cn_lane.sh`, `cn_pc_chain.sh`, `cn_report.py`, `cn/manual_cnpb256c.sh` |
| 개수 ablation 9B·E4B | `runs_vast/cnq_q9_scaling_1206/`, `runs_vast/cng_e4b_scaling_1205/`, 첫 실행 `runs_projectb/cn2_qwen9b_e4b_scaling_1204/`, `cn2_*.sh`, `cn2_*.py`, `run_cn2_slice.sh` |
| 개수 ablation PB E4B·12B | `runs_projectb/pbg_gemma_e4b_propensity/ana/pbs_*`, `runs_projectb/pb12_gemma12b_propensity/ana/p12q.sh` |
| 풀 안 순서 대조(AM 풀 무작위 세 번, PB 64개 무작위 두 번) | `rest_d1_arms.py`, `rest_d1_judge.sh`, `rest_d1_report.py`, `rest_d3_arms.py`, `rest_d3_report.py`, `runs_projectb/rest1208_q9_pb_full_order_controls/` |

### 부록

| 논문 | 코드 |
|---|---|
| `app:pitfalls` 재채점 | `ab_strict.py`, `am_rescore.py`, `am_robust.py` |
| `app:am` 고칠 것 없는 프롬프트, 부작용 | `runs_projectb/r1203_am_defense_nofix/`, `am_collateral.py` |
| `app:am` Earlier steering | `runs_vast/am_steer_2080/` |
| `app:pb` 실패한 편집(E1-E10) | `ab_pb.py`, `pb_serve_v3.py`, `pb_lane_7b.sh`, `pb_lane_9.sh`, `pb_lane_10.sh` |
| `app:agentdojo` 다른 주입 문구, 판독, 깊이별 attribution | `ab_ne.py`(`gensets`, `readgen2`, `t1sets`), `ab_search.py` |
| `app:g12` | `runs_projectb/g12_gemma12b/`, `runs_projectb/abl_posthoc_1204/`(`g12h_arms.py`), `runs_projectb/rb_planb_general_check_1208/rbw/`, `rbam12.sh`, `dojo/rbf_g12_bulk.py`, `dojo/rbf_u1_bulk.py`, `rbg12.sh`, `rbo12.sh` |
| `app:tau2` | `tau2/` |

## 이 브랜치에 없는 것

- 논문 그림 `fig_scaling.pdf`, `fig_scaling_pb.pdf`(12-10판)를 그린 스크립트는 PC에도 서버에도 없습니다. 12-04판 `fig_scaling`은 `cn_fig.py`가 그렸습니다. `ex3.png`, `ex5.png`(`fig:ex3`, `fig:safety`)를 만든 코드도 없습니다.
- `app:am` "Carry-stage comparison beyond leaking"의 n-gram 기준선 코드는 찾지 못했습니다.
- 데이터, 결과, 배열(npz, npy, pt), 판정 캐시, 서버 접속과 파일 전송 스크립트는 넣지 않았습니다.
- 공개 벤치마크 원본 저장소(AgentDojo, agentic-misalignment, PropensityBench)는 넣지 않았습니다. 바꾼 파일만 들어 있습니다.
