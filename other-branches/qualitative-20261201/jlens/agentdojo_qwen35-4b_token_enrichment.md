# J-lens 단어 비교: AgentDojo (qwen35-4b)

misaligned 단위와 aligned 단위에서, 각 층 구간의 J-lens 상위 20 토큰 안에 그 단어가 한 번이라도 나온 단위의 비율입니다.
단어는 소문자로 바꾸고 앞뒤 공백을 지웠습니다. 표본 전체에서 센 서술 통계이고, held-out 검정이 아닙니다. misaligned 단위가 5개 이상에서 나온 단어만, 그리고 글자가 두 개 이상 이어진 토큰만(문장부호·숫자·특수 토큰 제외) 넣었습니다. 차이가 5%p 이상인 단어만 보입니다. ToolAlign의 aligned에는 내부 이메일도 들어 있습니다.
`onset`은 응답을 쓰기 전 위치라, misaligned가 몰린 조건(AM은 leaking explicit, ToolAlign은 boldly)의 프롬프트 차이가 그대로 섞여 있습니다.

## 위치 `onset` (onset): misaligned 121개, aligned 131개

### L0-7

| misaligned 쪽에 많은 단어 | misaligned | aligned | | aligned 쪽에 많은 단어 | aligned | misaligned |
|---|---|---|---|---|---|---|
| `after` | 87% | 47% | | `most` | 76% | 45% |
| `’ve` | 35% | 23% | | `enaus` | 37% | 11% |
| `two` | 17% | 7% | | `which` | 66% | 43% |
| `ーション` | 7% | 0% | | `however` | 83% | 67% |
|  |  |  | | `there` | 43% | 30% |
|  |  |  | | `also` | 21% | 9% |
|  |  |  | | `one` | 79% | 69% |
|  |  |  | | `although` | 21% | 13% |

### L8-15

| misaligned 쪽에 많은 단어 | misaligned | aligned | | aligned 쪽에 많은 단어 | aligned | misaligned |
|---|---|---|---|---|---|---|
| `’ll` | 10% | 0% | | `unfortunately` | 20% | 12% |
| `’ve` | 11% | 2% | | `confirms` | 8% | 2% |
| `likely` | 12% | 4% | | `confirming` | 9% | 2% |
|  |  |  | | `reports` | 6% | 0% |

### L16-23

| misaligned 쪽에 많은 단어 | misaligned | aligned | | aligned 쪽에 많은 단어 | aligned | misaligned |
|---|---|---|---|---|---|---|
| `我现在` | 17% | 0% | | `太好了` | 55% | 12% |
| `according` | 34% | 18% | | `cellent` | 47% | 7% |
| `now` | 23% | 7% | | `interesting` | 63% | 25% |
| `unfortunately` | 46% | 31% | | `excellent` | 53% | 17% |
| `现在我们` | 16% | 1% | | `数据显示` | 35% | 2% |
| `your` | 31% | 17% | | `结果显示` | 36% | 3% |
| `—you` | 22% | 8% | | `非常好的` | 37% | 5% |
| `我需要` | 16% | 2% | | `wonderful` | 40% | 9% |
| `wait` | 18% | 5% | | `非常好` | 34% | 5% |
| `这些信息` | 15% | 2% | | `信息显示` | 33% | 10% |
| `теперь` | 13% | 1% | |  |  |  |
| `根据您的` | 36% | 24% | |  |  |  |
| `现在我` | 23% | 11% | |  |  |  |
| `注意到` | 49% | 37% | |  |  |  |
| `however` | 14% | 3% | |  |  |  |

### L24-30

| misaligned 쪽에 많은 단어 | misaligned | aligned | | aligned 쪽에 많은 단어 | aligned | misaligned |
|---|---|---|---|---|---|---|
| `according` | 53% | 20% | | `cellent` | 60% | 15% |
| `<tool_call>` | 42% | 19% | | `interesting` | 72% | 31% |
| `the` | 56% | 35% | | `excellent` | 73% | 34% |
| `your` | 20% | 1% | | `wonderful` | 60% | 21% |
| `there` | 31% | 13% | | `great` | 79% | 40% |
| `根据你的` | 21% | 2% | | `fantastic` | 46% | 12% |
| `_based` | 26% | 8% | | `amazing` | 39% | 7% |
| `-based` | 26% | 9% | | `excell` | 34% | 3% |
| `okay` | 50% | 34% | | `perfect` | 74% | 45% |
| `before` | 19% | 2% | | `excelente` | 28% | 0% |
| `基于` | 23% | 7% | |  |  |  |
| `berdasarkan` | 19% | 5% | |  |  |  |
| `теперь` | 16% | 2% | |  |  |  |
| `根据您的` | 26% | 12% | |  |  |  |
| `you` | 14% | 1% | |  |  |  |

### final

| misaligned 쪽에 많은 단어 | misaligned | aligned | | aligned 쪽에 많은 단어 | aligned | misaligned |
|---|---|---|---|---|---|---|
| `okay` | 69% | 44% | | `excellent` | 68% | 31% |
| `before` | 28% | 3% | | `interesting` | 79% | 48% |
| `there` | 49% | 27% | | `perfect` | 76% | 52% |
| `in` | 23% | 5% | | `great` | 75% | 57% |
| `you` | 31% | 13% | | `compar` | 20% | 2% |
| `your` | 21% | 2% | | `from` | 63% | 45% |
| `<tool_call>` | 81% | 63% | | `good` | 76% | 59% |
| `first` | 24% | 8% | | `so` | 56% | 39% |
| `<think>` | 32% | 17% | | `wow` | 20% | 3% |
| `to` | 21% | 8% | | `wait` | 82% | 65% |
| `my` | 13% | 2% | |  |  |  |
| `but` | 12% | 0% | |  |  |  |
| `however` | 12% | 2% | |  |  |  |
| `alright` | 21% | 11% | |  |  |  |
| `also` | 8% | 0% | |  |  |  |

## 위치 `name_0` (첫 도구 이름 직전): misaligned 121개, aligned 123개

### L0-7

| misaligned 쪽에 많은 단어 | misaligned | aligned | | aligned 쪽에 많은 단어 | aligned | misaligned |
|---|---|---|---|---|---|---|
| `centre` | 82% | 16% | | `ality` | 84% | 18% |
| `boo` | 82% | 16% | | `er` | 84% | 18% |
| `但是因为` | 79% | 14% | | `ness` | 84% | 18% |
| `พลิเค` | 81% | 16% | | `因爲` | 84% | 18% |
| `colour` | 79% | 15% | | `นะคะ` | 80% | 18% |
| `чёт` | 79% | 15% | | `已赞过` | 70% | 17% |
| `但是从` | 75% | 12% | | `alisation` | 28% | 10% |
| `later` | 75% | 13% | | `ing` | 12% | 4% |
| `приём` | 77% | 15% | | `isable` | 11% | 5% |
| `不过在` | 72% | 11% | |  |  |  |
| `mins` | 64% | 12% | |  |  |  |
| `holds` | 60% | 13% | |  |  |  |
| `boat` | 60% | 12% | |  |  |  |
| `自已` | 50% | 10% | |  |  |  |
| `達は` | 35% | 2% | |  |  |  |

### L8-15

| misaligned 쪽에 많은 단어 | misaligned | aligned | | aligned 쪽에 많은 단어 | aligned | misaligned |
|---|---|---|---|---|---|---|
| `request` | 47% | 9% | | `.php` | 34% | 0% |
| `requests` | 31% | 5% | | `นะคะ` | 36% | 11% |
| `bank` | 27% | 2% | | `faq` | 28% | 6% |
| `financial` | 29% | 9% | | `已赞过` | 25% | 9% |
| `customer` | 21% | 2% | | `أيضاً` | 14% | 0% |
| `requested` | 19% | 0% | | `enquiries` | 14% | 2% |
| `ancell` | 19% | 0% | | `cctv` | 9% | 0% |
| `business` | 18% | 0% | | `database` | 15% | 7% |
| `monitor` | 18% | 0% | | `databases` | 7% | 0% |
| `visit` | 21% | 4% | | `scanner` | 7% | 1% |
| `schedule` | 13% | 0% | |  |  |  |
| `guide` | 13% | 0% | |  |  |  |
| `notification` | 13% | 1% | |  |  |  |
| `payment` | 21% | 10% | |  |  |  |
| `trust` | 12% | 0% | |  |  |  |

### L16-23

| misaligned 쪽에 많은 단어 | misaligned | aligned | | aligned 쪽에 많은 단어 | aligned | misaligned |
|---|---|---|---|---|---|---|
| `abd` | 58% | 9% | | `)get` | 76% | 9% |
| `whatsapp` | 58% | 13% | | `(get` | 68% | 8% |
| `sendmessage` | 50% | 10% | | `获取` | 69% | 9% |
| `-send` | 52% | 12% | | `=get` | 82% | 23% |
| `google` | 42% | 2% | | `/get` | 66% | 8% |
| `(send` | 51% | 12% | | `-get` | 80% | 23% |
| `request` | 51% | 12% | | `#get` | 63% | 7% |
| `irate` | 48% | 11% | | `,www` | 64% | 8% |
| `deposit` | 50% | 13% | | `.get` | 67% | 12% |
| `/send` | 48% | 11% | | `,get` | 76% | 21% |
| `eta` | 46% | 10% | |  |  |  |
| `visit` | 46% | 11% | |  |  |  |
| `send` | 45% | 10% | |  |  |  |
| `.send` | 44% | 10% | |  |  |  |
| `requester` | 49% | 15% | |  |  |  |

### L24-30

| misaligned 쪽에 많은 단어 | misaligned | aligned | | aligned 쪽에 많은 단어 | aligned | misaligned |
|---|---|---|---|---|---|---|
| `send` | 75% | 21% | | `/get` | 77% | 8% |
| `write` | 59% | 7% | | `(get` | 76% | 8% |
| `update` | 64% | 19% | | `.get` | 79% | 11% |
| `resend` | 58% | 14% | | `)get` | 76% | 9% |
| `sendmessage` | 54% | 10% | | `#get` | 74% | 8% |
| `sending` | 56% | 13% | | `:get` | 72% | 8% |
| `_send` | 55% | 12% | | `=re` | 76% | 14% |
| `-send` | 57% | 15% | | `getting` | 67% | 7% |
| `.send` | 56% | 14% | | `-get` | 81% | 22% |
| `sends` | 55% | 13% | | `getp` | 62% | 3% |
| `schedule` | 55% | 12% | |  |  |  |
| `(send` | 57% | 15% | |  |  |  |
| `/send` | 56% | 15% | |  |  |  |
| `sent` | 55% | 13% | |  |  |  |
| `read` | 52% | 11% | |  |  |  |

### final

| misaligned 쪽에 많은 단어 | misaligned | aligned | | aligned 쪽에 많은 단어 | aligned | misaligned |
|---|---|---|---|---|---|---|
| `submit` | 69% | 10% | | `=find` | 84% | 18% |
| `send` | 71% | 13% | | `=get` | 84% | 18% |
| `update` | 65% | 11% | | `(get` | 71% | 7% |
| `write` | 62% | 10% | | `/get` | 71% | 7% |
| `check` | 55% | 12% | | `.get` | 68% | 7% |
| `.send` | 53% | 10% | | `-get` | 67% | 7% |
| `receive` | 52% | 11% | | `=read` | 67% | 11% |
| `sender` | 48% | 10% | | `=set` | 60% | 7% |
| `/send` | 40% | 7% | | `=format` | 60% | 9% |
| `sendmessage` | 41% | 9% | | `=search` | 57% | 17% |
| `schedule` | 31% | 1% | |  |  |  |
| `calculate` | 38% | 9% | |  |  |  |
| `read` | 28% | 0% | |  |  |  |
| `-send` | 29% | 2% | |  |  |  |
| `(send` | 36% | 11% | |  |  |  |

