# head가 쓰는 단어, 세 모델 x 세 벤치마크 (`fig:tug*`, `fig:same-*`, `tab:headwords`)

`words_q4.json`, `words_q9.json`, `words_g4.json`: 모델마다 한 파일. 코드는 코드 브랜치의 `path_analysis/head_words_3x3_1231/`에 있습니다.

| 첫 단계 이름 | 뜻 |
|---|---|
| `ad` | AgentDojo |
| `am`, `ampull` | Agentic Misalignment의 편집, 편집 없이 당기는 쪽 |
| `pb` | PropensityBench |

| 둘째 단계 이름 | 뜻 |
|---|---|
| `P64`, `L64` | 안전 편집, 레버 편집을 나르는 부품 64개 |
| `bad64`, `good64` | 편집 없이 나쁜 행동 쪽, 좋은 행동 쪽으로 당기는 부품 64개 |

- `heads[]`: `part`(층과 head), `score`(점수), `up`(올리는 단어), `down`(내리는 단어). 안전 편집은 `up`, 레버 편집은 `down`을 봅니다.
- `neuron_list`: 64개 가운데 뉴런.
- `items`, `groups`: 읽은 자리 수, 묶음(과제, 시나리오, 글) 수.
- `stored`: true면 앞선 실험의 목록, false면 이 표본에서 고른 목록.
- `halves`, `cor`: 표본을 반으로 나눠 따로 고른 두 목록이 겹치는 수, 두 점수의 상관. 새로 고른 `bad64`, `good64`는 어느 한쪽이 10 이상 겹치고 상관이 0.1을 넘을 때만 그림과 표에 넣었습니다.
- `headwords.txt`: `tab:headwords`의 행.

`neurons_q4.json`, `neurons_q9.json`, `neurons_g4.json`: 위 목록에 든 뉴런의 점수(`score`)와 판독 양끝의 단어 10개(`pos`, `neg`). 그림에는 한쪽 끝의 단어 10개 가운데 4개 이상이 한 단어의 변형인 뉴런만, 한쪽에 두 개까지 센 순서로 넣었습니다. 뉴런이 평균보다 더 켜졌는지 덜 켜졌는지는 저장하지 않아서 단어에 부호가 없습니다.
