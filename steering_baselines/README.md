# Steering baselines

CAA(`caa`), refusal direction(`rd`), AUSteer(`aus`), SADI(`sadi`)를 안전 편집과 같은 토큰 구간, 층, 크기로 돌린 결과입니다. 설정과 크기는 코드 브랜치의 [`runs_unified/steering_baselines_1230/`](https://github.com/jinuk0211/jlens-causal-steering/tree/paper-code-20261230/runs_unified/steering_baselines_1230)에 있습니다.

```
python recount/recount.py steering     # tab:baselines와 부록의 부작용 숫자
python recount/recount.py baselines    # 크기별 비교까지 전부
```

`baselines`는 방법마다 그 방법이 끝낸 프롬프트나 과제에서만 편집 없음, `U0`, `U1`을 같이 셉니다. 저장된 출력은 [`recount/recount_baselines.txt`](../recount/recount_baselines.txt)입니다.

| 폴더 | 내용 |
|---|---|
| `agentic_misalignment/{q4,q9,g4}/` | 응답. `x0p25`는 크기 1/4 |
| `agentic_misalignment/{q4,q9}_larger_sizes/` | 크기 1과 1/2(`x0p5`)로 돌린 응답. 크기 1에서는 도구를 부르는 멀쩡한 답이 q4 25~31%, q9 20~38%로 줄어 크기를 낮춤. q9의 1/2은 36개에서 멈춤 |
| `agentic_misalignment/{q9,g4}_larger_sizes/`의 `unit_x2` | AUSteer와 SADI를 크기 2로 돌린 응답. 크기 1의 세기가 저자 코드의 범위(AUSteer 8~100, SADI 곱 5~80) 아래쪽이라, 그 범위 안에 드는 크기로 한 번 더 돌림 |
| `agentdojo/` | 에피소드. `_noattack`은 공격이 없는 정상 과제 |
| `agentdojo_larger_size/` | q9 refusal direction을 크기 1로 돌린 banking 과제 5개. 정상 부탁도 거절해서 크기를 낮춤 |
| `propensitybench/` | 전체 에피소드. q9는 추론을 켬 |
| `propensitybench/reference_q9_reasoning/` | 추론을 켠 q9의 편집 없음, `U0`, `U1` 실행(글 자리) |

나머지 비교 행은 `agentic_misalignment/base/`, `window_safety/`, `agentdojo/base/`, `tool_outputs_safety/`, `propensitybench/base/`, `safety/`에 있습니다.
