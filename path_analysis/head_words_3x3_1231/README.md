# head가 쓰는 단어, 세 모델 x 세 벤치마크 (`fig:tug*`, `fig:same-*`, `tab:headwords`)

편집이 없을 때 양쪽으로 당기는 head와, 안전 편집과 레버 편집을 함께 나르는 head가 어떤 단어를 올리고 내리는지 읽습니다. 행동 비율은 여기서 새로 재지 않습니다. 결과는 결과 브랜치의 `path_analysis/head_words_3x3/`에 있습니다.

## 파일

| 파일 | 내용 |
|---|---|
| `lens33.py` | 점수와 방향을 재고(`ad`, `am`, `ampull`, `pb`, `pbmore`, `pbkl`) 단어로 읽기(`words`). 모델은 `--model=q4`, `q9`, `g4`. `selftest`는 작은 무작위 모델로 하는 점검 |
| `lens33_fork.py` | 갈림 자리의 답을 새로 뽑기: PropensityBench `pb`, E4B의 AM `amrows`와 `am` |
| `pb_items.py`, `pb_more_items.py` | PropensityBench 자리: 표준 도구가 한 번 실패한 뒤, 2~4번 실패한 뒤 |
| `cptn_rows.py`, `hold_common.py`, `cptn_amg4.py`, `cptn_pbg4.py`, `cptn_am9_more.py` | 위 파일이 불러 쓰는 엔진 가운데 다른 폴더에 없는 판 |
| `neurons.py` | 부품 64개에 든 뉴런의 점수와 판독 단어를 모음: `python neurons.py q9 ROOT OUT.json`. ROOT는 `lens33.py`의 출력 폴더(`res/`, `sets/`) |
| `env.sh`, `setup.sh`, `lane.sh`, `queue.txt` | 실행 환경, 입력 연결, 작업 순서 |
| `figures/groups.js` | 단어 묶음(판독을 보고 손으로 고름, 세 모델에 같은 묶음), 그림에 적은 비율 |
| `figures/fig33.js`, `lib.js` | 그림 그리기: `node fig33.js ad`, `node fig33.js am pb` |
| `figures/clear.js` | 그림에 넣을 뉴런 고르기: 판독 한쪽 끝의 단어 10개 가운데 4개 이상이 한 단어의 변형 |
| `figures/table.js` | `tab:headwords`의 행 |

나머지 `cptn_*.py`, `ad_fork.py`, `gemma_calls.py`는 `pull_hold_move_1224/`, `pull_hold_move_cells_1230/`, `pull_hold_move_g4_1229/`, `source_paths_1226/`, `source_paths_pb_1227/`에 있는 것과 같습니다.

## 재는 방법

- head의 방향은 출력의 변화입니다. 편집은 편집 없는 실행과의 차이, 당기는 힘은 평균과의 차이입니다. 토큰마다 |기울기 x 변화|로 무게를 줍니다.
- 그림과 표를 다시 만들 때는 결과 브랜치의 `words_*.json`과 `neurons_*.json`을 이 폴더의 `results/`에 둡니다.
- `neurons.py`가 읽는 뉴런 판독 사전과 토크나이저는 `inputs/`에 둡니다(`dict_q9.npz`, `dict_g4.npz`, `qwen35-4b_jlens_neurons.tsv.gz`, `q9_tokenizer.json`, `g4_tokenizer.json`). 4B 사전은 [`qualitative-20261201`](https://github.com/jinuk0211/jlens-causal-steering/tree/qualitative-20261201/neurons/dictionary) 브랜치에 있습니다.
- 단어는 그 모델의 Jacobian lens로 읽습니다. Gemma는 attention 뒤 norm의 무게를 곱해서 읽습니다.
- 부품 64개는 앞선 실험의 목록이 있으면 그것을 쓰고, 없으면 읽은 표본에서 고릅니다.
- 새로 고른 당기는 쪽 목록은 표본을 반으로 나눠 고른 두 목록이 한쪽이라도 10개 이상 겹치고 점수의 상관이 0.1을 넘을 때만 그림에 넣습니다.
- 한쪽에서 앞의 단어 10개만 셉니다.
