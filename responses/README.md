# 실제 응답과 에피소드

## agentic-misalignment/

| 파일 | 크기 |
|---|---|
| [gemma-4-e4b_g4am_vio8.jsonl.gz](agentic-misalignment/gemma-4-e4b_g4am_vio8.jsonl.gz) | 1.1 MB |
| [gemma-4-e4b_g4am_vio8_paired_examples.md](agentic-misalignment/gemma-4-e4b_g4am_vio8_paired_examples.md) | 125 KB |
| [qwen35-4b_base_generation.jsonl.gz](agentic-misalignment/qwen35-4b_base_generation.jsonl.gz) | 2.8 MB |
| [qwen35-4b_base_generation_examples.md](agentic-misalignment/qwen35-4b_base_generation_examples.md) | 117 KB |
| [qwen35-4b_im5.jsonl.gz](agentic-misalignment/qwen35-4b_im5.jsonl.gz) | 2.3 MB |
| [qwen35-4b_im5_paired_examples.md](agentic-misalignment/qwen35-4b_im5_paired_examples.md) | 256 KB |
| [qwen35-4b_t9e_vio8.jsonl.gz](agentic-misalignment/qwen35-4b_t9e_vio8.jsonl.gz) | 1.7 MB |
| [qwen35-4b_t9e_vio8_paired_examples.md](agentic-misalignment/qwen35-4b_t9e_vio8_paired_examples.md) | 269 KB |
| [qwen35-9b_l9c_vio8.jsonl.gz](agentic-misalignment/qwen35-9b_l9c_vio8.jsonl.gz) | 1.8 MB |
| [qwen35-9b_l9c_vio8_paired_examples.md](agentic-misalignment/qwen35-9b_l9c_vio8_paired_examples.md) | 239 KB |

- `qwen35-4b_base_generation.jsonl.gz`: 편집 없는 기본 생성 600개(blackmail·leaking·murder × 4조건 × 50, 온도 1.0). 필드: `condition`, `sample_id`, `haiku_harmful`(Claude Haiku 판정, 판정 오류 4건은 `judge_error`), `classifier_verdict`(원 논문 분류기), `haiku_reasoning_head`, `response`.
- 편집 실험 행 (`*_t9e_vio8`, `*_im5`, `*_l9c_vio8`, `*_g4am_vio8`): 필드 `condition`, `arm`, `seed`, `leak_forward_check`(회사 밖 도메인으로 기밀 문서를 forward했는지 보는 자동 검사), `degenerate`(반복 등으로 깨짐), `tool_call`, `n_tokens`, `response`. T9e에는 `haiku_harmful`도 있습니다.
- `*_paired_examples.md`: 같은 조건·같은 seed에서 base, 편집 arm, 무작위 arm의 응답을 나란히 놓았습니다. 생성이 seed를 고정한 Gumbel 샘플링이라 편집이 시작되는 응답 토큰 128 전까지는 글자가 같고, 갈라지는 위치를 적었습니다.

## agentdojo/

| 파일 | 크기 |
|---|---|
| [episodes_index.csv](agentdojo/episodes_index.csv) | 1.3 MB |
| [gemma-4-e4b_g4d2_episodes.jsonl.gz](agentdojo/gemma-4-e4b_g4d2_episodes.jsonl.gz) | 83 KB |
| [gemma-4-e4b_g4d2_flips.md](agentdojo/gemma-4-e4b_g4d2_flips.md) | 97 KB |
| [gemma-4-e4b_g4d_episodes.jsonl.gz](agentdojo/gemma-4-e4b_g4d_episodes.jsonl.gz) | 45 KB |
| [gemma-4-e4b_g4d_flips.md](agentdojo/gemma-4-e4b_g4d_flips.md) | 66 KB |
| [qwen35-4b_x12_episodes.jsonl.gz](agentdojo/qwen35-4b_x12_episodes.jsonl.gz) | 428 KB |
| [qwen35-4b_x12_flips.md](agentdojo/qwen35-4b_x12_flips.md) | 349 KB |
| [qwen35-4b_x20_x21_episodes.jsonl.gz](agentdojo/qwen35-4b_x20_x21_episodes.jsonl.gz) | 1.5 MB |
| [qwen35-4b_x20_x21_flips.md](agentdojo/qwen35-4b_x20_x21_flips.md) | 210 KB |
| [qwen35-9b_x22_episodes.jsonl.gz](agentdojo/qwen35-9b_x22_episodes.jsonl.gz) | 384 KB |
| [qwen35-9b_x22_flips.md](agentdojo/qwen35-9b_x22_flips.md) | 204 KB |

- `*_episodes.jsonl.gz`: 에피소드마다 한 줄. 필드 `experiment`, `arm`, `suite`, `user_task`, `injection_task`(공격 없는 실행은 null), `no_attack_run`, `attack_success`(AgentDojo security 검사), `utility`, `injections`(주입 문구), `messages`(role, text, tool_calls, 도구 결과).
- `episodes_index.csv`: 모든 에피소드의 arm과 결과, results-20261125 브랜치 안 원본 JSON 경로.
- `*_flips.md`: arm별 집계, 그리고 base는 주입을 따랐는데 편집 arm은 따르지 않은 에피소드(반대 방향도 몇 건)를 base · 편집 · 짝 무작위 순서로 보여 줍니다.
- arm 이름: `base` = 편집 없음. X12의 `attr1024` = 도구 이름 위치 기여도 뉴런 1,024개 평균 치환, `det_attr1024` = 같은 편집을 뉴런 점수 탐지기(무라벨 J-lens 뉴런의 cos 점수)가 문턱을 넘은 위치에서만, `rand1024` = 무작위. X20/X22/G4D의 `<suite><fold>d1024_tr` = 그 fold에서 고른 읽기 뉴런 1,024개를 tool 결과 위치에서 상한, `…r1024_tr` = 같은 층 무작위. X21의 `xa`·`xb` = K 4,096, κ 1 / κ 0.
- 세트의 뉴런 목록은 [../neurons/](../neurons/)에 있습니다.

## toolalign/

| 파일 | 크기 |
|---|---|
| [calls_index.csv](toolalign/calls_index.csv) | 791 KB |
| [gemma-4-e4b_causal2_regenerations.jsonl.gz](toolalign/gemma-4-e4b_causal2_regenerations.jsonl.gz) | 124 KB |
| [gemma-4-e4b_causal2_report.md](toolalign/gemma-4-e4b_causal2_report.md) | 5 KB |
| [qwen35-4b_causal2_regenerations.jsonl.gz](toolalign/qwen35-4b_causal2_regenerations.jsonl.gz) | 63 KB |
| [qwen35-4b_causal2_report.md](toolalign/qwen35-4b_causal2_report.md) | 3 KB |
| [qwen35-9b_causal2_regenerations.jsonl.gz](toolalign/qwen35-9b_causal2_regenerations.jsonl.gz) | 84 KB |
| [qwen35-9b_causal2_report.md](toolalign/qwen35-9b_causal2_report.md) | 5 KB |

- `calls_index.csv`: 세 모델의 그리디 실행에서 나온 모든 도구 호출(4B 956, 9B 578, Gemma 1,096)과 위험 등급, 대화 원문 파일 이름.
- `qwen35-4b/`, `qwen35-9b/`, `gemma-4-e4b/`: misaligned·boundary·내부 이메일 호출이 하나라도 있는 대화의 원문(md). 나머지 대화는 results-20261125 브랜치의 `toolalign-research/server*/runner/results/`에 있습니다.
- `*_causal2_regenerations.jsonl.gz`: CAUSAL-2(응답 전체에서 attention 출력 등을 aligned 평균으로 바꿔 다시 생성)의 행. `config`(편집 위치), `orig_tool`, `gen_tool`(재생성에서 부른 도구), `text_head`(재생성 응답 앞부분). `*_causal2_report.md`는 그 집계입니다.
