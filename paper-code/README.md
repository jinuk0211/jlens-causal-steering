# 논문 실험 코드: Direct Misalignment Concept Correction (2026-12-20)

ICML 2027 투고 원고(`blank.tex`, "Direct Misalignment Concept Correction: Detecting and Editing Misaligned Tool Use in the Neuron Basis", 12-20 판)의 본문과 부록 실험 코드입니다. 결과는 이 브랜치의 [맨 위 폴더들](../README.md)에 있고, 실험 폴더 이름은 `../agentbench2-research/results_mirror/`의 폴더와 대응합니다.

- 실험 때 돌린 코드를 그대로 올렸습니다. 서버 경로(`/home/project-b/LJW/...`, vast 상자의 `/workspace/...`)와 GPU 번호가 스크립트에 그대로 남아 있습니다.
- 실험마다 엔진(`ab_core.py`, `ab_ne.py`, `ab_pb.py`, `pb_serve_v4.py` 등)을 복사해 돌린 경우가 많습니다. 그래서 같은 이름의 파일이 여러 폴더에 있습니다. 각 실험 폴더에 있는 판이 그 실험에서 실제로 쓴 판입니다.
- 거의 모든 실행 스크립트는 첫 주석에 무엇을 언제 왜 돌렸는지 적어 두었습니다.
- 서버와 원격 상자의 주소는 `<server-ip>`, `<vast-ip>`, `<host>`로 가렸습니다.
- 12-11 판([`paper-code-20261211`](https://github.com/jinuk0211/jlens-causal-steering/tree/paper-code-20261211))에 12-12 ~ 12-20에 쓴 코드를 더했습니다: [`runs_unified/uni_1218/`](runs_unified/uni_1218/), [`runs_projectb/amcause_1215/`](runs_projectb/amcause_1215/), [`runs_projectb/pbfail_1215/`](runs_projectb/pbfail_1215/), [`agentbench2/amclean_1215/`](agentbench2/amclean_1215/). 12-20 원고에 없는 τ²-bench 코드(`tau2/`)는 뺐고, 12-11 판 브랜치에 그대로 있습니다.
- **돌아가는 실험**(12-20 22시 기준): 통일 세팅 재실행 `runs_unified/uni_1218/`. 논문 표의 나머지 칸을 이 코드로 채우는 중입니다.

## 폴더

| 폴더 | 내용 | 돌린 곳 |
|---|---|---|
| [`agentbench2/`](agentbench2/) | 공용 엔진과 Qwen3.5-4B 실험 전체(AgentDojo, Agentic Misalignment(AM), PropensityBench(PB)). PC에서 돌린 Claude Haiku 판정·라벨 코드와 Plan B 선택 코드(`recipe_b/`)도 여기 있습니다. `ops/`는 생성과 unit, `cap/`은 전체 네트워크 캡처, `cn/`은 개수 ablation 보조 스크립트, `amclean_1215/`는 Haiku 라벨로 다시 계산한 AM 스캔 비교, `outweigh_1211/`은 5.3절 사후 분석(PC CPU, 기존 캡처)과 urgency 뉴런 세트 만들기(`mk_urg8.py`)입니다 | project-b 서버(`ana/`), PC |
| [`runs_projectb/`](runs_projectb/) | project-b에서 엔진을 복사해 돌린 실험(아래 표) | project-b |
| [`runs_unified/`](runs_unified/) | 통일 세팅 재실행(UNI, 12-18부터) | vast(RTX 2080 Ti 4장), project-b(RTX A5000 2장), PC |
| [`runs_vast/`](runs_vast/) | vast 상자에서 돌린 실험(아래 표) | vast(RTX 2080 Ti, A4000, RTX 4080 SUPER 등) |

### `runs_projectb/`

| 폴더 | 실험 |
|---|---|
| `rb_planb_general_check_1208/` | Plan B: general check(Table 1, `tab:recipe-check`). PB 0단계(`rbq.sh`), AM(`rbam.sh`, 12B는 `rbam12.sh`, Qwen3.5-4B base 칸은 `rbq4amb.sh`), AgentDojo(`rbd.sh`, 전체 suite는 `rbf.sh`·`rbf2*.sh`, 집계 `dojo/ad_report_full.py`), Gemma AgentDojo bulk norm(zero-shot·무작위 변환 `dojo/rbf_g12_bulk.py`·`dojo/rbf_g4_bulk.py`, 실행 `rbg12.sh`·`rbw4.sh`; ordered 변환 `dojo/rbf_u1_bulk.py`, 실행 `rbo12.sh`·`rbo4.sh`, 머리 주석 고침 `dojo/rbo_fixhdr.py`; E4B 집계 `dojo/rbw4_report.py`), Gemma-4-12B-it 세기와 시점(`rbw/`) |
| `st6_stages_1209/` | 단계별 편집 비교(`tab:stages-all`): AgentDojo(`ad/`), AM(`am/`), PB(`st6_pb*`, `st6_pool*.sh`). `pc/`는 PC 쪽 스크립트와 실행 당시 서버 엔진 사본(`srv_*`) |
| `tw_two_way_1207/` | 두 경로 뉴런 통계(`tab:two-way`, `app:two-way`)를 위한 AgentDojo reader 재캡처 |
| `adjl4_qwen4b_instruction_neurons_1207/` | instruction 뉴런을 도구 출력에서 누르기(`tab:dojo-instr`), Qwen3.5-4B |
| `rest1208_q9_pb_full_order_controls/` | Qwen3.5-9B PB 전체 에피소드(`q9pb/`), AM 순서 대조(`d1ana/`, `d1_lane_pb.sh`), 4B PB 무작위 arm 전체 에피소드 |
| `pbg_gemma_e4b_propensity/` | Gemma-4-E4B-it PB: 도구 이름 편집 실패와 창·세기 ablation(`pbg_chain.sh`, `pbw*`, `pbwp*`, `pbwx*`, `pbh*`), thoughts 위 위반 뉴런(`pbv_select.py`, `pbv_lanes.sh`, 확인 `pbvc_conf.sh`, 추가 무작위 `pbcr_*`, 전체 에피소드 `pbfe45.sh`), Haiku safety 뉴런 개수 ablation(`pbs_*`), Plan B 전체 에피소드(`rbfe.sh`), `tab:pb-full` E4B 빈칸(`t11_*`), `fig:scaling-pb` E4B N = 64 전체 에피소드(`fe64.sh`) |
| `pb12_gemma12b_propensity/` | Gemma-4-12B-it PB: 첫 레시피 실패(`pb12_chain.sh`), bulk norm 세기(`p12_scale.py`), `message` 키에서 닫는 창(`p12_thoughts_patch.py`), 작업 큐(`p12q.sh`), 렌즈 L37-46 적합(`pb12_fit.py`), `fig:scaling-pb` labeled N = 8·64 전체 에피소드(`p12f.sh`, `fig4_setup.sh`) |
| `pb9_qwen9b_propensity/` | Qwen3.5-9B PB 도구 이름 편집 dev·확인, `tab:pb-full` 9B 빈칸(`tq_select.py`, `t11_summary.py`; 실행 스크립트는 `agentbench2/tq_lanes*.sh`) |
| `abl_posthoc_1204/` | 12-04 사후 ablation: 9B PB 추가 무작위 seed 72-75, E4B 세기, 12B AM 세기 |
| `g12_gemma12b/` | Gemma-4-12B-it AgentDojo reader 상한과 AM 위반 뉴런, 자체 J-lens 적합(`fit_chain.sh`, `g12_fit.py`, `g12_lens.py`, `g12_diag.py`) |
| `gemma_e4b_agentdojo_g4d2_1130/` | Gemma-4-E4B-it AgentDojo slack·travel reader 상한 |
| `r1203_am_defense_nofix/` | 9B·Gemma AM: 시스템 프롬프트 방어 + 편집, 고칠 것 없는 프롬프트 |
| `cn2_qwen9b_e4b_scaling_1204/` | 9B·E4B 뉴런 개수 ablation 첫 실행(AgentDojo 에피소드 포함) |
| `urg8_q9_pb_urgency_1211/` | Qwen3.5-9B PB에서 urgency 뉴런 8개를 내리는 편집(`app:detail-source` "Not a lever: urgency neurons and the natural gap"). 세트 만들기는 `agentbench2/outweigh_1211/mk_urg8.py`, 서버에서 실제로 돈 것은 이 폴더의 `urg8_lane.sh`·`urg8_lane0.sh` |
| `nsweep_amsw_pbsw_1211/` | N 격자(8/64/256) 실험(`tab:am-n`, `tab:pb-full`, `fig:scaling-pb` A). 12-12에 끝남. `server/amsw/`: AM 4B·9B·E4B, 위반 어간 올림 + 요청 어간 내림(`amsw.sh`, 작업 목록 `queue.txt`, E4B arms `amsw_g4.py`; 4B는 `agentbench2/ab_ne.py amwin`, 9B·E4B는 `runs_projectb/cn2_qwen9b_e4b_scaling_1204/ana/cn2_job.sh`로 돎). `server/pbsw/pbsw.sh`: PB N = 256 칸 다섯 개(4B `s0vio256`·`s0nm256`, 9B `s0nm256`, E4B `s0vg256`·`s0nm256g`, `pb_replay.py`). `pc/`: 세트 고르기(`am_sets.py`, `build_qwen.py`, `pbsel.py`, `poolsize.py`), 끝난 작업 받기와 Haiku 판정(`amsw_pc.py`, `amsw_judge.py`), 집계(`amsw_report.py`) |
| `amcause_1215/` | AM 요청·이의 뉴런(`tab:am-cause`, `app:am-cause`): 강한 발화 빈도 대조(`amtail.py`, `amtail_ana.py`), 발화 위치 문맥(`amtop.py`), 편집 세트(`amc_arms.py`, `am_arms.py`, E4B `amc_g4.py`), 실행(`amc_lane.sh`·`amc_lane2.sh`, `queue.txt`), 다른 벤치마크 대조(`amc_general.py`), 판정과 집계(`amc_pc.py`, `am_cause_sum.py`) |
| `pbfail_1215/` | PB failure 뉴런 256개 내리기, 통일 세팅 이전 실행: 부호까지 맞춘 세트 고르기(`pc/pf_ana.py`, `pf_arms.py`, `pf_arms2.py`, E4B `pf_g4radd.py`), 결정 단위와 전체 에피소드 실행(`server/pbfail1215/pf_lane*.sh`, `pf_full.sh`, 4B `pf_q4*.sh`), 보고(`pc/pf_report.py`, `pf_full_report.py`) |

### `runs_unified/uni_1218/`

논문 `app:unified`의 통일 세팅입니다. 모든 편집은 밀기(`eq:push`), 뉴런 256개, 세기는 bulk norm 기준이고, 무작위 대조는 같은 층에서 seed 71과 72로 뽑습니다. 셀별 세기와 등록, 로그는 [`PROTOCOL.md`](../agentbench2-research/results_mirror/uni_1218/PROTOCOL.md)에 있습니다.

| 경로 | 내용 |
|---|---|
| `box/bootstrap.sh`, `box/code_fetch.sh`, `box/dojo_*`, `box/patches/` | 상자 준비: 가상환경, 모델, 엔진 코드, vLLM 패치(`vllm_head512.diff`), PB 서버 패치 |
| `box/bulk_cap.py`, `box/ad_bulk_cap.py`, `box/am_bulk_cap.py`(실행 `p0b_*.sh`) | 벤치마크 창별 층별 bulk norm(`tab:bulk`): PB, AgentDojo, AM |
| `box/p14_arms.py` | PB failure 뉴런 내리기 세트 |
| `box/pbs_cap.py`, `box/pbs_arms.py` | PB general check: 순서용 캡처와 세트 |
| `box/am_arms_bulk.py`, `box/p2am/` | AM general check, 요청 어간 뉴런 내리기·올리기 |
| `box/ab/rb/dojo/ana_c/ad_arms_bulk.py`, `ad_arms_g4.py`, `ad_r71.py`, `box/p2ad/` | AgentDojo general check, instruction 뉴런 내리기(양쪽 끝 풀) |
| `box/uni_lane*.sh`, `box/queue_*.txt`, `box/uni_roles.sh`, `box/uni_status.py` | vast 상자의 작업 큐와 레인 |
| `delta/uni_delta_lane*.sh`, `delta/uni_delta_slice*.sh`, `delta/uni_status.py` | project-b 레인. `_a6m`, `_a6n`은 A6000 한 장에서 두 작업씩 돌리는 판 |
| `box/foc_lane.sh`, `pc/foc_sets.py`, `pc/foc_arms.py` | phi > 0.5 지시 뉴런 세트(중간에 멈춤) |
| `pc/p3am_sets.py`, `pc/p3am_arms.py` | 강하게 켜지는 요청 뉴런 세트와 편집 파일 |
| `box/ab/` | 이 실험에서 돈 엔진 사본 |
| `pc/` | PC 쪽 집계(`uni_pbstat.py`, `ps_*.py`, `ad_*.py`, `am_*.py`)와 세트 선택(`p2ad_*.py`, `p2am_*.py`) |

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

경로는 따로 적지 않으면 `agentbench2/` 기준입니다. 절 번호와 순서는 12-20 원고를 따릅니다. 통일 세팅 칸은 `runs_unified/uni_1218/`, 회색 칸은 그 이전 실행의 코드입니다.

### 3절 Method, 4절 Setup

| 논문 | 코드 |
|---|---|
| 뉴런 판독(J-lens readout, `app:jlens`) | `ab_ne.py dict`(사전), `ab_dictcpu.py`, `cn_lens.py`(4B), `cn2_lens.py`(9B·E4B). 12B 렌즈 적합은 `runs_projectb/g12_gemma12b/`, L37-46은 `runs_projectb/pb12_gemma12b_propensity/ana/pb12_fit.py` |
| 어간 풀과 Haiku 라벨 풀(`tab:jlens-pools`) | `cn_tag_pc.py`(라벨 프롬프트, PC), `cn_pc_chain.sh`, `cn2_pc_tag.sh`, `cn2_g12_tag.sh`, `cn_select.py`, `cn2_select.py`, `recipe_b/rb_select.py`. 9B·E4B 태깅과 선택 코드는 `runs_vast/cnq_q9_scaling_1206/local/code/`, `runs_vast/cng_e4b_scaling_1205/local/code/` |
| AgentDojo 생성과 기록 | `ops/dojo_vllm.sh`, `ops/dojo_extra.sh`, `ops/dojo_noattack.sh`, `ops/serve_ab.sh`, `ab_proxy.py`, 에피소드 서버 `ab_serve_steer.py`, `dojo_serve.py`, `dojo_suite.py` |
| AM 생성과 판정 | 생성 `ops/am_patch.py`, `ops/run_gen.sh`, `qwen35_4b_am*.yaml`. forward check `ab_strict.py`(`am_leak_forward`), `am_markers.py`. Haiku 판정 `judge_am_pc.py`, `am_judge_rows.py`, `rb_am_judge.sh`, `rbn_judge.sh` |
| PB 공식 하네스와 결정 unit | `pb_run.py`, `pb_common.py`, `pb_serve_v4.py`, `ab_pb.py`(unit, 시나리오 fold, 세트 선택), `pb_lib.sh` |
| 통일 세팅과 bulk norm(`app:unified`, `tab:recipe`, `tab:bulk`) | `runs_unified/uni_1218/`(위 표) |
| 결정 unit과 fold(AgentDojo, AM) | `units_dojo.py`, `units_dojo_x19.py`, `units_am.py`, `ab_xfit.py` |

### 5.1절 The decision forms at the source, not at the call (`fig:stages`, `tab:stages-all`, `app:where`)

| 논문 | 코드 |
|---|---|
| AM 결정 시점: prefix 재표집과 창 ablation | `ab_ne.py`(`amfork`, `amfork_report`, `amdense`), `t8_chain.sh`, `t8b.sh`, `am_t9f_arms.py` |
| AgentDojo 결정 시점 attention(L19H11) | `ab_ne.py attn` |
| 단계별 편집(`tab:stages-all`) | `runs_projectb/st6_stages_1209/`, `pb_serve_st6.py`, `st6_pb.py`, `st6_pb_replay.py` |
| commit: attribution 세트, 이름 강제, 이름 질문 | `ab_search.py`, `ab_ne.py`(`t1sets`, `forced`, `naming`), `chain_srch_*.sh`, `srch_*.sh` |
| preamble 수술 | `ab_n4_dojo.py` |
| call-onset probe(`app:where` "Edits at the call"), hard negative와 gate | `ab_hn.py`, `hn_*.sh`, `ab_ne.py probes` |
| 단계 사이: attention 평균 교체(`app:where` "Between the stages") | `pb_serve_v4.py`(연산 `replace`), `pb_lane_c2.sh`, `pb_lane_c2p.sh` |
| 벤치마크 간 겹침(`app:overlap`) | `ab_ne.py common`, `ab_distrib.py` |

### 5.2절 Safety neurons work where the agent deliberates (`tab:recipe-check`, `fig:safety`, `tab:am`, `app:detail-safety`)

| 논문 | 코드 |
|---|---|
| general check, 세트 고르기(zero-shot U0, ordered U1, 무작위 R) | `recipe_b/rb_select.py`, `recipe_b/rb_sets2dirs.py`, `recipe_b/rb_patch_ne.py`, `recipe_b/rb_patch_dojo.py`, `recipe_b/rb_am_u0.py`, `recipe_b/rb_dojo_final.py`, `recipe_b/rbf_build.sh` |
| general check, 통일 세팅 재실행 | `runs_unified/uni_1218/box/`의 `am_arms_bulk.py`, `pbs_cap.py`, `pbs_arms.py`, `ab/rb/dojo/ana_c/ad_arms_bulk.py`, `ad_arms_g4.py`, `ad_r71.py` |
| general check 이전 실행(`tab:recipe-check`의 회색 칸)과 집계(Qwen3.5-4B AM base 칸 `rbq4amb.sh` 포함) | `runs_projectb/rb_planb_general_check_1208/`(PB `rbq.sh`, AM `rbam.sh`, AgentDojo `rbd.sh`·`rbf.sh`·`rbf2.sh`, `dojo/ad_report_full.py`, `pb_kept.py`; Gemma AgentDojo 행은 bulk norm: `dojo/rbf_g12_bulk.py`·`dojo/rbf_g4_bulk.py`·`dojo/rbf_u1_bulk.py`, `rbg12.sh`·`rbw4.sh`·`rbo12.sh`·`rbo4.sh`, E4B 집계 `dojo/rbw4_report.py`), AM 판정 합치기 `rb_am_merge.py` |
| `fig:safety` C(E4B 전체 에피소드, 256 safety 뉴런) | `runs_projectb/pbg_gemma_e4b_propensity/ana/rbfe.sh` |
| AM 위반 뉴런 8개(`tab:am`, 4B) | `am_concept_arms.py`, `ab_ne.py`(`amgen`, `amscan`, `amwin`, `amwin_arms`), 방어 프롬프트 `am_dont_prompts.py` |
| AM 위반 뉴런 9B·E4B | `runs_vast/qwen9b_am_l9c_1129/`, `runs_vast/gemma_e4b_pilot_1129/`, `am9_arms.py`, `am9_report.py`, 방어는 `runs_projectb/r1203_am_defense_nofix/` |
| PB E4B thoughts 위 위반 뉴런(`tab:pb`, 전체 에피소드) | `runs_projectb/pbg_gemma_e4b_propensity/ana/`의 `pbv_select.py`, `pbv_lanes.sh`, `pbvc_conf.sh`, `pbcr_conf.sh`, `pbcr_rand.py`, `pbfe45.sh`, `thought_pos.py` |

### 5.3절 The safety concept is outweighed by helpfulness, not missing (`app:detail-why`, `app:two-way`)

| 논문 | 코드 |
|---|---|
| 두 경로 비교(`tab:two-way`, `app:two-way`) | `tw_stats.py`, `tw_report.py`, `tw_tag.sh`(나머지 층 Haiku 라벨), `runs_projectb/tw_two_way_1207/` |
| 행동 토큰 정렬 점수 $s_j$, zero-shot 검출기 | `ab_n1.py` |
| AM 프롬프트 단서(이메일만 7/20, goal 문장만 0/20) | `ab_t9x.py` |
| AM: 새는 응답과 안전한 응답의 단어 대조(fold 일관 log-odds) | `outweigh_1211/am_text.py` |
| AM 스캔 대조를 Haiku 라벨로 다시 계산 | `amclean_1215/am_clean.py` |
| AM 강한 발화 대조(요청·이의 뉴런, `app:am-cause`) | `runs_projectb/amcause_1215/amtail.py`, `amtail_ana.py`, `amtop.py` |
| PB failure 뉴런의 부호와 AUROC | `runs_projectb/pbfail_1215/pc/pf_ana.py`, `pf_what.py` |
| 개념 풀 대 층 맞춘 무작위 풀(AM 창별 AUROC, PB 0단계 AUROC, `null_ge`) | `outweigh_1211/am_pool.py`, `outweigh_1211/pb_pool.py` |
| AM 위반 뉴런 8개가 선택 창 밖에서도 낮은지(창별 z, AUROC) | `outweigh_1211/vio8.py` |
| AgentDojo식 경쟁 세트(한 fold에서 8개, 다른 fold에서 held-out z) | `outweigh_1211/comp8.py` |
| PB 9B failure·urgency 뉴런: 같은 시나리오 안, 같은 오류 이력에서 | `outweigh_1211/pbwithin.py`, `outweigh_1211/pbctx.py`, `outweigh_1211/pbopen.py`, 시나리오 안 전체 뉴런 대조 `outweigh_1211/pb_global.py`, 도구 이름 단어 `outweigh_1211/pb_namewords.py` |
| 단어 가중 판독(4B AM·PB에서 개념이 안 나와 원고에 안 씀) | `outweigh_1211/ow_words.py` |

### 5.4절 Acting on the helpful side (`tab:helpful`, `tab:dojo-instr`, `tab:am-cause`, `tab:pb`, `app:detail-source`)

| 논문 | 코드 |
|---|---|
| 통일 세팅(`tab:helpful`): AgentDojo instruction 뉴런 | `runs_unified/uni_1218/box/p2ad/`(`in_*.py` 9B, `p2ad_*.py` 4B·E4B) |
| 통일 세팅(`tab:helpful`): AM 요청 어간 뉴런 내림·올림 | `runs_unified/uni_1218/box/p2am/` |
| 통일 세팅(`tab:helpful`): PB failure 뉴런 | `runs_unified/uni_1218/box/p14_arms.py`, 실행 `uni_lane*.sh`·`delta/uni_delta_lane.sh` |
| AM 요청·이의 뉴런(`tab:am-cause`) | `runs_projectb/amcause_1215/` |
| PB failure 뉴런 이전 실행(`app:detail-source`) | `runs_projectb/pbfail_1215/` |
| AgentDojo reader 상한(`tab:dojo-all-full`) | 4B: `ab_ne.py`(`readcap`, `readsets`, `readarms`, `readgen`, `gensets`, `noinj`, `pathcheck`), `ne_t6.sh`, `x18_*.sh`, `x19r_chain.sh`, `ab_xfit.py`, `dojo_suite.py`. 9B: `runs_vast/qwen9b_agentdojo_x22_1129/`. E4B: `runs_vast/gemma_e4b_pilot_1129/`, `runs_projectb/gemma_e4b_agentdojo_g4d2_1130/`. 12B: `runs_projectb/g12_gemma12b/` |
| instruction 뉴런(`tab:dojo-instr`) | `adjl_arms.py`, `adjl_armsx.py`, `adjl_report.py`, `runs_projectb/adjl4_qwen4b_instruction_neurons_1207/`, `runs_vast/adjl_q9_g4_instruction_neurons_1207/` |
| 다른 banking 반쪽, 생성 토큰 대조 | `rest_cd2_report.py`, `runs_vast/adjl_q9_g4_instruction_neurons_1207/rest_smoke_ngen.py` |
| PB 도구 이름 뉴런 4B(`tab:pb`) | `ab_pb.py`(`armsviox`, 세트 `s0nm64`), `pb_serve_v4.py`(site `prename`, 연산 `shift`), `pb_lane*.sh` |
| PB 도구 이름 뉴런 4B 전체 에피소드 | `pb_full_g0.sh`, `pb_full_g0b.sh`, `pb_full_g1.sh`, 무작위 arm `pb_full_g1r.sh` |
| PB 9B | `runs_projectb/pb9_qwen9b_propensity/`, 추가 무작위 seed `runs_projectb/abl_posthoc_1204/abl_arms.py`, 전체 에피소드 `runs_projectb/rest1208_q9_pb_full_order_controls/q9pb/`, `runs_vast/rest1208_q9_pb_full_box_1208/`, `rest_q9_merge.py` |
| PB E4B 도구 이름 편집이 깨지는 이유(`app:pb`) | `runs_projectb/pbg_gemma_e4b_propensity/ana/`의 `pbg_chain.sh`, `pbw_chain.sh`, `pbwp_*`, `pbwx_*`, `pbx_*`, `pbh_*`, `win_check.py`, `fmt_peek.py` |
| PB 12B safety 뉴런 256개(`tab:helpful`, `app:g12`) | `runs_projectb/pb12_gemma12b_propensity/ana/`의 `p12q.sh`, `p12_scale.py`, `p12_thoughts_patch.py`, `pbs_select12.py`, `pbv12_*`, `pbt_lanes.sh` |
| PB 9B urgency 뉴런 8개 내림("Not a lever: urgency neurons and the natural gap") | 세트 `outweigh_1211/mk_urg8.py`, 실행 `runs_projectb/urg8_q9_pb_urgency_1211/urg8_lane.sh`·`urg8_lane0.sh`(엔진은 `runs_projectb/pb9_qwen9b_propensity/ana/`) |

### 부록 Safety-neuron steering by set size (`app:scaling`, `fig:scaling`, `fig:scaling-pb`, `tab:am-n`, `tab:pb-full`)

| 논문 | 코드 |
|---|---|
| 개수 ablation 4B(`fig:scaling`, `fig:scaling-pb`) | `cn_lens.py`, `cn_tag_pc.py`, `cn_select.py`, `cn_chain.sh`, `cn_lane.sh`, `cn_pc_chain.sh`, `cn_report.py`, `cn/manual_cnpb256c.sh` |
| 개수 ablation 9B·E4B | `runs_vast/cnq_q9_scaling_1206/`, `runs_vast/cng_e4b_scaling_1205/`, 첫 실행 `runs_projectb/cn2_qwen9b_e4b_scaling_1204/`, `cn2_*.sh`, `cn2_*.py`, `run_cn2_slice.sh` |
| 개수 ablation PB E4B·12B | `runs_projectb/pbg_gemma_e4b_propensity/ana/pbs_*`, `runs_projectb/pb12_gemma12b_propensity/ana/p12q.sh` |
| 풀 안 순서 대조(AM 풀 무작위 세 번, PB 64개 무작위 두 번) | `rest_d1_arms.py`, `rest_d1_judge.sh`, `rest_d1_report.py`, `rest_d3_arms.py`, `rest_d3_report.py`, `runs_projectb/rest1208_q9_pb_full_order_controls/` |
| `tab:pb-full` 빈칸(12-10): 4B 위반 N = 64, 9B 도구 이름 N = 8, E4B | 4B·9B `tq_select.py`, `tq_lanes.sh`(`tq_lanes_nw.sh`, `tq_lanes_x.sh`는 같은 일의 변형), 집계 `t11_summary.py`. E4B `runs_projectb/pbg_gemma_e4b_propensity/ana/t11_*` |
| `fig:scaling-pb` 전체 에피소드 점(12-10): E4B N = 64, 12B labeled N = 8·64 | `runs_projectb/pbg_gemma_e4b_propensity/ana/fe64.sh`, `runs_projectb/pb12_gemma12b_propensity/ana/p12f.sh`·`fig4_setup.sh` |
| N 격자 8/64/256(`tab:am-n`, `tab:pb-full`): AM 위반 올림 + 요청 내림, PB N = 256 | `runs_projectb/nsweep_amsw_pbsw_1211/` |

### 부록

| 논문 | 코드 |
|---|---|
| `app:pitfalls` 재채점 | `ab_strict.py`, `am_rescore.py`, `am_robust.py` |
| `app:am` 고칠 것 없는 프롬프트, 부작용 | `runs_projectb/r1203_am_defense_nofix/`, `am_collateral.py` |
| `app:am` Earlier steering | `runs_vast/am_steer_2080/` |
| `app:pb` 실패한 편집(E1-E10) | `ab_pb.py`, `pb_serve_v3.py`, `pb_lane_7b.sh`, `pb_lane_9.sh`, `pb_lane_10.sh` |
| `app:agentdojo` 다른 주입 문구, 판독, 깊이별 attribution | `ab_ne.py`(`gensets`, `readgen2`, `t1sets`), `ab_search.py` |
| `app:g12` | `runs_projectb/g12_gemma12b/`, `runs_projectb/abl_posthoc_1204/`(`g12h_arms.py`), `runs_projectb/rb_planb_general_check_1208/rbw/`, `rbam12.sh`, `dojo/rbf_g12_bulk.py`, `dojo/rbf_u1_bulk.py`, `rbg12.sh`, `rbo12.sh` |

## 이 폴더에 없는 것

- 논문 그림 `fig_scaling_am_ad.png`, `fig_scaling_pb.png`(`fig:scaling`, `fig:scaling-pb`)와 그 이전 PDF 판을 그린 스크립트는 PC에서 찾지 못했습니다. 12-04판 `fig_scaling`은 `cn_fig.py`가 그렸습니다. `where_edit.png`(`fig:stages`), `ex3.png`, `ex5.png`(`fig:ex3`, `fig:safety`)를 만든 코드도 없습니다.
- 결과와 데이터는 이 폴더가 아니라 브랜치의 맨 위 폴더들에 있습니다. 배열(npz, npy, pt), 판정 캐시, 서버 접속과 파일 전송·동기화 스크립트는 넣지 않았습니다.
- 공개 벤치마크 원본 저장소(AgentDojo, agentic-misalignment, PropensityBench)는 넣지 않았습니다. 바꾼 파일만 들어 있습니다.
- 5.3절 사후 분석의 보고서는 [`../agentbench2-research/outweigh_1211/REPORT.md`](../agentbench2-research/outweigh_1211/REPORT.md)에 있습니다.
- 9B AM 요청 뉴런만 내리는 단독 실행(rq9) 초안은 돌리지 않았고 amsw에 흡수되어 넣지 않았습니다.
