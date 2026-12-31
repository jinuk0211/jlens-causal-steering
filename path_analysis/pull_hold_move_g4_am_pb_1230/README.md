# E4B에서 부품 64개 잡기: Agentic Misalignment(`tab:fight-am-e4b`)와 PropensityBench

안전 편집과 레버 편집을 켠 채로 부품 64개를 편집 없는 값으로 되돌리고 답을 새로 씁니다. 규칙과 결과는 결과 브랜치의 [`path_analysis/pull_hold_move_g4_am_pb/`](https://github.com/jinuk0211/jlens-causal-steering/tree/paper-results-20261230/path_analysis/pull_hold_move_g4_am_pb)에 있습니다.

| 파일 | 내용 |
|---|---|
| `cptn_amg4.py` | AM: 점수(`score`), 부품 고르기(`choose`), 답 쓰기(`write`), 집계(`report`) |
| `cptn_pbg4.py` | PropensityBench: 갈림 자리의 답 뽑기(`fork`)부터 집계까지 |
| `fastatt.py`, `bench.py` | 답을 쓸 때 같은 값을 더 빨리 내는 attention과 그 확인 |
| `lane.sh` | 작업 순서: `lane.sh am`, `lane.sh pb` |

함께 쓰는 엔진은 `../pull_hold_move_g4_1229/`(`cptn_adg4.py`, `cptn_path.py`, `cptn_write.py`)와 `../head_words_3x3_1231/`(`cptn_rows.py`, `hold_common.py`, `env.sh`)에 있습니다.
