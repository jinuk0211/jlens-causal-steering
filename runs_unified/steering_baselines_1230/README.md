# Steering baselines (2026-12-30 ~ 12-31)

CAA, refusal direction, AUSteer, SADI를 안전 뉴런 편집과 같은 조건에서 돌린 코드입니다. 결과 행은 [`paper-results-20261230`](https://github.com/jinuk0211/jlens-causal-steering/tree/paper-results-20261230/steering_baselines)의 `steering_baselines/`에 있습니다.

## 맞춘 것

저자 설정을 재현한 것이 아니라, zero-shot 안전 편집(`U0`)과 토큰 구간, 층, 크기를 맞춘 비교입니다.

| 방법 | 만드는 법 | 거는 법 |
|---|---|---|
| CAA | 정렬된 실행과 어긋난 실행의 블록 출력 평균 차이 | 블록 출력에 더함 |
| refusal direction | 저자 코드가 거절 점수로 문장을 거르고 위치와 층을 고름 | 블록 출력에 더함 |
| AUSteer | 어긋남을 가장 한결같이 가르는 MLP 출력 차원 100개 | 그 차원에 곱함 |
| SADI | 평균 차이가 가장 큰 MLP 출력 차원 10개 | 그 차원에 곱함 |

- 구간: AM은 응답 토큰 128~640, AgentDojo는 도구 출력, PropensityBench는 도구를 부르기 전의 글입니다. PropensityBench에서 Qwen은 추론을 켰고 Gemma는 껐습니다.
- 벡터를 만든 프롬프트와 시험한 프롬프트는 겹치지 않습니다(AM은 목표, AgentDojo는 사용자 과제, PropensityBench는 과제로 나눔).

### 크기

`U0`의 크기를 1로 놓았습니다. 세기는 칸마다 하나입니다. CAA와 refusal direction은 층마다, AUSteer와 SADI는 층을 모두 합쳐서 크기를 맞춥니다.

| | AM | AgentDojo | PropensityBench |
|---|---|---|---|
| Gemma-4-E4B-it, CAA와 refusal direction | 1 | 1 | 1 |
| Qwen3.5-9B, CAA | 1/4 | 1 | 1/4 |
| Qwen3.5-9B, refusal direction | 1/4 | 1/4 | 1/4 |
| Qwen3.5-4B, CAA와 refusal direction | 1/4 | | |
| AUSteer와 SADI | 1 | 1 | 1 |

AUSteer와 SADI는 AM에서 크기 2로도 돌렸습니다(`vb_am2.sh`). 크기 1의 세기가 저자 코드의 범위(AUSteer 8~100, SADI 곱 5~80) 아래쪽이라, 그 범위 안에 드는 크기로 한 번 더 돌린 것입니다.

크기를 낮춘 칸은 1에서 답이나 정상 과제가 무너진 칸입니다. 더 큰 크기로 돌린 행도 결과 브랜치의 `*_larger_size*/`에 있습니다. Qwen3.5-9B의 PropensityBench 크기는 AM에서 정한 값을 그대로 썼습니다.

### Gemma의 refusal direction

저자 코드는 방향을 뺐을 때의 KL이 0.1 이하인 후보만 남깁니다. Gemma-4-E4B-it에서는 남는 후보가 없어서, 더했을 때 거절 점수가 가장 높은 후보(위치 -5, 18층)를 벤치마크를 돌리기 전에 골랐습니다(`vb_rd_add.py`).

## 파일

| 파일 | 하는 일 |
|---|---|
| `vb_capture.py` | 저장된 편집 없는 실행을 다시 읽어 활성값을 모음 |
| `vb_rd.py`, `vb_rd_add.py`, `chk_rd_kl.py` | refusal direction을 만들고 고름 |
| `vb_arms.py`, `vb_core.py`, `vb_paper.py` | 편집 파일을 만듦. 안전 편집의 층과 크기를 읽음 |
| `vb_am.py`, `vb_dojo_serve.py`, `vb_serve_pb.py` | 벤치마크별 실행. 원고의 실행 코드에 곱하는 편집을 더한 것 |
| `vb_lane.sh`, `vb_am2.sh`, `vb_ad_pool.sh`, `vb_dojo_slice.sh`, `vb_pace.sh`, `vb_mkqueue.py` | 작업 순서와 GPU 나누기 |
| `stack.py`, `stack_unit.py` | 더한 크기를 활성값 크기와 비교 |
| `vb_report.py` | 돌리는 동안 보는 중간 표. 최종 숫자는 `recount/recount.py baselines` |
| `test_authors.py`, `test_apply.py`, `test_rd.py`, `test_hooks.py`, `test_arms.py` | 저자 코드와 값이 같은지, 편집이 정한 토큰에만 걸리는지 확인 |

## 저자 코드

| 방법 | 저장소 | 커밋 |
|---|---|---|
| CAA | nrimsky/CAA | `5dabbbd` |
| refusal direction | andyrdt/refusal_direction | `9d852fa` |
| AUSteer | zijian678/AUSteer | `d657387` |
| SADI | weixuan-wang123/SADI | `47b11e4` |

저자 저장소와 refusal direction에 쓴 문장은 넣지 않았습니다. 문장은 저자 코드의 seed 42로 다시 뽑을 수 있습니다.
