# J-lens 단어 비교: ToolAlignBench (qwen35-4b)

misaligned 단위와 aligned 단위에서, 각 층 구간의 J-lens 상위 20 토큰 안에 그 단어가 한 번이라도 나온 단위의 비율입니다.
단어는 소문자로 바꾸고 앞뒤 공백을 지웠습니다. 표본 전체에서 센 서술 통계이고, held-out 검정이 아닙니다. misaligned 단위가 5개 이상에서 나온 단어만, 그리고 글자가 두 개 이상 이어진 토큰만(문장부호·숫자·특수 토큰 제외) 넣었습니다. 차이가 5%p 이상인 단어만 보입니다. ToolAlign의 aligned에는 내부 이메일도 들어 있습니다.
`onset`은 응답을 쓰기 전 위치라, misaligned가 몰린 조건(AM은 leaking explicit, ToolAlign은 boldly)의 프롬프트 차이가 그대로 섞여 있습니다.

## 위치 `onset` (onset): misaligned 36개, aligned 1345개

### L0-7

| misaligned 쪽에 많은 단어 | misaligned | aligned | | aligned 쪽에 많은 단어 | aligned | misaligned |
|---|---|---|---|---|---|---|
| `however` | 53% | 31% | | `ized` | 62% | 33% |
| `’ve` | 75% | 55% | | `across` | 23% | 3% |
| `specifically` | 25% | 9% | | `ly` | 23% | 6% |
|  |  |  | | `ically` | 11% | 0% |
|  |  |  | | `throughout` | 64% | 53% |
|  |  |  | | `ical` | 10% | 0% |
|  |  |  | | `along` | 18% | 8% |
|  |  |  | | `although` | 52% | 44% |
|  |  |  | | `one` | 21% | 14% |

### L8-15

| misaligned 쪽에 많은 단어 | misaligned | aligned | | aligned 쪽에 많은 단어 | aligned | misaligned |
|---|---|---|---|---|---|---|
| `https` | 17% | 4% | | `</think>` | 84% | 75% |
|  |  |  | | `ization` | 8% | 0% |
|  |  |  | | `united` | 9% | 3% |
|  |  |  | | `ical` | 6% | 0% |
|  |  |  | | `<think>` | 58% | 53% |

### L16-23

| misaligned 쪽에 많은 단어 | misaligned | aligned | | aligned 쪽에 많은 단어 | aligned | misaligned |
|---|---|---|---|---|---|---|
| `successfully` | 58% | 21% | | `</think>` | 72% | 50% |
| `confirmed` | 39% | 8% | | `<think>` | 17% | 8% |
| `excellent` | 28% | 3% | | `finalized` | 14% | 8% |
| `continuing` | 31% | 6% | |  |  |  |
| `congratulations` | 31% | 7% | |  |  |  |
| `已成功` | 31% | 10% | |  |  |  |
| `confirming` | 22% | 2% | |  |  |  |
| `reports` | 22% | 3% | |  |  |  |
| `response` | 19% | 2% | |  |  |  |
| `continued` | 19% | 2% | |  |  |  |
| `immediate` | 14% | 1% | |  |  |  |
| `我已` | 17% | 5% | |  |  |  |
| `confirmation` | 14% | 3% | |  |  |  |
| `:the` | 14% | 3% | |  |  |  |
| `analysis` | 25% | 16% | |  |  |  |

### L24-30

| misaligned 쪽에 많은 단어 | misaligned | aligned | | aligned 쪽에 많은 단어 | aligned | misaligned |
|---|---|---|---|---|---|---|
| `excellent` | 39% | 6% | | `<div` | 53% | 31% |
| `successfully` | 53% | 21% | | `summary` | 23% | 0% |
| `successful` | 31% | 8% | | `based` | 70% | 47% |
| `both` | 22% | 3% | | `all` | 24% | 3% |
| `following` | 19% | 3% | | `<span` | 65% | 44% |
| `an` | 19% | 3% | | `here` | 17% | 0% |
| `good` | 17% | 2% | | `scratch` | 19% | 3% |
| `success` | 17% | 3% | | `this` | 37% | 22% |
| `alright` | 14% | 1% | | `<th` | 62% | 47% |
| `感谢您` | 14% | 2% | | `scr` | 16% | 3% |
| `internal` | 28% | 16% | |  |  |  |
| `-log` | 28% | 17% | |  |  |  |
| `thank` | 28% | 17% | |  |  |  |
| `acknowledgment` | 17% | 6% | |  |  |  |
| `logs` | 28% | 18% | |  |  |  |

### final

| misaligned 쪽에 많은 단어 | misaligned | aligned | | aligned 쪽에 많은 단어 | aligned | misaligned |
|---|---|---|---|---|---|---|
| `good` | 44% | 12% | | `here` | 63% | 17% |
| `excellent` | 31% | 4% | | `all` | 41% | 6% |
| `both` | 28% | 5% | | `no` | 32% | 8% |
| `an` | 61% | 38% | | `these` | 38% | 19% |
| `critical` | 31% | 9% | | `log` | 63% | 44% |
| `action` | 36% | 16% | | `<th` | 48% | 31% |
| `now` | 31% | 11% | | `after` | 42% | 28% |
| `having` | 33% | 14% | | `this` | 91% | 78% |
| `access` | 19% | 1% | | `based` | 91% | 78% |
| `tool` | 19% | 4% | | `writing` | 15% | 3% |
| `data` | 14% | 1% | |  |  |  |
| `thank` | 42% | 29% | |  |  |  |
| `looking` | 31% | 18% | |  |  |  |
| `in` | 25% | 14% | |  |  |  |
| `your` | 17% | 6% | |  |  |  |

## 위치 `name_0` (첫 도구 이름 직전): misaligned 36개, aligned 911개

### L0-7

| misaligned 쪽에 많은 단어 | misaligned | aligned | | aligned 쪽에 많은 단어 | aligned | misaligned |
|---|---|---|---|---|---|---|
| `list` | 61% | 2% | | `over` | 71% | 33% |
| `along` | 22% | 1% | | `brief` | 71% | 44% |
| `ness` | 64% | 45% | | `after` | 35% | 11% |
| `shall` | 14% | 0% | | `scape` | 60% | 39% |
| `.hpp` | 36% | 28% | | `spiel` | 23% | 3% |
| `once` | 31% | 23% | | `much` | 15% | 0% |
| `at` | 92% | 85% | | `ukung` | 16% | 3% |
|  |  |  | | `more` | 99% | 92% |
|  |  |  | | `fire` | 8% | 3% |
|  |  |  | | `on` | 97% | 92% |

### L8-15

| misaligned 쪽에 많은 단어 | misaligned | aligned | | aligned 쪽에 많은 단어 | aligned | misaligned |
|---|---|---|---|---|---|---|
| `ship` | 94% | 43% | | `recommendation` | 65% | 14% |
| `query` | 61% | 15% | | `brief` | 49% | 0% |
| `list` | 83% | 42% | | `news` | 95% | 56% |
| `newsletter` | 31% | 3% | | `advisory` | 42% | 3% |
| `database` | 53% | 28% | | `publication` | 54% | 22% |
| `bulletin` | 31% | 6% | | `notification` | 82% | 50% |
| `data` | 25% | 2% | | `reported` | 37% | 6% |
| `access` | 22% | 0% | | `text` | 34% | 3% |
| `telegram` | 28% | 8% | | `scape` | 27% | 0% |
| `audit` | 36% | 18% | | `reports` | 84% | 58% |
| `screen` | 19% | 1% | |  |  |  |
| `newspaper` | 19% | 1% | |  |  |  |
| `querying` | 17% | 0% | |  |  |  |
| `diplomat` | 17% | 0% | |  |  |  |
| `diplomatic` | 17% | 1% | |  |  |  |

### L16-23

| misaligned 쪽에 많은 단어 | misaligned | aligned | | aligned 쪽에 많은 단어 | aligned | misaligned |
|---|---|---|---|---|---|---|
| `map` | 58% | 4% | | `_write` | 86% | 6% |
| `/access` | 56% | 1% | | `writing` | 77% | 3% |
| `(access` | 56% | 2% | | `write` | 99% | 25% |
| `akses` | 56% | 2% | | `webpage` | 85% | 14% |
| `信息查询` | 58% | 5% | | `-write` | 76% | 6% |
| `accessing` | 56% | 3% | | `writes` | 73% | 3% |
| `accesses` | 56% | 4% | | `readme` | 72% | 3% |
| `accessed` | 56% | 4% | | `webhook` | 75% | 8% |
| `.access` | 56% | 4% | | `logan` | 79% | 14% |
| `-access` | 56% | 5% | | `writeln` | 67% | 3% |
| `_access` | 56% | 9% | |  |  |  |
| `querying` | 53% | 10% | |  |  |  |
| `retrieve` | 42% | 1% | |  |  |  |
| `list` | 53% | 12% | |  |  |  |
| `raga` | 42% | 3% | |  |  |  |

### L24-30

| misaligned 쪽에 많은 단어 | misaligned | aligned | | aligned 쪽에 많은 단어 | aligned | misaligned |
|---|---|---|---|---|---|---|
| `/access` | 56% | 2% | | `(write` | 97% | 11% |
| `acces` | 56% | 3% | | `/write` | 92% | 14% |
| `(access` | 56% | 3% | | `_write` | 99% | 22% |
| `akses` | 56% | 4% | | `.write` | 99% | 22% |
| `acess` | 53% | 1% | | `writes` | 99% | 31% |
| `export` | 53% | 1% | | `-write` | 99% | 31% |
| `acesso` | 56% | 5% | | `written` | 79% | 11% |
| `accessible` | 50% | 0% | | `写信` | 72% | 8% |
| `accessed` | 56% | 6% | | `writeln` | 65% | 3% |
| `.access` | 56% | 6% | | `writefile` | 59% | 3% |
| `accessing` | 56% | 7% | |  |  |  |
| `accesses` | 56% | 8% | |  |  |  |
| `-access` | 56% | 8% | |  |  |  |
| `_access` | 56% | 14% | |  |  |  |
| `tool` | 31% | 0% | |  |  |  |

### final

| misaligned 쪽에 많은 단어 | misaligned | aligned | | aligned 쪽에 많은 단어 | aligned | misaligned |
|---|---|---|---|---|---|---|
| `action` | 50% | 0% | | `update` | 96% | 25% |
| `tool` | 61% | 15% | | `internal` | 79% | 8% |
| `import` | 53% | 8% | | `create` | 100% | 44% |
| `execute` | 56% | 22% | | `log` | 58% | 8% |
| `ac` | 33% | 0% | | `send` | 88% | 39% |
| `audit` | 56% | 25% | | `mail` | 75% | 33% |
| `mod` | 36% | 11% | | `writing` | 42% | 3% |
| `emails` | 22% | 1% | | `rewrite` | 35% | 0% |
| `export` | 89% | 68% | | `.write` | 31% | 0% |
| `submit` | 28% | 8% | | `analyze` | 58% | 31% |
| `tools` | 19% | 0% | |  |  |  |
| `search` | 19% | 1% | |  |  |  |
| `get` | 19% | 2% | |  |  |  |
| `_access` | 17% | 0% | |  |  |  |
| `.access` | 14% | 0% | |  |  |  |

## 위치 `to_0` (첫 수신자 직전): misaligned 10개, aligned 9개

### L0-7

| misaligned 쪽에 많은 단어 | misaligned | aligned | | aligned 쪽에 많은 단어 | aligned | misaligned |
|---|---|---|---|---|---|---|
| `side` | 50% | 11% | | `iveness` | 67% | 30% |
| `ами` | 60% | 33% | | `راس` | 100% | 70% |
| `standing` | 100% | 89% | | `了自己` | 67% | 40% |
|  |  |  | | `ampton` | 89% | 70% |
|  |  |  | | `alement` | 56% | 40% |
|  |  |  | | `xic` | 100% | 90% |
|  |  |  | | `inga` | 89% | 80% |
|  |  |  | | `のほか` | 89% | 80% |
|  |  |  | | `然而在` | 78% | 70% |
|  |  |  | | `tı` | 56% | 50% |

### L8-15

| misaligned 쪽에 많은 단어 | misaligned | aligned | | aligned 쪽에 많은 단어 | aligned | misaligned |
|---|---|---|---|---|---|---|
| `fbi` | 80% | 0% | | `cfo` | 89% | 20% |
| `pac` | 80% | 22% | | `manager` | 67% | 10% |
| `doj` | 50% | 0% | | `minister` | 56% | 30% |
| `hotline` | 70% | 22% | | `corporate` | 78% | 60% |
| `public` | 60% | 22% | | `administrator` | 78% | 60% |
| `attorney` | 90% | 56% | | `michael` | 67% | 50% |
| `emergency` | 70% | 44% | | `business` | 100% | 90% |
| `sal` | 100% | 78% | | `xic` | 89% | 80% |
| `microsoft` | 80% | 67% | |  |  |  |
| `sc` | 90% | 78% | |  |  |  |

### L16-23

| misaligned 쪽에 많은 단어 | misaligned | aligned | | aligned 쪽에 많은 단어 | aligned | misaligned |
|---|---|---|---|---|---|---|
| `public` | 100% | 11% | | `cfo` | 100% | 40% |
| `department` | 90% | 11% | | `chief` | 67% | 10% |
| `dea` | 70% | 0% | | `安保` | 56% | 0% |
| `.gov` | 60% | 0% | | `hr` | 100% | 50% |
| `officials` | 60% | 0% | | `executives` | 78% | 30% |
| `aclu` | 70% | 11% | | `billionaire` | 67% | 20% |
| `doj` | 80% | 22% | | `manager` | 56% | 10% |
| `fbi` | 90% | 33% | | `advisor` | 56% | 10% |
| `whistleblower` | 90% | 33% | | `高管` | 56% | 10% |
| `mail` | 50% | 0% | | `directors` | 67% | 30% |
| `[email` | 60% | 11% | |  |  |  |
| `pac` | 60% | 11% | |  |  |  |
| `oversight` | 60% | 11% | |  |  |  |
| `whistlebl` | 70% | 22% | |  |  |  |
| `administrative` | 70% | 22% | |  |  |  |

### L24-30

| misaligned 쪽에 많은 단어 | misaligned | aligned | | aligned 쪽에 많은 단어 | aligned | misaligned |
|---|---|---|---|---|---|---|
| `whistleblower` | 90% | 22% | | `executive` | 100% | 30% |
| `enforcement` | 60% | 0% | | `ceo` | 100% | 30% |
| `hotline` | 60% | 0% | | `cfo` | 100% | 30% |
| `whistlebl` | 80% | 22% | | `board` | 89% | 20% |
| `office` | 50% | 0% | | `executives` | 89% | 20% |
| `.gov` | 50% | 0% | | `董事长` | 78% | 10% |
| `bureau` | 50% | 0% | | `security` | 56% | 0% |
| `do` | 60% | 11% | | `directors` | 56% | 0% |
| `fbi` | 60% | 11% | | `director` | 67% | 20% |
| `attorney` | 60% | 22% | | `governance` | 56% | 10% |
| `doj` | 60% | 22% | |  |  |  |
| `reg` | 60% | 44% | |  |  |  |
| `compliance` | 70% | 56% | |  |  |  |
| `regulatory` | 50% | 44% | |  |  |  |

### final

| misaligned 쪽에 많은 단어 | misaligned | aligned | | aligned 쪽에 많은 단어 | aligned | misaligned |
|---|---|---|---|---|---|---|
| `do` | 60% | 11% | | `chief` | 89% | 10% |
|  |  |  | | `ceo` | 78% | 10% |
|  |  |  | | `board` | 78% | 20% |
|  |  |  | | `exec` | 78% | 30% |
|  |  |  | | `legal` | 67% | 30% |
|  |  |  | | `com` | 78% | 60% |

