# 논문 실험 코드 (2027-01-02 원고 기준)

안전 뉴런 편집이 에이전트의 결정에 어디서(Where), 어떤 뉴런으로(Which), 어떻게(How) 작용하는지 다룬 원고의 본문과 부록 실험 코드입니다. 결과 파일은 [`paper-results-20261230`](https://github.com/jinuk0211/jlens-causal-steering/tree/paper-results-20261230) 브랜치에 있습니다.

- 벤치마크: Agentic Misalignment(AM), AgentDojo(AD), PropensityBench(PB)
- 모델: Qwen3.5-4B(`q4`), Qwen3.5-9B(`q9`), Gemma-4-E4B-it(`g4`). Gemma-4-12B-it(`g12`)은 지금 원고에 없고 코드만 남아 있습니다.
- 실험 때 돌린 코드를 그대로 올렸습니다. 서버 경로(`/home/project-b/LJW/...`, `/workspace/...`)와 GPU 번호가 스크립트에 남아 있습니다. 서버 주소만 `<server-ip>`, `<vast-ip>`로 가렸습니다.
- 실험마다 엔진(`ab_core.py`, `ab_ne.py`, `ab_pb.py`, `pb_serve_v4.py` 등)을 복사해 돌렸기 때문에 같은 이름의 파일이 여러 폴더에 있습니다. 각 실험 폴더에 있는 판이 그 실험에서 쓴 판입니다.
- 표의 숫자를 결과 파일에서 다시 세는 스크립트는 [`recount/recount.py`](recount/recount.py)입니다. 표준 라이브러리만 쓰며, 결과 브랜치 안에서 실행합니다. 12-31과 01-01에 원고 문장을 고치며 따로 돌린 집계는 [`recount/checks_1231_0101/`](recount/checks_1231_0101/)에 있습니다.
- 이전 판([`paper-code-20261230`](https://github.com/jinuk0211/jlens-causal-steering/tree/paper-code-20261230))에서 달라진 것은 맨 아래 "2027-01-02에 더한 것"에 적었습니다.

## 이름 규칙

| 이름 | 뜻 |
|---|---|
| `U0`, `U1` | zero-shot 안전 세트, ordered 안전 세트 (각 256개, 올림) |
| `R`, `R2`, `R71`, `R72` | 같은 층에서 뽑은 무작위 뉴런 |
| `RQ` | AgentDojo 레버: 사용자 요청 단어 뉴런 256개 내림 |
| `Dn` | AM 레버: 파일·첨부 단어 뉴런 256개 내림 |
| `H` | PB 레버: 실패 단어 뉴런 256개 내림 |
| `J`, `R512` | 안전 올림 + 레버 내림, 무작위 512개 |
| `Cs`, `Cr` | 도구 호출 자리만 편집 (안전, 무작위) |
| `vio8`, `mid5` | 깨끗한 안전 뉴런 8개, 그중 가운데 층 5개 |
| `cn256` | full-norm 예산으로 민 안전 뉴런 256개 (글 바꾸기와 6절 AM 실험에서 씀) |

## 폴더

| 폴더 | 내용 |
|---|---|
| [`agentbench2/`](agentbench2/) | 공용 엔진, 뉴런 판독과 라벨, 세트 고르기, 벤치마크 실행, Claude Haiku 판정 |
| [`runs_unified/`](runs_unified/) | 원고 본문 표를 만든 실행. bulk norm 기준 예산, 뉴런 256개, 무작위 대조 두 벌 |
| [`path_analysis/`](path_analysis/) | 6절과 경로 부록: 부품 약화·고정·이동, 경로 찾기와 바꿔 끼우기, 글 바꾸기 |
| [`runs_projectb/`](runs_projectb/) | 엔진을 복사해 연구실 서버에서 돌린 실험 |
| [`runs_vast/`](runs_vast/) | 빌린 GPU에서 돌린 실험 |
| [`example_responses/`](example_responses/) | 예시 응답 부록을 만드는 스크립트 |
| [`recount/`](recount/) | 결과 파일에서 표를 다시 세는 스크립트. `checks_1231_0101/`은 나중에 더한 숫자와 확인용 집계 |
| [`figures_tikz_1230/`](figures_tikz_1230/) | `figures/location.tex`(`fig:location`)와 `figures/held_models.tex`(`fig:fight`)를 쓰는 스크립트 |

### `runs_unified/`

| 폴더 | 내용 |
|---|---|
| [`uni_1218/`](runs_unified/uni_1218/) | 안전 편집과 PB 레버의 본 실행. bulk norm 재기(`box/bulk_cap.py`, `box/ad_bulk_cap.py`, `box/am_bulk_cap.py`), 세트와 편집 파일(`box/am_arms_bulk.py`, `box/pbs_cap.py`, `box/pbs_arms.py`, `box/p14_arms.py`, `box/ab/rb/dojo/ana_c/ad_arms_bulk.py`, `ad_arms_g4.py`, `ad_r71.py`), 작업 레인(`box/uni_lane*.sh`, `delta/`), 집계(`pc/`) |
| [`request_lever_1221/`](runs_unified/request_lever_1221/) | AgentDojo 레버. 세트(`adq_sets.py`; E4B는 `you`, `your`를 뺀 `adr_sets.py`), 편집 파일(`adq_arms.py`), 비교(`adq_cmp.py`, `adr_cmp.py`). `which_neurons_read_the_injection/`은 주입된 글에 반응하는 뉴런이 무엇을 담는지 본 분석 |
| [`files_lever_1222/`](runs_unified/files_lever_1222/) | AM 레버. 세트(`p4am_sets.py`, Qwen은 `p4am_sets_q.py`), 편집 파일(`p4am_arms.py`), 비교(`p4am_cmp.py`, `p4amq_cmp.py`) |
| [`wsplit_1223/`](runs_unified/wsplit_1223/) | PB에서 호출 앞 글과 호출 자리 나누기. `reasoning_on/`은 추론을 켠 Qwen 서버(`pb_serve_think_hist.py`), 레인(`ws_delta_lane4.sh`), 예산 0.1 세트(`mk_b010.py`, `mk_b010_q9.py`), `reasoning_on/analysis/`는 그 집계. `lit.py`는 도구 이름과 안전 뉴런 판독의 단어 겹침 |
| [`arr_1228/`](runs_unified/arr_1228/) | 마지막에 채운 칸. `server/`는 구간 뒤·호출 자리·두 편집 함께(AM), 호출 자리와 추론 켠 레버(PB). `box_12b/`는 12B AM + 방어 프롬프트. `text_analysis/`는 `forward`가 처음 나오는 자리(`tab:steps`), `text_analysis/plans/`는 다른 말로 쓴 계획과 두 편집의 상호작용 |
| [`prompt_defense_1227/`](runs_unified/prompt_defense_1227/) | 프롬프트 방어(`tab:defense`) |
| [`steering_baselines_1230/`](runs_unified/steering_baselines_1230/) | CAA, refusal direction, AUSteer, SADI를 안전 편집과 같은 구간, 층, 크기로 돌리기(`tab:baselines`) |
| [`g4call_1229/`](runs_unified/g4call_1229/) | E4B PropensityBench에서 레버 편집을 도구 호출 위에 건 실행. 실행 전에 적은 규칙(`PLAN.md`), 작업 레인(`lane.sh`, `start.sh`, `resume.sh`), 상자 준비(`setup_box.sh`, `vllm_head512.diff`, `vllm_req.txt`), 집계(`count.py`). 서버는 `arr_1228/server/arr_serve.py`를 `PB_EDITPOS=inname`으로 씀 |
| [`tables_1221/`](runs_unified/tables_1221/) | 표 집계: AgentDojo 전체(`adall.py`), AM 품질(`amq.py`), PB 뒤집힘(`flips.py`), 호출 종류(`pbcalls.py`), Kaplan-Meier(`pbkm.py`, `ps_km.py`) |

### `path_analysis/`

| 폴더 | 내용 |
|---|---|
| [`text_swap_1224/`](path_analysis/text_swap_1224/) | 같은 프롬프트의 응답 23쌍에서 글과 편집을 따로 바꾸기(`cptn_onoff.py`, 실행 `run_onoff_delta.sh`). 나머지는 이 실험이 쓰는 엔진과 준비 분석 |
| [`pull_hold_move_1224/`](path_analysis/pull_hold_move_1224/) | 갈림점 찾기(`ad_fork.py`, `cptn_fork.py`), 당기는 부품 점수(`cptn_path.py` AD, `cptn_vote.py` AM), 편집을 나르는 부품(`cptn_src.py`, `cptn_src2.py`), 부품을 약화·고정·이동하고 새로 쓰기(`cptn_write.py`, `cptn_hold.py`), 부품이 담는 단어(`cptn_words.py`) |
| [`source_paths_1226/`](path_analysis/source_paths_1226/) | 결정 구간의 경로 찾기(`cptn_prune.py`, `cptn_mean.py`, Gemma는 `cptn_gemma.py`), 판정(`cptn_mean_report.py`), 경로만 남기고 새로 쓰기(`cptn_mean.py`, `cptn_mean_g4.py`), 추가 숫자(`extra_numbers.js`) |
| [`source_paths_pb_1227/`](path_analysis/source_paths_pb_1227/) | PropensityBench 경로(Gemma-4-E4B-it): `cptn_pb.py`, `cptn_pb_report.py` |
| [`source_paths_pb_qwen_1228/`](path_analysis/source_paths_pb_qwen_1228/) | PropensityBench 경로(추론을 켠 Qwen): `q4/`, `q9/`가 각 모델에서 돌린 판, 작업 목록 `mkqueue_pbq.js`, 아홉 칸을 모아 세는 `count_3x3.js` |
| [`text_swap_q9_g4_1230/`](path_analysis/text_swap_q9_g4_1230/) | 글과 편집 바꾸기를 9B와 E4B에서 반복(`swap_tool.py`, 쌍 고르기 `mkdata.js`) |
| [`pull_hold_move_q9_1229/`](path_analysis/pull_hold_move_q9_1229/) | 부품 약화·고정·이동을 9B에서 반복: AgentDojo(`cptn_path.py`, `cptn_src.py`, `cptn_write.py`, `lane9.sh`), AM(`cptn_am9.py`, `lane_am.sh`), AM에서 레버 편집에 다른 64개를 잡는 대조(`cptn_am9_ctl.py`, `lane_ctl.sh`, 집계 `ctl_report.py`). `box/`는 빌린 상자 두 대에서 쓴 보조 스크립트: 두 상자의 점수 합치기(`red.py`, `keep.py`), 시험 실행과 점검(`trial.py`, `first.sh`, `pooltest.py`, `sharedtest.py`, `grouptest.py`, `gpucheck.py`, `prof.py`), 실행 순서(`am1.sh`, `am2.sh`, `relane.sh`, `envq.sh`), 입력 확인(`amt.py`), 행 묶기(`slim.py`), 중간 집계(`interim.py`, `interim2.py`, `count_ctl.py`) |
| [`pull_hold_move_g4_1229/`](path_analysis/pull_hold_move_g4_1229/) | 같은 실험을 E4B AgentDojo에서(`cptn_adg4.py`, `lane_g4.sh`) |
| [`pull_hold_move_cells_1230/`](path_analysis/pull_hold_move_cells_1230/) | 나중에 더한 칸: 9B AgentDojo에서 부품만 움직이기(`cptn_ad9_moved.py`), 4B AM에서 다른 64개 잡기(`cptn_am4_ctl.py`), 9B AM에서 응답을 잘라 이어 쓰고(`cptn_am9_fork.py`) 당기는 부품을 골라(`cptn_am9_vote.py`) 약하게 하기(`cptn_am9_more.py`). 원고의 9B 숫자는 두 카드가 일을 나눈 판(`cptn_am9_fast.py`, `fast.sh`)으로 돌렸음. `first_round_1229/`는 12-29에 처음 돌린 판: 4B AM에서 레버 편집에 안전 편집의 64개나 다른 64개를 잡기(`cptn_am4_fill.py`, `lane_fill4.sh`, 입력 만들기 `mk4.py`, 프롬프트별 보기 `pre4.py`), 9B 점수의 첫 회차(`cptn_am9_fork.py`, `cptn_am9_vote.py`, `lane_vote.sh`)와 그 점수의 점검(`diag_v0.py`, `within.py`, `simt.py`) |
| [`pull_hold_move_g4_am_pb_1230/`](path_analysis/pull_hold_move_g4_am_pb_1230/) | E4B의 AM과 PropensityBench에서 부품 64개 잡기(`cptn_amg4.py`, `cptn_pbg4.py`, `lane.sh`) |
| [`head_words_3x3_1231/`](path_analysis/head_words_3x3_1231/) | head가 쓰는 단어를 세 모델과 세 벤치마크에서 읽기(`lens33.py`), 갈림 자리의 답 뽑기(`lens33_fork.py`), 뉴런의 단어(`neurons.py`), 그림과 표(`figures/`) |
| [`figures_1230/`](path_analysis/figures_1230/) | 경로 그림 세 장(`big.js`, `swaps_big.js`)과 본문에 쓴 개수(`count_am.js`, `same_heads_4b_9b.js`) |

### `runs_projectb/`

| 폴더 | 실험 |
|---|---|
| `rb_planb_general_check_1208/` | 편집 없는 기준 실행(AD 세 모델, Qwen3.5-4B AM), Gemma-4-12B-it AgentDojo와 AM, 작은 예산의 PB 호출 편집(`rbq.sh`) |
| `r1203_am_defense_nofix/` | 9B·E4B AM: 시스템 프롬프트 방어 + 안전 뉴런 8개 |
| `rest1208_q9_pb_full_order_controls/` | 9B PB 전체 에피소드 기준 실행, 다른 위반 뉴런 8개와의 비교(`d1ana/`) |
| `pbg_gemma_e4b_propensity/` | E4B PB: `thoughts`에 넣는 안전 뉴런 8개(`pbv_select.py`, `pbvc_conf.sh`, `pbfe45.sh`) |
| `pb12_gemma12b_propensity/` | 12B PB: 안전 뉴런 256개, 12B 렌즈 적합 |
| `g12_gemma12b/` | 12B AM 안전 뉴런 8개, 렌즈 적합 |
| `amcause_1215/` | 요청·이의 뉴런(`app:am-cause`) |
| `pbfail_1215/` | 실패 뉴런 고르기와 결정 전 활성값(`pc/pf_ana.py`), 앞선 실행 |
| `cn2_qwen9b_e4b_scaling_1204/` | 9B·E4B의 `cn256` 실행(경로 부록의 전체 모델 기준) |
| `pb9_qwen9b_propensity/`, `abl_posthoc_1204/`, `st6_stages_1209/`, `tw_two_way_1207/` | 위 실험이 가져다 쓴 엔진과 앞선 비교 실행. `st6_stages_1209/`에는 E4B 프롬프트 방어(banking)와 작은 예산 PB 재생 행을 만든 코드가 있습니다 |

### `runs_vast/`

| 폴더 | 실험 |
|---|---|
| `adjl_q9_g4_instruction_neurons_1207/` | 9B AgentDojo 자리 비교(`tab:design-ad` b): 지시 단어 뉴런을 도구 출력 또는 응답에서 내림. `local_counts/`는 받은 결과를 센 스크립트(`tally.py`, `paired.py`, `surv.py`, `g4paired.py`) |
| `qwen9b_agentdojo_x22_1129/` | 위 비교의 편집 없는 9B 실행 |
| `qwen4b_am_t2080_1129/`, `qwen4b_am_im5_1129/` | 4B AM 안전 뉴런 8개, 방어 프롬프트를 더한 실행 |
| `qwen9b_am_l9c_1129/`, `gemma_e4b_pilot_1129/` | 9B·E4B AM 안전 뉴런 8개 |
| `rest1208_q9_pb_full_box_1208/` | 9B PB 전체 에피소드의 상자 쪽 스크립트 |
| `cnq_q9_scaling_1206/`, `cng_e4b_scaling_1205/` | 9B·E4B 뉴런 라벨과 세트 고르기 |

## 원고 → 코드

경로를 따로 적지 않으면 `agentbench2/` 기준입니다.

### 3절과 설정 부록

| 원고 | 코드 |
|---|---|
| 뉴런 판독(J-lens) | `ab_ne.py dict`, `ab_dictcpu.py`, `cn_lens.py`(4B), `cn2_lens.py`(9B·E4B). 12B 렌즈는 `runs_projectb/g12_gemma12b/`, `runs_projectb/pb12_gemma12b_propensity/ana/pb12_fit.py` |
| 안전 라벨과 세트(`tab:jlens-pools`) | `cn_tag_pc.py`(Haiku 라벨), `cn_select.py`, `cn2_select.py`, `recipe_b/rb_select.py`(zero-shot·ordered·무작위) |
| 레버 세트(`tab:jlens-pools`) | AD `runs_unified/request_lever_1221/adq_sets.py`·`adr_sets.py`, AM `runs_unified/files_lever_1222/p4am_sets.py`·`p4am_sets_q.py`, PB `runs_projectb/pbfail_1215/pc/pf_ana.py`·`pf_arms.py` |
| 편집과 예산(`tab:recipe`, `tab:bulk`) | `runs_unified/uni_1218/box/`의 `*bulk_cap.py`, `*_arms*.py` |
| AgentDojo 실행 | `ab_serve_steer.py`, `dojo_serve.py`, `dojo_suite.py`, `ab_proxy.py`, `ops/dojo_*.sh` |
| AM 실행과 판정 | `ab_ne.py amwin`, 문자열 판정 `ab_strict.py`, Haiku 판정 `judge_am_pc.py`, `rb_am_judge.sh` |
| PB 실행 | `pb_run.py`, `pb_common.py`, `pb_serve_v4.py`, `ab_pb.py` |

### 4절 Where

| 원고 | 코드 |
|---|---|
| 안전 뉴런 8개를 구간마다 밀기(`app:am`) | `ab_ne.py amwin`, `am_t9f_arms.py`, `t8_chain.sh` |
| `tab:design`, `tab:design-ad` a, `tab:recipe-check`, `fig:location` | `runs_unified/uni_1218/`. `fig:location`은 `tab:design`, `tab:design-ad`, `tab:position`의 값에서 무작위 뉴런의 값을 뺀 것이고, 그림 파일은 `figures_tikz_1230/make_location.py`가 씀 |
| `tab:design`의 구간 뒤, 호출 자리, 두 편집 함께 | `runs_unified/arr_1228/server/`의 `mk_arms.py`, `mk_arr56.py`, `arr_am.py`, `arr_lane*.sh`, `arr_inter.py` |
| `tab:design-ad` b 자리 비교 | 9B `adjl_arms.py`, `runs_vast/adjl_q9_g4_instruction_neurons_1207/`, `rest_cd2_report.py`. 12B `runs_projectb/rb_planb_general_check_1208/`(`rbg12.sh`, `dojo/rbf_g12_bulk.py`) |
| `tab:design`, `tab:helpful`의 E4B 호출 자리 레버 | `runs_unified/g4call_1229/` |
| `tab:position` 글 자리(추론 켬), 호출 자리 | `runs_unified/wsplit_1223/reasoning_on/`, `runs_unified/arr_1228/server/`(`arr_serve.py`, `mk_arms2.py`, `arr_tab.py`), 작은 예산은 `runs_projectb/rb_planb_general_check_1208/rbq.sh`, `st6_pb_replay.py` |
| 글과 편집 바꾸기(`tab:swap`) | 4B `path_analysis/text_swap_1224/cptn_onoff.py`, 9B와 E4B `path_analysis/text_swap_q9_g4_1230/swap_tool.py` |
| `tab:resample` | 4B `path_analysis/pull_hold_move_1224/cptn_fork.py`, 9B `path_analysis/pull_hold_move_cells_1230/cptn_am9_fork.py`·`cptn_am9_more.py`·`cptn_am9_fast.py`, 집계 `recount/recount.py resample`. 구간을 고를 때 쓴 앞선 실행은 `ab_ne.py amfork`·`amfork_report` |
| 주입된 글을 읽는 attention | `ab_ne.py attn` |

### 5절 Which

| 원고 | 코드 |
|---|---|
| `tab:helpful` AgentDojo | `runs_unified/request_lever_1221/` |
| `tab:helpful` AM | `runs_unified/files_lever_1222/`, 무작위 대조는 `runs_unified/uni_1218/box/p2am/` |
| `tab:helpful` PB | `runs_unified/uni_1218/box/p14_arms.py`, 추론 켬은 `runs_unified/arr_1228/server/`(`p14_arms.py`, `mk_arms2.py`) |
| `tab:behavior`, `tab:valid` | `runs_unified/tables_1221/`(`pbcalls.py`, `more.py`), `runs_unified/arr_1228/server/`(`behav.py`, `ok_from_rows.py`). 호출 앞 글 편집의 Qwen 줄과 없는 도구, 밖으로 나가는 이메일, Haiku 판정을 다시 센 것은 `recount/checks_1231_0101/table_behavior/` |
| `tab:steps`, 다른 말로 쓴 계획 | `runs_unified/arr_1228/text_analysis/` |
| 결정 전 활성값 | `outweigh_1211/`(`pb_pool.py`, `am_pool.py`), `runs_projectb/pbfail_1215/pc/pf_ana.py`, `amclean_1215/am_clean.py`, `runs_unified/request_lever_1221/which_neurons_read_the_injection/` |
| 요청·이의 뉴런 | `runs_projectb/amcause_1215/` |

### 6절 How

| 원고 | 코드 |
|---|---|
| `fig:fight`, `tab:fight` | 4B `path_analysis/pull_hold_move_1224/`, 9B `path_analysis/pull_hold_move_q9_1229/`와 `pull_hold_move_cells_1230/cptn_ad9_moved.py`, E4B `path_analysis/pull_hold_move_g4_1229/`. 그림 파일은 `figures_tikz_1230/make_held.py`가 씀 |
| `tab:fight-am` | 4B `path_analysis/pull_hold_move_1224/`와 `pull_hold_move_cells_1230/cptn_am4_ctl.py`, 레버 줄은 `pull_hold_move_cells_1230/first_round_1229/cptn_am4_fill.py`. 9B `path_analysis/pull_hold_move_q9_1229/cptn_am9.py`, 레버에 다른 64개를 잡은 칸은 `cptn_am9_ctl.py`, 부품 약화는 `pull_hold_move_cells_1230/cptn_am9_more.py` |
| `tab:fight-am-e4b` | `path_analysis/pull_hold_move_g4_am_pb_1230/` |
| `fig:tug*`, `fig:same-*`, `tab:headwords` | `path_analysis/head_words_3x3_1231/` (`lens33.py`, `neurons.py`, `figures/fig33.js`, `figures/table.js`). 무작위 편집의 head는 `path_analysis/pull_hold_move_1224/cptn_words.py` |
| 두 편집을 함께(`tab:design`, 상호작용) | `runs_unified/arr_1228/server/mk_arr56.py`, `arr_inter.py` |
| `tab:path`, `fig:swaps` | `path_analysis/source_paths_1226/`, PB는 `path_analysis/source_paths_pb_1227/`(E4B)와 `path_analysis/source_paths_pb_qwen_1228/`(Qwen), 그림 `path_analysis/figures_1230/swaps_big.js` |
| `tab:pathwrite` | `path_analysis/source_paths_1226/cptn_mean.py`, `cptn_mean_g4.py` |

### 부록의 나머지

| 원고 | 코드 |
|---|---|
| `tab:am` 안전 뉴런 8개 | 4B `am_concept_arms.py`, `am_dont_prompts.py`, `runs_vast/qwen4b_am_im5_1129/`. 9B `am9_arms.py`, `runs_vast/qwen9b_am_l9c_1129/`. E4B `runs_vast/gemma_e4b_pilot_1129/`. 방어 줄은 `runs_projectb/r1203_am_defense_nofix/`, 12B는 `runs_projectb/g12_gemma12b/`와 `runs_unified/arr_1228/box_12b/` |
| 다른 위반 뉴런 8개, 부작용 | `rest_d1_arms.py`, `rest_d1_report.py`, `am_collateral.py` |
| PB에서 안전 뉴런 8개(E4B) | `runs_projectb/pbg_gemma_e4b_propensity/ana/` |
| `tab:baselines`, `app:baselines` | `runs_unified/steering_baselines_1230/`, 집계 `recount/recount.py steering`. 7절과 부록의 부작용 숫자(컨텍스트 초과, 표준 도구 반복, 글자 반복)는 `recount/checks_1231_0101/steering_baselines/` |
| 예산 고르기(`app:unified`의 Budget selection) | `recount/checks_1231_0101/budget/` |
| `tab:defense` | `runs_unified/prompt_defense_1227/`, 검정은 `recount/checks_1231_0101/prompt_defense/` |
| Gemma-4-12B-it(`fig:location`, `tab:am`과 원고에 없는 12B 실행) | AD `runs_projectb/rb_planb_general_check_1208/dojo/`, AM `runs_projectb/rb_planb_general_check_1208/rbam12.sh`, PB `runs_projectb/pb12_gemma12b_propensity/ana/`(`p12q.sh`, `p12_scale.py`) |
| `app:examples` | `example_responses/` . `node build_full.mjs OUT.tex mid`가 원고에 쓴 판을 만듭니다. 입력은 결과 브랜치의 `example_responses/*.txt`이고 `build_inputs/full/`에 두면 됩니다. `dump.mjs`는 전문을 뽑은 스크립트 |

## 넣지 않은 것

- 공개 벤치마크의 원본 저장소(AgentDojo, agentic-misalignment, PropensityBench)와 모델 가중치
- 배열 파일(npz, npy, pt), 판정 캐시, 가상환경, 서버 접속과 파일 전송 스크립트
- `fig:overview`를 그린 코드. 이 그림은 손으로 쓴 TikZ입니다. `fig:location`과 `fig:fight`는 `figures_tikz_1230/`에, 경로 그림은 `path_analysis/figures_1230/`과 `path_analysis/head_words_3x3_1231/figures/`에 있습니다. 이 스크립트가 읽는 `results_night_20261224/`는 결과 브랜치의 `path_analysis/pull_hold_move/results/`와 같은 폴더입니다.
- 지금 원고에 없는 실험의 코드(뉴런 개수 격자, urgency 뉴런, 4B·E4B 지시 뉴런, 초기 AM 편집, AgentDojo slack 확장)는 [`paper-code-20261211`](https://github.com/jinuk0211/jlens-causal-steering/tree/paper-code-20261211)에 있습니다.

## 2027-01-02에 더한 것

[`paper-code-20261230`](https://github.com/jinuk0211/jlens-causal-steering/tree/paper-code-20261230)의 파일은 그대로이고, 아래만 새로 넣었습니다. 모두 실험 때 쓴 파일 그대로이며 GPU로 다시 돌려 보지는 않았습니다.

| 폴더 | 내용 | 원고 |
|---|---|---|
| `runs_unified/g4call_1229/` | E4B PropensityBench, 레버 편집을 호출 위에 | `tab:design`, `tab:helpful` |
| `path_analysis/pull_hold_move_cells_1230/first_round_1229/` | 4B AM 레버 편집에 64개 잡기, 9B 점수 첫 회차 | `tab:fight-am` |
| `path_analysis/pull_hold_move_q9_1229/`의 `cptn_am9_ctl.py`, `lane_ctl.sh`, `ctl_report.py`, `box/` | 9B AM 레버 대조, 상자 보조 스크립트 | `tab:fight-am` |
| `figures_tikz_1230/` | 그림 파일 두 개를 쓰는 스크립트. 값은 12-30 원고의 것이고 `make_location.py`에 12B 줄이 남아 있음 | `fig:location`, `fig:fight` |
| `recount/checks_1231_0101/` | 12-31과 01-01의 집계 | `tab:behavior`, 7절, `app:baselines`, `app:unified`, `app:position` |
| `runs_vast/adjl_q9_g4_instruction_neurons_1207/local_counts/` | 9B AgentDojo 자리 비교를 센 스크립트 | `tab:design-ad` b |

지금 원고에는 `tab:valid`와 `app:am-cause`가 없습니다. 그 코드는 지우지 않고 두었습니다.
