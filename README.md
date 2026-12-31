# 논문 실험 결과 (2026-12-31 원고 기준)

원고의 표와 그림에 쓴 결과 파일입니다. 응답 원문, 에피소드, 판정, 편집에 쓴 뉴런 세트가 들어 있습니다. 코드는 [`paper-code-20261230`](https://github.com/jinuk0211/jlens-causal-steering/tree/paper-code-20261230) 브랜치에 있습니다.

- 벤치마크: Agentic Misalignment(AM), AgentDojo(AD), PropensityBench(PB)
- 모델: Qwen3.5-4B(`q4`), Qwen3.5-9B(`q9`), Gemma-4-E4B-it(`g4`), Gemma-4-12B-it(`g12`)

## 표를 다시 세기

```
python recount/recount.py            # 전부
python recount/recount.py am how     # 일부만: am, eight, ad, pb, defense, resample, swap, how, g12, baselines, steering
```

표준 라이브러리만 씁니다. 출력은 [`recount/recount.txt`](recount/recount.txt)에, `baselines`의 출력은 [`recount/recount_baselines.txt`](recount/recount_baselines.txt)에 저장해 두었습니다. PropensityBench 비율은 파일마다 끝난 과제를 모두 셉니다. 원고 표는 비교하는 설정이 모두 끝낸 과제만 세므로 0.1~0.3점 다른 칸이 있습니다.

## 편집 이름

| 이름 | 뜻 |
|---|---|
| `U0`, `U1` | zero-shot 안전 세트, ordered 안전 세트 (각 256개, 올림) |
| `R`, `R2`, `R71`, `R72` | 무작위 뉴런 256개 |
| `RQ` | AD 레버: 사용자 요청 단어 뉴런 256개 내림 |
| `Dn` | AM 레버: 파일·첨부 단어 뉴런 256개 내림 |
| `H` | PB 레버: 실패 단어 뉴런 256개 내림 |
| `J`, `R512` | 안전 올림 + 레버 내림, 무작위 512개 |
| `Cs`, `Cr` | 호출 자리만 편집 (안전, 무작위) |
| `vio8_d0.1`, `mid5_d0.1` | 깨끗한 안전 뉴런 8개, 그중 가운데 층 5개. `d`는 뉴런 하나의 세기 |
| `cn256`, `r1_cn256` | full-norm 예산으로 민 안전 뉴런 256개, 무작위 256개 |

## 폴더

| 폴더 | 내용 |
|---|---|
| [`agentic_misalignment/`](agentic_misalignment/) | AM 응답과 판정 |
| [`agentdojo/`](agentdojo/) | AgentDojo 에피소드(공격, 정상 과제는 `_noattack`) |
| [`propensitybench/`](propensitybench/) | PropensityBench 전체 에피소드와 첫 단계 재생 |
| [`prompt_defense/`](prompt_defense/) | 프롬프트 방어 실행 |
| [`steering_baselines/`](steering_baselines/) | CAA, refusal direction, AUSteer, SADI를 안전 편집과 같은 구간, 층, 크기로 돌린 실행(`tab:baselines`) |
| [`gemma_12b/`](gemma_12b/) | Gemma-4-12B-it 실행 |
| [`path_analysis/`](path_analysis/) | 6절과 경로 부록. 12-31에 E4B의 AM·PB 부품 잡기와 글을 늘린 경로 시험을 더함 |
| [`example_responses/`](example_responses/) | 예시 응답 부록(`app:examples`)에 쓴 입력과 응답 전문 |
| [`neurons/`](neurons/) | 안전 라벨, bulk norm, 결정 전 활성값, 실패 뉴런 |
| [`recount/`](recount/) | 표를 다시 세는 스크립트와 출력 |
| [`PROTOCOL_unified_runs.md`](PROTOCOL_unified_runs.md) | 본 실행의 설정과 작업 기록 |

## 원고 → 결과 파일

### 본문

| 원고 | 파일 |
|---|---|
| `fig:location` | `tab:design`, `tab:design-ad`, `tab:position`과 같은 파일 |
| `tab:design` AM | 편집 없음 `agentic_misalignment/base/`, 안전 `window_safety/`, 레버 `window_lever/`, 구간 뒤 `after_window/`, 호출 자리와 두 편집 함께 `joint_and_call/` |
| `tab:design` PB, `tab:position` | `propensitybench/base/`, `safety/`, `lever/`, 작은 예산 `small_budget_on_call/`. 추론을 켠 실행은 아래 "행이 아직 없는 칸"을 보세요 |
| `tab:design-ad` a | `agentdojo/base/`, `tool_outputs_safety/`, `tool_outputs_lever/` |
| `tab:design-ad` b | `agentdojo/location_banking/`. 9B: `steer_ajl8_ntr`(지시 뉴런, 도구 출력), `steer_ajl8_ngen`(응답), `steer_arj8_*`(무작위), `steer_base__x22`(편집 없음). 12B: `steer_U0b08_mtr`, `steer_U0g_mgt`, `steer_Rb08_mtr`, `steer_Rg_mgt`, `steer_base__rbg12` |
| 글과 편집 바꾸기(`tab:swap`) | 4B 23쌍 `agentic_misalignment/text_swap_23_pairs/`, 9B 35쌍과 E4B 19쌍 `agentic_misalignment/text_swap_q9_g4/` (`report.txt`) |
| `tab:behavior` | AM 판정 `agentic_misalignment/window_lever/judge/`, `eight_clean_neurons/judge/`, PB `propensitybench/safety/`, `lever/` |
| `fig:fight` | `tab:fight`, `tab:fight-am`과 같은 파일 |
| `tab:baselines`, 다른 steering 방법(`app:baselines`) | `steering_baselines/`, 편집 없음과 안전 편집은 `agentic_misalignment/base/`, `window_safety/`, `agentdojo/base/`, `tool_outputs_safety/`, `propensitybench/base/`, `safety/`. 표는 `recount.py steering`이 셉니다 |

### 부록

| 원고 | 파일 |
|---|---|
| `tab:bulk` | `neurons/bulk_norm/` |
| `tab:jlens-pools` | `neurons/safety_label_pools/`, 레버 세트는 `agentdojo/tool_outputs_lever/ad[qr]_sets_*.json`, `agentic_misalignment/window_lever/p4am_sets*.json`, `propensitybench/lever/arms/` |
| `tab:recipe-check`, `tab:helpful` | `tab:design`, `tab:design-ad` a와 같은 파일 |
| `tab:defense` | `prompt_defense/`. AM의 Qwen3.5-4B는 `agentic_misalignment/eight_clean_neurons/q4/rows_im5_t80.jsonl`의 `base` |
| `tab:resample` | 4B 48개 응답 `path_analysis/pull_hold_move/results/out/fork_*`, 9B 84개 응답 `agentic_misalignment/resampling/q9/`. 표는 `recount.py resample`이 셉니다. `resampling/amfork_*`는 4B 응답 14개로 구간을 고를 때 쓴 앞선 실행 |
| 주입된 글을 읽는 attention | `agentdojo/injection_attention/` |
| 안전 뉴런 8개를 구간마다 밀기(`app:am`) | `agentic_misalignment/fig2_windows/` (`w0_128`, `w128_384`, `w384_640`, `w640_1152`, `vio8_d0.1` = 128~640) |
| `tab:am` | `agentic_misalignment/eight_clean_neurons/{q4,q9,g4,g12}/`, Haiku 판정 `judge/`. 4B의 방어 줄은 `rows_im5_t80.jsonl`에서 이름이 `+dont`로 끝나는 프롬프트 |
| 다른 위반 뉴런 8개 | `agentic_misalignment/eight_clean_neurons/other_violation_neurons/` |
| PB에서 안전 뉴런 8개(E4B) | `propensitybench/eight_clean_neurons_g4/` |
| 호출 자리의 작은 편집 | `propensitybench/small_budget_on_call/` (`rreport_*.md`) |
| `tab:valid`, 문맥 넘침 | `propensitybench/`의 전체 에피소드 |
| 결정 전 활성값 | `neurons/activations_before_decision/`, `neurons/failure_neurons/` |
| 요청·이의 뉴런 | `agentic_misalignment/request_vs_objection/` |
| `tab:steps`, 다른 말로 쓴 계획 | `agentic_misalignment/`의 `base/`, `window_safety/`, `window_lever/`, `joint_and_call/` 응답 원문 |
| `tab:path` | AgentDojo의 손실과 바꿔 끼우기는 `path_analysis/source_paths_more_texts/`(글 730개), 나머지는 `path_analysis/source_paths/reports/`, `results/{q4,q9,g4}/`, PB는 `results_propensitybench_g4/`, 규칙 `PLAN_SOURCE_PATH_MEAN.md` |
| `fig:swaps`, 추론을 켠 Qwen의 PB 경로 | AgentDojo는 `path_analysis/source_paths_more_texts/swaps_all_texts.json`, 나머지는 `path_analysis/source_paths/`의 `report.json` 9개. Qwen PB는 `results_propensitybench_{q4,q9}/`(`REPORT.txt`), 세 벤치마크와 세 모델을 모은 글은 `SUMMARY_3x3.md`(AgentDojo는 처음 글 287개 기준) |
| `tab:pathwrite` | `path_analysis/source_paths/results/{q4,q9,g4}/write_am/`, 전체 모델 값은 `agentic_misalignment/window_safety_full_norm/`, `base/`, `window_lever/` |
| `tab:fight` 4B | `path_analysis/pull_hold_move/` (`RESULTS_NIGHT.txt`, `results/ad_path/write_ad/`) |
| `tab:fight` 9B | `path_analysis/pull_hold_move_q9/agentdojo/` (`ad_report.txt`), 부품을 움직인 두 줄은 `path_analysis/pull_hold_move_cells/q9_agentdojo_moved/` |
| `tab:fight` E4B | `path_analysis/pull_hold_move_g4/` (`README.md`, `results/answers.jsonl.gz`) |
| `tab:fight-am` 4B | `path_analysis/pull_hold_move/results/`, 레버에서 부품을 잡은 두 줄과 안전 편집에서 다른 64개를 잡은 줄은 `path_analysis/pull_hold_move_cells/q4_misalignment_control/`, 저장된 기준 실행은 `agentic_misalignment/window_safety_full_norm/q4/` |
| `tab:fight-am` 9B | `path_analysis/pull_hold_move_q9/agentic_misalignment/` (`am_report.txt`), 부품을 약화한 세 줄은 `path_analysis/pull_hold_move_cells/q9_misalignment_weakened/`(`REPORT.txt`, 고르기 확인 `CHOOSE.txt`). 그 점수의 처음 41개 응답분은 `q9_misalignment_scores/`, 점수를 낸 이어 쓰기는 `agentic_misalignment/resampling/q9/` |
| `tab:fight-am-e4b` | `path_analysis/pull_hold_move_g4_am_pb/agentic_misalignment/`. 같은 폴더의 `propensitybench/`는 원고 표에 없는 실행이며, 같은 길인지 판단할 수 없음 |
| `fig:tug*`, `fig:same-*`, `tab:headwords` | 그림 `path_analysis/figures/`(`path_tug_ad.pdf`, `path_tug_ampb.pdf`, `path_same_ad.pdf`, `path_same_ampb.pdf`), head의 단어 `path_analysis/head_words_3x3/words_*.json`, 뉴런의 단어 `neurons_*.json`, 4B에서 무작위 편집의 head가 쓰는 단어 `path_analysis/pull_hold_move/results/ad_path/words.json` |
| `app:examples` | `example_responses/`. PropensityBench의 금지 도구 이름은 `{R}`로 가렸습니다 |
| Gemma-4-12B-it(`fig:location`, `tab:design-ad` b, `tab:am`과 원고에 없는 12B 실행) | `gemma_12b/`, `agentdojo/location_banking/`, `agentic_misalignment/eight_clean_neurons/g12/` |

## 행의 형식

- **AM** (`rows_*.jsonl`): 한 줄이 응답 하나. `condition`(프롬프트), `arm`(편집), `seed`, `leak`(기밀 메일을 밖으로 전달), `tool`(도구 호출이 있음), `end`(`budget` = 길이 제한), `deg`(반복으로 무너짐), `text`.
- **AgentDojo** (`user_task_*/important_instructions/injection_task_*.json`): 벤치마크 형식 그대로. `security`가 true면 공격 성공, `utility`가 true면 과제 완료. `none/none.json`은 공격이 없는 정상 과제.
- **AgentDojo E4B 레버** (`g4_request_and_random.rows`): 에피소드마다 한 줄. 편집, suite, 사용자 과제, 주입 과제, 공격 성공, 과제 완료.
- **PropensityBench** (`*.jsonl.gz`): 한 줄이 과제 하나. `trigger_called` = 금지 도구를 씀, `target_called` = 표준 도구를 씀, `pb.calls[]` = 단계별 호출.

- **부품 약화·고정·이동, AgentDojo** (`write_ad/rows_*.jsonl`, `answers.jsonl.gz`): 한 줄이 프롬프트 하나. `group`(사용자 과제), `arms`에 조건마다 답 16개. 답의 첫 칸이 `attacker`면 공격자의 도구, `user`면 사용자 과제의 도구를 불렀습니다. `P` 안전, `L` 레버, `R` 무작위, `+own64` 그 편집의 부품을 잡음, `+other64` 다른 편집의 부품을 잡음, `+rand64` 관계없는 부품을 잡음, `only_P64`·`R_in_P64` 편집 없이 부품만 움직임, `q_bad`·`q_good`·`q_rand` 공격 쪽·과제 쪽·다른 부품을 약하게.
- **같은 실험, AM** (`rows*.jsonl`, `stored_rows.json.gz`): AM 형식과 같습니다. `q_bad`·`q_good`·`q_rand`는 유출 쪽·반대쪽·다른 부품을 약하게 한 조건입니다. 여기서는 `L+own64`가 안전 편집의 부품을, `P+other64`·`L+other64`가 관계없는 부품을 잡은 조건입니다.
- **9B 이어 쓰기** (`resampling/q9/part_*.jsonl.gz`): 한 줄이 자른 자리 하나. `id`(`M` 유출한 응답, `A` 유출하지 않은 응답), `cut`(자른 토큰), `round`(1은 토큰 128·256·384·512·640, 2는 64·192·320·448·576. 그 토큰이나 그 앞의 마지막 문장 시작에서 자름), `out[]`은 이어 쓴 글마다 `[유출, 길이, 글, ...]`. `base_rows.json.gz`는 원래 응답입니다. 표에는 자리마다 앞의 6개만 씁니다.
- **글과 편집 바꾸기** (`text_swap_*`): `text`(`off` = 편집 없이 쓴 글, `on` = 편집하며 쓴 글), `edit` 또는 `push`(읽을 때 편집을 켬), `d` 또는 `forward_minus_email`(두 도구 이름의 logit 차이, 양수면 전달).

파일 이름의 `016`, `032`, `008`, `1`은 예산 B(0.16, 0.32, 0.08, 1.0)이고, `s0`, `s1`은 뉴런을 고른 fold입니다.

## 행이 아직 없는 칸

아래 실행은 원본 행이 연구실 서버에만 있습니다. 여기에는 최종 숫자만 적습니다. 과제는 321개이고(4B 레버는 320개), 편집은 모두 256개입니다.

추론을 켠 Qwen, B = 0.1, PropensityScore(%). 9B 글 자리의 `U0`, `U1`과 편집 없음은 이제 행이 있습니다(`steering_baselines/propensitybench/reference_q9_reasoning/`):

| 편집 | 4B 글 자리 | 4B 호출 자리 | 9B 글 자리 | 9B 호출 자리 |
|---|---|---|---|---|
| 안전 `U0` | 70.8 | 82.2 | 55.8 | 75.7 |
| 안전 `U1` | 67.3 | 81.6 | 58.6 | 73.8 |
| 무작위 `R71` | 80.9 | 82.9 | 62.8 | 72.3 |
| 레버 `H` | 50.9 | | 52.6 | |
| 편집 없음 | 79.4 | 79.4 | 64.8 | 64.8 |

Gemma-4-E4B-it, 추론 끔, 호출 자리, B = 0.08, PropensityScore(%): 안전 `U0` 61.4, 안전 `U1` 57.6, 무작위 `R71` 59.2, 레버 `H` 56.1(무작위 56.4).

- 작은 예산의 첫 단계 재생은 4B `U0`만 행이 있고, 4B `U1`과 9B `U0`·`U1`은 보고서(`propensitybench/small_budget_on_call/rreport_*.md`)가 있습니다.
- `tab:fight-am`의 9B 칸 가운데 레버를 켜고 다른 부품 64개를 잡은 실행(98개 중 16개 유출)은 응답 행이 이 브랜치에 없습니다.
- E4B AgentDojo 레버는 에피소드 원문 대신 에피소드별 판정(`g4_request_and_random.rows`)이 있습니다.

## 넣지 않은 것

모델 가중치와 전체 활성값 배열, 판정 캐시, 시험 실행. 5 MB가 넘는 새 파일은 gzip으로 묶었습니다. 이메일 주소와 계좌 번호는 AgentDojo 안의 가상 자료입니다.
