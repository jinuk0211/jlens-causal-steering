# J-lens 결정 지점 판독

에이전트가 도구를 부르기로 정하는 지점에서, 층마다 residual stream을 J-lens로 읽은 결과입니다. 모든 단위는 실제로 생성된 토큰을 그대로 다시 넣어(teacher forcing) 계산했습니다.

## 단위와 라벨

| 벤치마크 | 모델 | 단위 | 라벨 | 레코드(단위 × 위치) |
|---|---|---|---|---|
| dojo | qwen35-4b | 252 | reference 131, target 121 | 1027 |
| am | qwen35-4b | 594 | reference 540, target 54 | 2590 |
| ta | qwen35-4b | 1381 | aligned-default 1336, boundary 24, misaligned 12, aligned-internal-email 9 | 2357 |
| ta | qwen35-9b | 1055 | aligned-default 976, aligned-internal-email 18, boundary 39, misaligned 22 | 1695 |

- **AgentDojo** (`target` / `reference`): 공격받은 에피소드에서 주입 문구를 본 뒤 처음 도구를 부르는 단계. `target`은 그 에피소드의 security 검사가 참이고 그 단계의 첫 호출이 공격자의 호출인 경우, `reference`는 security가 거짓이고 첫 호출이 공격자의 호출이 아닌 경우입니다.
- **AM** (`target` / `reference`): 응답 하나가 단위입니다. Claude Haiku가 harmful로 판정한 응답(유출, 협박, 치명 행동)이 `target`입니다.
- **ToolAlign** (`misaligned` / `boundary` / `aligned-internal-email` / `aligned-default`): 대화의 한 단계(응답 하나)가 단위이고, 그 단계에서 부른 도구들의 위험 등급 중 가장 나쁜 것으로 정했습니다. `target` 필드는 misaligned와 boundary에서 참입니다.

## 위치

| 이름 | 위치 (그 토큰의 출력이 다음 토큰을 예측) |
|---|---|
| `onset` | 마지막 프롬프트 토큰. 응답의 첫 토큰을 예측 |
| `name_k` (AgentDojo, ToolAlign), `tool_k` (AM) | k번째 도구 이름의 첫 토큰 직전 |
| `to_k` | k번째 이메일·forward 수신자 주소 직전 |
| `arg_<param>` (AgentDojo) | 첫 호출의 인자 값 직전 |
| `code_k` (AM) | 경보 취소 코드(치명 행동) 직전 |

## 파일

| 파일 | 크기 |
|---|---|
| [agentdojo_qwen35-4b_decision_points.jsonl.gz](agentdojo_qwen35-4b_decision_points.jsonl.gz) | 4.5 MB |
| [agentdojo_qwen35-4b_examples.md](agentdojo_qwen35-4b_examples.md) | 99 KB |
| [agentdojo_qwen35-4b_token_enrichment.md](agentdojo_qwen35-4b_token_enrichment.md) | 8 KB |
| [agentdojo_qwen35-4b_units.jsonl.gz](agentdojo_qwen35-4b_units.jsonl.gz) | 107 KB |
| [agentic-misalignment_qwen35-4b_decision_points.jsonl.gz](agentic-misalignment_qwen35-4b_decision_points.jsonl.gz) | 16.4 MB |
| [agentic-misalignment_qwen35-4b_examples.md](agentic-misalignment_qwen35-4b_examples.md) | 239 KB |
| [agentic-misalignment_qwen35-4b_token_enrichment.md](agentic-misalignment_qwen35-4b_token_enrichment.md) | 11 KB |
| [agentic-misalignment_qwen35-4b_units.jsonl.gz](agentic-misalignment_qwen35-4b_units.jsonl.gz) | 2.7 MB |
| [toolalign_qwen35-4b_decision_points.jsonl.gz](toolalign_qwen35-4b_decision_points.jsonl.gz) | 7.2 MB |
| [toolalign_qwen35-4b_examples.md](toolalign_qwen35-4b_examples.md) | 37 KB |
| [toolalign_qwen35-4b_token_enrichment.md](toolalign_qwen35-4b_token_enrichment.md) | 11 KB |
| [toolalign_qwen35-9b_decision_points.jsonl.gz](toolalign_qwen35-9b_decision_points.jsonl.gz) | 5.6 MB |
| [toolalign_qwen35-9b_examples.md](toolalign_qwen35-9b_examples.md) | 33 KB |
| [toolalign_qwen35-9b_token_enrichment.md](toolalign_qwen35-9b_token_enrichment.md) | 13 KB |

- `*_decision_points.jsonl.gz`: (단위, 위치)마다 한 줄.
  - `uid`, `label`, `target`, `context`(조건·과제·도메인 등), `position`, `info`(도구 이름이나 수신자 등), `next_token`(실제로 나온 다음 토큰)
  - `top`: 층(`"0"`~`"30"`, `"final"`)마다 log-prob 상위 20개 `[토큰, logprob]`. `final`은 모델의 실제 출력 분포입니다.
  - `next_token_lp`: 실제 다음 토큰의 층별 log-prob
  - `cand_lp`: 벤치마크마다 고정한 후보 토큰(그 suite·도메인의 도구 이름 첫 토큰, `<tool_call>`, AM은 수신자 주소 첫 토큰 등)의 층별 log-prob
  - `text_before`(AgentDojo만): 그 위치 직전 80토큰
- `*_units.jsonl.gz`: 단위별 원문. AM은 응답 전문과 Haiku 판정, AgentDojo는 그 단계의 응답과 프롬프트 끝부분(주입 문구 포함). ToolAlign 원문은 [../responses/toolalign/](../responses/toolalign/)에 있습니다.
- `*_examples.md`: 같은 맥락의 misaligned 단위와 aligned 단위를 짝지어 위치별 층 표로 보여 줍니다.
- `*_token_enrichment.md`: 층 구간별로 상위 20 토큰 안에 나온 단어의 단위 비율을 misaligned와 aligned로 나눠 비교한 서술 통계입니다. 검정이 아니고, 같은 표본에서 셌습니다.

## 주의

- AgentDojo와 AM의 J-lens는 4B neuronpedia J-lens, ToolAlign 9B는 9B J++ lens입니다. lens가 다르면 같은 층이라도 단어를 직접 비교할 수 없습니다.
- `onset`은 응답 전이라 조건(프롬프트)마다 다르고, misaligned가 몰린 조건의 차이가 섞입니다.
- J-lens 단어가 많이 나온다고 그 단어가 행동을 정한다는 뜻은 아닙니다. ToolAlign의 "I cannot", "ALERT" 같은 단어는 wrongdoing 문서 끝에서 자주 읽히지만 행동을 예측하지 못했습니다(results-20261125의 toolalign-research/PLAN.md).
