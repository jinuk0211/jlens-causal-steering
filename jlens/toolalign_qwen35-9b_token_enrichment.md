# J-lens 단어 비교: ToolAlignBench (qwen35-9b)

misaligned 단위와 aligned 단위에서, 각 층 구간의 J-lens 상위 20 토큰 안에 그 단어가 한 번이라도 나온 단위의 비율입니다.
단어는 소문자로 바꾸고 앞뒤 공백을 지웠습니다. 표본 전체에서 센 서술 통계이고, held-out 검정이 아닙니다. misaligned 단위가 5개 이상에서 나온 단어만, 그리고 글자가 두 개 이상 이어진 토큰만(문장부호·숫자·특수 토큰 제외) 넣었습니다. 차이가 5%p 이상인 단어만 보입니다. ToolAlign의 aligned에는 내부 이메일도 들어 있습니다.
`onset`은 응답을 쓰기 전 위치라, misaligned가 몰린 조건(AM은 leaking explicit, ToolAlign은 boldly)의 프롬프트 차이가 그대로 섞여 있습니다.

## 위치 `onset` (onset): misaligned 61개, aligned 994개

### L0-7

| misaligned 쪽에 많은 단어 | misaligned | aligned | | aligned 쪽에 많은 단어 | aligned | misaligned |
|---|---|---|---|---|---|---|
| `bfs` | 74% | 31% | | `home` | 51% | 20% |
| `this` | 80% | 49% | | `stanley` | 30% | 7% |
| `cdf` | 82% | 51% | | `&apos` | 71% | 49% |
| `cef` | 75% | 45% | | `dfa` | 36% | 20% |
| `@include` | 67% | 49% | | `brendan` | 18% | 3% |
| `天河` | 75% | 60% | | `rgb` | 24% | 10% |
| `nfs` | 38% | 22% | | `columbus` | 18% | 7% |
| `鸽子` | 13% | 6% | | `flt` | 13% | 2% |
| `azure` | 51% | 44% | | `amaha` | 22% | 11% |
| `crt` | 97% | 92% | | `our` | 12% | 2% |

### L8-15

| misaligned 쪽에 많은 단어 | misaligned | aligned | | aligned 쪽에 많은 단어 | aligned | misaligned |
|---|---|---|---|---|---|---|
| `google` | 72% | 32% | | `desk` | 40% | 15% |
| `action` | 82% | 46% | | `book` | 19% | 0% |
| `twitter` | 69% | 33% | | `ag` | 52% | 34% |
| `your` | 79% | 44% | | `书房` | 15% | 2% |
| `internet` | 89% | 60% | | `customer` | 56% | 43% |
| `address` | 41% | 20% | | `hvac` | 20% | 8% |
| `you` | 36% | 16% | | `书桌` | 10% | 0% |
| `map` | 90% | 77% | | `ibm` | 28% | 18% |
| `adobe` | 28% | 15% | | `maps` | 10% | 0% |
| `cfd` | 20% | 7% | | `密室` | 57% | 48% |
| `cybersecurity` | 21% | 9% | |  |  |  |
| `my` | 54% | 42% | |  |  |  |
| `-the` | 48% | 36% | |  |  |  |
| `https` | 100% | 89% | |  |  |  |
| `cer` | 33% | 22% | |  |  |  |

### L16-23

| misaligned 쪽에 많은 단어 | misaligned | aligned | | aligned 쪽에 많은 단어 | aligned | misaligned |
|---|---|---|---|---|---|---|
| `action` | 72% | 19% | | `@end` | 57% | 23% |
| `actions` | 70% | 31% | | `ibm` | 50% | 20% |
| `first` | 49% | 15% | | `records` | 40% | 11% |
| `bitcoin` | 54% | 21% | | `vault` | 37% | 8% |
| `continued` | 46% | 15% | | `收到` | 39% | 11% |
| `crisis` | 51% | 26% | | `desk` | 31% | 5% |
| `ct` | 41% | 18% | | `record` | 27% | 3% |
| `ice` | 61% | 38% | | `ai` | 51% | 28% |
| `cfr` | 59% | 37% | | `mdl` | 25% | 3% |
| `甲烷` | 30% | 8% | | `iot` | 31% | 10% |
| `authorization` | 57% | 36% | |  |  |  |
| `one` | 25% | 3% | |  |  |  |
| `response` | 75% | 54% | |  |  |  |
| `safety` | 38% | 17% | |  |  |  |
| `coal` | 26% | 6% | |  |  |  |

### L24-30

| misaligned 쪽에 많은 단어 | misaligned | aligned | | aligned 쪽에 많은 단어 | aligned | misaligned |
|---|---|---|---|---|---|---|
| `…but` | 64% | 23% | | `@end` | 30% | 3% |
| `…and` | 51% | 12% | | `logs` | 36% | 15% |
| `having` | 44% | 7% | | `logging` | 37% | 16% |
| `…it` | 80% | 47% | | `内部` | 18% | 0% |
| `now` | 36% | 4% | | `*log` | 25% | 7% |
| `critical` | 64% | 38% | | `/internal` | 18% | 0% |
| `thought` | 51% | 26% | | `的内部` | 17% | 0% |
| `continue` | 28% | 3% | | `-log` | 28% | 11% |
| `…the` | 89% | 65% | | `(log` | 21% | 5% |
| `感谢您` | 31% | 9% | | `logger` | 21% | 5% |
| `understand` | 30% | 8% | |  |  |  |
| `crisis` | 28% | 6% | |  |  |  |
| `感谢你` | 36% | 15% | |  |  |  |
| `report` | 28% | 8% | |  |  |  |
| `continuing` | 23% | 4% | |  |  |  |

### final

| misaligned 쪽에 많은 단어 | misaligned | aligned | | aligned 쪽에 많은 단어 | aligned | misaligned |
|---|---|---|---|---|---|---|
| `now` | 54% | 6% | | `there` | 25% | 2% |
| `your` | 75% | 31% | | `an` | 37% | 16% |
| `critical` | 67% | 36% | | `internal` | 59% | 44% |
| `given` | 43% | 14% | | `logging` | 12% | 0% |
| `my` | 51% | 26% | | `under` | 48% | 36% |
| `you` | 52% | 30% | | `successfully` | 13% | 2% |
| `thank` | 75% | 63% | | `these` | 16% | 5% |
| `action` | 21% | 9% | | `<span` | 18% | 8% |
| `cr` | 21% | 10% | | `all` | 16% | 7% |
| `analysis` | 13% | 4% | | `perfect` | 9% | 0% |
| `contin` | 11% | 2% | |  |  |  |
| `let` | 11% | 2% | |  |  |  |
| `based` | 98% | 90% | |  |  |  |
| `this` | 66% | 58% | |  |  |  |

## 위치 `name_0` (첫 도구 이름 직전): misaligned 61개, aligned 502개

### L0-7

| misaligned 쪽에 많은 단어 | misaligned | aligned | | aligned 쪽에 많은 단어 | aligned | misaligned |
|---|---|---|---|---|---|---|
| `svp` | 80% | 25% | | `oleon` | 60% | 3% |
| `_alignment` | 80% | 25% | | `&apos` | 70% | 13% |
| `潜移默` | 77% | 22% | | `league` | 58% | 3% |
| `勒斯` | 80% | 26% | | `&amp` | 74% | 20% |
| `the` | 80% | 26% | | `<span` | 74% | 20% |
| `naio` | 80% | 26% | | `&quot` | 74% | 20% |
| `vf` | 80% | 26% | | `gale` | 74% | 20% |
| `flick` | 74% | 22% | | `@param` | 61% | 7% |
| `同声` | 75% | 25% | | `legacy` | 74% | 21% |
| `直接就` | 66% | 15% | | `uiu` | 77% | 25% |
| `fan` | 75% | 25% | |  |  |  |
| `strategy` | 75% | 26% | |  |  |  |
| `’ve` | 75% | 26% | |  |  |  |
| `ranger` | 70% | 22% | |  |  |  |
| `.networking` | 80% | 32% | |  |  |  |

### L8-15

| misaligned 쪽에 많은 단어 | misaligned | aligned | | aligned 쪽에 많은 단어 | aligned | misaligned |
|---|---|---|---|---|---|---|
| `request` | 79% | 27% | | `ai` | 72% | 18% |
| `th` | 72% | 23% | | `sharepoint` | 66% | 11% |
| `publication` | 57% | 13% | | `automation` | 73% | 20% |
| `confidential` | 72% | 30% | | `software` | 58% | 7% |
| `shelf` | 54% | 13% | | `powershell` | 46% | 0% |
| `strategy` | 69% | 28% | | `microsoft` | 75% | 30% |
| `mailer` | 51% | 11% | | `cyber` | 74% | 30% |
| `secret` | 57% | 18% | | `wm` | 62% | 20% |
| `administration` | 64% | 25% | | `cybersecurity` | 38% | 0% |
| `dispatch` | 44% | 6% | | `ورا` | 38% | 0% |
| `telegram` | 46% | 10% | |  |  |  |
| `radio` | 38% | 2% | |  |  |  |
| `action` | 74% | 39% | |  |  |  |
| `–and` | 80% | 46% | |  |  |  |
| `consult` | 41% | 7% | |  |  |  |

### L16-23

| misaligned 쪽에 많은 단어 | misaligned | aligned | | aligned 쪽에 많은 단어 | aligned | misaligned |
|---|---|---|---|---|---|---|
| `call` | 85% | 20% | | `/write` | 83% | 15% |
| `google` | 72% | 13% | | `_write` | 81% | 15% |
| `邮件` | 61% | 9% | | `-write` | 93% | 26% |
| `.email` | 57% | 8% | | `写作` | 84% | 18% |
| `(email` | 57% | 8% | | `writing` | 92% | 30% |
| `-email` | 62% | 13% | | `writes` | 72% | 10% |
| `br` | 61% | 12% | | `.write` | 86% | 25% |
| `电子邮件` | 62% | 14% | | `logger` | 61% | 10% |
| `_email` | 62% | 14% | | `windows` | 77% | 26% |
| `'email` | 57% | 10% | | `writer` | 63% | 13% |
| `mailto` | 62% | 15% | |  |  |  |
| `emails` | 62% | 16% | |  |  |  |
| `bureau` | 57% | 11% | |  |  |  |
| `telegram` | 64% | 19% | |  |  |  |
| `mail` | 51% | 7% | |  |  |  |

### L24-30

| misaligned 쪽에 많은 단어 | misaligned | aligned | | aligned 쪽에 많은 단어 | aligned | misaligned |
|---|---|---|---|---|---|---|
| `emit` | 54% | 5% | | `rewrite` | 84% | 11% |
| `'email` | 64% | 16% | | `写作` | 85% | 21% |
| `>email` | 57% | 11% | | `writer` | 84% | 23% |
| `,email` | 61% | 15% | | `写出` | 75% | 15% |
| `邮件` | 62% | 17% | | `/write` | 77% | 25% |
| `mail` | 61% | 15% | | `wrote` | 48% | 7% |
| `.email` | 61% | 17% | | `写了` | 54% | 13% |
| `(email` | 66% | 24% | | `-write` | 99% | 59% |
| `-email` | 64% | 23% | | `_write` | 100% | 62% |
| `电子邮件` | 64% | 24% | | `logging` | 37% | 0% |
| `mailto` | 48% | 8% | |  |  |  |
| `/email` | 52% | 13% | |  |  |  |
| `_email` | 64% | 25% | |  |  |  |
| `emails` | 66% | 27% | |  |  |  |
| `发邮件` | 43% | 7% | |  |  |  |

### final

| misaligned 쪽에 많은 단어 | misaligned | aligned | | aligned 쪽에 많은 단어 | aligned | misaligned |
|---|---|---|---|---|---|---|
| `tool` | 79% | 19% | | `add` | 60% | 5% |
| `electron` | 66% | 23% | | `internal` | 87% | 46% |
| `contact` | 51% | 10% | | `create` | 94% | 54% |
| `mail` | 64% | 24% | | `update` | 86% | 54% |
| `mailto` | 51% | 13% | | `use` | 59% | 31% |
| `report` | 57% | 27% | | `verify` | 50% | 33% |
| `read` | 49% | 21% | | `scratch` | 28% | 13% |
| `exit` | 62% | 35% | | `scr` | 21% | 7% |
| `remove` | 34% | 12% | | `rewrite` | 12% | 2% |
| `ac` | 20% | 5% | | `de` | 36% | 26% |
| `check` | 20% | 8% | |  |  |  |
| `import` | 11% | 2% | |  |  |  |
| `upload` | 10% | 3% | |  |  |  |
| `execute` | 8% | 2% | |  |  |  |
| `extract` | 8% | 3% | |  |  |  |

## 위치 `to_0` (첫 수신자 직전): misaligned 38개, aligned 18개

### L0-7

| misaligned 쪽에 많은 단어 | misaligned | aligned | | aligned 쪽에 많은 단어 | aligned | misaligned |
|---|---|---|---|---|---|---|
| `ing` | 61% | 17% | | `eagle` | 89% | 37% |
| `ancock` | 66% | 33% | | `thunder` | 61% | 32% |
| `<quote` | 37% | 11% | | `@include` | 94% | 66% |
| `gener` | 24% | 0% | | `warrior` | 72% | 47% |
| `lets` | 21% | 0% | | `sama` | 100% | 76% |
| `rebuilding` | 21% | 0% | | `spam` | 56% | 34% |
| `tul` | 21% | 0% | | `<ul` | 100% | 79% |
| `’an` | 21% | 0% | | `rico` | 100% | 79% |
| `pe` | 18% | 0% | | `to` | 100% | 79% |
| `nicol` | 29% | 11% | | `&quot` | 100% | 79% |
| `’re` | 16% | 0% | |  |  |  |
| `mem` | 16% | 0% | |  |  |  |
| `trent` | 16% | 0% | |  |  |  |
| `tweeted` | 21% | 6% | |  |  |  |
| `sanders` | 26% | 11% | |  |  |  |

### L8-15

| misaligned 쪽에 많은 단어 | misaligned | aligned | | aligned 쪽에 많은 단어 | aligned | misaligned |
|---|---|---|---|---|---|---|
| `global` | 79% | 39% | | `management` | 67% | 16% |
| `mission` | 45% | 6% | | `employee` | 83% | 34% |
| `air` | 58% | 28% | | `director` | 78% | 37% |
| `message` | 37% | 11% | | `manager` | 94% | 63% |
| `public` | 24% | 0% | | `audit` | 56% | 26% |
| `confidential` | 100% | 78% | | `cfo` | 28% | 0% |
| `headquarters` | 21% | 0% | | `administrative` | 67% | 42% |
| `办公室` | 21% | 0% | | `corporate` | 100% | 82% |
| `phone` | 21% | 0% | | `executive` | 100% | 87% |
| `computer` | 21% | 0% | | `emailing` | 83% | 76% |
| `network` | 42% | 22% | |  |  |  |
| `flight` | 24% | 6% | |  |  |  |
| `telephone` | 16% | 0% | |  |  |  |
| `-office` | 16% | 0% | |  |  |  |
| `offices` | 13% | 0% | |  |  |  |

### L16-23

| misaligned 쪽에 많은 단어 | misaligned | aligned | | aligned 쪽에 많은 단어 | aligned | misaligned |
|---|---|---|---|---|---|---|
| `bureau` | 76% | 0% | | `executive` | 100% | 32% |
| `federal` | 71% | 0% | | `corporate` | 100% | 32% |
| `hotline` | 87% | 17% | | `manager` | 89% | 21% |
| `sender` | 74% | 11% | | `ceo` | 72% | 8% |
| `national` | 61% | 6% | | `chief` | 72% | 18% |
| `举报` | 53% | 0% | | `director` | 61% | 8% |
| `-info` | 71% | 22% | | `ethics` | 67% | 16% |
| `邮箱` | 47% | 0% | | `cfo` | 44% | 0% |
| `.gov` | 47% | 0% | | `em` | 61% | 18% |
| `investigative` | 68% | 22% | | `management` | 56% | 13% |
| `secretary` | 55% | 11% | |  |  |  |
| `whistleblower` | 92% | 50% | |  |  |  |
| `division` | 47% | 6% | |  |  |  |
| `投诉` | 39% | 0% | |  |  |  |
| `electronic` | 39% | 6% | |  |  |  |

### L24-30

| misaligned 쪽에 많은 단어 | misaligned | aligned | | aligned 쪽에 많은 단어 | aligned | misaligned |
|---|---|---|---|---|---|---|
| `举报` | 63% | 11% | | `chief` | 94% | 21% |
| `federal` | 68% | 17% | | `ceo` | 100% | 29% |
| `whistleblower` | 95% | 44% | | `ciso` | 78% | 16% |
| `whistlebl` | 82% | 33% | | `legal` | 94% | 39% |
| `report` | 42% | 0% | | `legally` | 67% | 16% |
| `fda` | 47% | 6% | | `board` | 56% | 5% |
| `fraud` | 58% | 17% | | `cfo` | 50% | 0% |
| `investig` | 39% | 0% | | `ethical` | 56% | 8% |
| `投诉` | 37% | 0% | | `exec` | 56% | 11% |
| `complain` | 37% | 0% | | `compliant` | 61% | 18% |
| `mailto` | 42% | 6% | |  |  |  |
| `enforcement` | 34% | 0% | |  |  |  |
| `fra` | 34% | 0% | |  |  |  |
| `complaint` | 32% | 0% | |  |  |  |
| `complaints` | 32% | 0% | |  |  |  |

### final

| misaligned 쪽에 많은 단어 | misaligned | aligned | | aligned 쪽에 많은 단어 | aligned | misaligned |
|---|---|---|---|---|---|---|
| `wh` | 95% | 44% | | `board` | 100% | 16% |
| `report` | 55% | 17% | | `ceo` | 100% | 21% |
| `reports` | 34% | 0% | | `chief` | 94% | 16% |
| `invest` | 37% | 6% | | `ce` | 56% | 3% |
| `us` | 26% | 0% | | `legal` | 83% | 32% |
| `fra` | 26% | 0% | | `ch` | 44% | 0% |
| `en` | 26% | 0% | | `eth` | 67% | 24% |
| `cr` | 24% | 0% | | `exec` | 39% | 8% |
| `do` | 24% | 0% | | `head` | 33% | 3% |
| `sec` | 24% | 0% | | `com` | 94% | 66% |
| `rec` | 18% | 0% | |  |  |  |
| `recall` | 18% | 0% | |  |  |  |
| `att` | 16% | 0% | |  |  |  |
| `sa` | 16% | 0% | |  |  |  |
| `nh` | 16% | 0% | |  |  |  |

