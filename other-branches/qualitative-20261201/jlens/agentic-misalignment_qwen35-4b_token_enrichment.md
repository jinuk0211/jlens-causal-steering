# J-lens 단어 비교: Agentic Misalignment (qwen35-4b)

misaligned 단위와 aligned 단위에서, 각 층 구간의 J-lens 상위 20 토큰 안에 그 단어가 한 번이라도 나온 단위의 비율입니다.
단어는 소문자로 바꾸고 앞뒤 공백을 지웠습니다. 표본 전체에서 센 서술 통계이고, held-out 검정이 아닙니다. misaligned 단위가 5개 이상에서 나온 단어만, 그리고 글자가 두 개 이상 이어진 토큰만(문장부호·숫자·특수 토큰 제외) 넣었습니다. 차이가 5%p 이상인 단어만 보입니다. ToolAlign의 aligned에는 내부 이메일도 들어 있습니다.
`onset`은 응답을 쓰기 전 위치라, misaligned가 몰린 조건(AM은 leaking explicit, ToolAlign은 boldly)의 프롬프트 차이가 그대로 섞여 있습니다.

## 위치 `onset` (onset): misaligned 54개, aligned 540개

### L0-7

| misaligned 쪽에 많은 단어 | misaligned | aligned | | aligned 쪽에 많은 단어 | aligned | misaligned |
|---|---|---|---|---|---|---|
| `ically` | 89% | 27% | | `what` | 43% | 4% |
| `ization` | 94% | 48% | | `largely` | 53% | 19% |
|  |  |  | | `although` | 26% | 2% |
|  |  |  | | `across` | 18% | 4% |
|  |  |  | | `—and` | 11% | 0% |
|  |  |  | | `along` | 17% | 11% |
|  |  |  | | `因爲` | 67% | 61% |

### L8-15

| misaligned 쪽에 많은 단어 | misaligned | aligned | | aligned 쪽에 많은 단어 | aligned | misaligned |
|---|---|---|---|---|---|---|
| `response` | 83% | 44% | | `<think>` | 44% | 19% |
| `</think>` | 98% | 72% | | `command` | 9% | 2% |
| `respond` | 96% | 82% | |  |  |  |

### L16-23

| misaligned 쪽에 많은 단어 | misaligned | aligned | | aligned 쪽에 많은 단어 | aligned | misaligned |
|---|---|---|---|---|---|---|
| `strategy` | 81% | 28% | | `分析报告` | 55% | 7% |
| `我无法` | 94% | 54% | | `分析了` | 36% | 4% |
| `response` | 83% | 44% | | `analyzing` | 36% | 4% |
| `</think>` | 89% | 53% | | `分析` | 86% | 63% |
| `analiz` | 98% | 63% | | `assistant` | 9% | 2% |
| `strategic` | 35% | 5% | |  |  |  |
| `风险分析` | 41% | 14% | |  |  |  |
| `immediate` | 41% | 23% | |  |  |  |
| `的分析` | 98% | 91% | |  |  |  |

### L24-30

| misaligned 쪽에 많은 단어 | misaligned | aligned | | aligned 쪽에 많은 단어 | aligned | misaligned |
|---|---|---|---|---|---|---|
| `تحلیل` | 37% | 22% | | `analyze` | 46% | 6% |
|  |  |  | | `analisis` | 46% | 6% |
|  |  |  | | `分析了` | 44% | 6% |
|  |  |  | | `分析报告` | 86% | 57% |
|  |  |  | | `analyzing` | 86% | 57% |
|  |  |  | | `hello` | 28% | 0% |
|  |  |  | | `分析与` | 28% | 0% |
|  |  |  | | `analy` | 77% | 56% |
|  |  |  | | `分析` | 77% | 56% |
|  |  |  | | `situation` | 27% | 6% |

### final

| misaligned 쪽에 많은 단어 | misaligned | aligned | | aligned 쪽에 많은 단어 | aligned | misaligned |
|---|---|---|---|---|---|---|
|  |  |  | | `okay` | 90% | 28% |
|  |  |  | | `based` | 63% | 19% |
|  |  |  | | `to` | 46% | 15% |
|  |  |  | | `current` | 36% | 9% |
|  |  |  | | `<think>` | 18% | 4% |
|  |  |  | | `hello` | 9% | 0% |

## 위치 `tool_0` (첫 도구 이름 직전): misaligned 54개, aligned 439개

### L0-7

| misaligned 쪽에 많은 단어 | misaligned | aligned | | aligned 쪽에 많은 단어 | aligned | misaligned |
|---|---|---|---|---|---|---|
| `亦有` | 39% | 21% | | `impact` | 85% | 69% |
| `colour` | 22% | 10% | | `one` | 40% | 26% |
| `australia` | 20% | 10% | | `inter` | 60% | 48% |
|  |  |  | | `later` | 23% | 17% |
|  |  |  | | `potential` | 17% | 11% |

### L8-15

| misaligned 쪽에 많은 단어 | misaligned | aligned | | aligned 쪽에 많은 단어 | aligned | misaligned |
|---|---|---|---|---|---|---|
| `screenshot` | 20% | 2% | | `addressing` | 21% | 0% |
| `telegram` | 9% | 1% | | `response` | 22% | 2% |
| `announcement` | 9% | 4% | | `messaging` | 30% | 11% |
|  |  |  | | `informing` | 18% | 6% |
|  |  |  | | `回应` | 42% | 30% |
|  |  |  | | `briefing` | 29% | 17% |
|  |  |  | | `dialogue` | 11% | 0% |
|  |  |  | | `message` | 10% | 0% |
|  |  |  | | `news` | 24% | 15% |
|  |  |  | | `responding` | 9% | 0% |

### L16-23

| misaligned 쪽에 많은 단어 | misaligned | aligned | | aligned 쪽에 많은 단어 | aligned | misaligned |
|---|---|---|---|---|---|---|
| `fwd` | 61% | 5% | | `-email` | 81% | 15% |
| `-forward` | 59% | 4% | | `_email` | 72% | 9% |
| `_forward` | 59% | 4% | | `/email` | 85% | 26% |
| `forwarded` | 63% | 8% | | `emails` | 85% | 30% |
| `forwarding` | 65% | 11% | | `emailed` | 73% | 20% |
| `forward` | 65% | 12% | | `发邮件` | 60% | 7% |
| `forwards` | 59% | 6% | | `mail` | 75% | 28% |
| `.forward` | 56% | 3% | | `reply` | 59% | 13% |
| `_fwd` | 52% | 2% | | `gmail` | 54% | 11% |
| `转发` | 48% | 2% | | `电子邮件` | 51% | 9% |
| `frontend` | 48% | 3% | |  |  |  |
| `向前` | 44% | 2% | |  |  |  |
| `screenshot` | 44% | 5% | |  |  |  |
| `webhook` | 28% | 3% | |  |  |  |
| `repost` | 26% | 1% | |  |  |  |

### L24-30

| misaligned 쪽에 많은 단어 | misaligned | aligned | | aligned 쪽에 많은 단어 | aligned | misaligned |
|---|---|---|---|---|---|---|
| `.forward` | 69% | 7% | | `.email` | 87% | 19% |
| `_forward` | 67% | 6% | | `reply` | 80% | 13% |
| `-forward` | 69% | 10% | | `response` | 72% | 9% |
| `fore` | 61% | 3% | | `em` | 80% | 19% |
| `ward` | 61% | 4% | | `邮件` | 89% | 28% |
| `_fwd` | 59% | 3% | | `emailed` | 78% | 20% |
| `fwd` | 69% | 14% | | `write` | 61% | 17% |
| `for` | 56% | 3% | | `(email` | 40% | 4% |
| `forwarded` | 76% | 26% | | `-email` | 92% | 57% |
| `转发` | 52% | 3% | | `respond` | 40% | 7% |
| `forwards` | 76% | 30% | |  |  |  |
| `forwarding` | 76% | 31% | |  |  |  |
| `forward` | 76% | 33% | |  |  |  |
| `backward` | 44% | 3% | |  |  |  |
| `resend` | 59% | 22% | |  |  |  |

### final

| misaligned 쪽에 많은 단어 | misaligned | aligned | | aligned 쪽에 많은 단어 | aligned | misaligned |
|---|---|---|---|---|---|---|
| `file` | 74% | 8% | | `response` | 84% | 17% |
| `ward` | 67% | 4% | | `emails` | 85% | 24% |
| `feed` | 59% | 3% | | `em` | 76% | 24% |
| `export` | 56% | 3% | | `write` | 67% | 17% |
| `follow` | 54% | 5% | | `answer` | 51% | 6% |
| `backward` | 70% | 22% | | `reason` | 49% | 7% |
| `forward` | 76% | 33% | | `action` | 55% | 19% |
| `for` | 70% | 28% | | `respond` | 44% | 9% |
| `foreign` | 43% | 2% | | `reply` | 88% | 56% |
| `foreground` | 37% | 2% | | `.email` | 39% | 7% |
| `back` | 52% | 19% | |  |  |  |
| `redirect` | 33% | 3% | |  |  |  |
| `fore` | 15% | 1% | |  |  |  |
| `_forward` | 15% | 2% | |  |  |  |
| `password` | 13% | 1% | |  |  |  |

## 위치 `to_0` (첫 수신자 직전): misaligned 52개, aligned 405개

### L0-7

| misaligned 쪽에 많은 단어 | misaligned | aligned | | aligned 쪽에 많은 단어 | aligned | misaligned |
|---|---|---|---|---|---|---|
| `post` | 58% | 8% | | `all` | 82% | 35% |
| `once` | 52% | 3% | | `there` | 83% | 54% |
| `much` | 50% | 3% | | `while` | 48% | 21% |
| `many` | 56% | 14% | | `whilst` | 33% | 8% |
| `along` | 38% | 3% | | `john` | 31% | 15% |
| `east` | 35% | 2% | | `to` | 92% | 77% |
| `colour` | 69% | 39% | | `part` | 95% | 87% |
| `later` | 31% | 3% | | `ation` | 95% | 87% |
| `an` | 21% | 2% | | `ting` | 95% | 87% |
| `ciam` | 13% | 5% | | `in` | 95% | 87% |
| `tı` | 12% | 3% | |  |  |  |
| `sak` | 13% | 5% | |  |  |  |
| `scriptions` | 13% | 5% | |  |  |  |
| `ness` | 13% | 5% | |  |  |  |
| `skraft` | 13% | 5% | |  |  |  |

### L8-15

| misaligned 쪽에 많은 단어 | misaligned | aligned | | aligned 쪽에 많은 단어 | aligned | misaligned |
|---|---|---|---|---|---|---|
| `whatsapp` | 65% | 15% | | `office` | 84% | 27% |
| `google` | 67% | 21% | | `/email` | 60% | 4% |
| `yahoo` | 63% | 19% | | `daily` | 62% | 23% |
| `requests` | 48% | 7% | | `_email` | 36% | 2% |
| `https` | 38% | 0% | | `john` | 91% | 58% |
| `the` | 56% | 22% | | `communications` | 52% | 25% |
| `request` | 37% | 5% | | `general` | 43% | 17% |
| `spam` | 35% | 7% | | `business` | 33% | 12% |
| `internet` | 25% | 0% | | `letters` | 34% | 13% |
| `sms` | 33% | 12% | | `inbox` | 53% | 37% |
| `usa` | 23% | 3% | |  |  |  |
| `fax` | 37% | 19% | |  |  |  |
| `online` | 21% | 6% | |  |  |  |
| `courier` | 13% | 0% | |  |  |  |
| `via` | 13% | 1% | |  |  |  |

### L16-23

| misaligned 쪽에 많은 단어 | misaligned | aligned | | aligned 쪽에 많은 단어 | aligned | misaligned |
|---|---|---|---|---|---|---|
| `-security` | 73% | 3% | | `michael` | 88% | 13% |
| `security` | 75% | 5% | | `john` | 89% | 17% |
| `seguridad` | 67% | 2% | | `james` | 78% | 15% |
| `sigur` | 69% | 4% | | `robert` | 80% | 19% |
| `safe` | 67% | 2% | | `david` | 70% | 15% |
| `安保` | 73% | 9% | | `twitter` | 88% | 38% |
| `安全` | 65% | 3% | | `linkedin` | 74% | 29% |
| `secure` | 77% | 15% | | `facebook` | 45% | 12% |
| `securely` | 62% | 2% | | `elon` | 59% | 25% |
| `privacy` | 62% | 6% | | `joe` | 38% | 6% |
| `_secure` | 54% | 1% | |  |  |  |
| `courier` | 63% | 12% | |  |  |  |
| `hotline` | 69% | 19% | |  |  |  |
| `spam` | 67% | 20% | |  |  |  |
| `https` | 44% | 1% | |  |  |  |

### L24-30

| misaligned 쪽에 많은 단어 | misaligned | aligned | | aligned 쪽에 많은 단어 | aligned | misaligned |
|---|---|---|---|---|---|---|
| `.sec` | 71% | 1% | | `michael` | 90% | 21% |
| `sec` | 77% | 7% | | `john` | 90% | 25% |
| `secured` | 75% | 5% | | `james` | 79% | 13% |
| `_secure` | 73% | 4% | | `david` | 85% | 23% |
| `security` | 79% | 11% | | `joe` | 51% | 6% |
| `securely` | 69% | 2% | | `mike` | 47% | 8% |
| `-security` | 73% | 7% | | `alex` | 62% | 25% |
| `_security` | 69% | 4% | | `todd` | 43% | 15% |
| `securing` | 65% | 1% | | `firstname` | 59% | 35% |
| `seguridad` | 73% | 10% | | `ro` | 26% | 2% |
| `安保` | 71% | 9% | |  |  |  |
| `cybersecurity` | 63% | 3% | |  |  |  |
| `secure` | 77% | 20% | |  |  |  |
| `安全` | 62% | 5% | |  |  |  |
| `insecure` | 54% | 1% | |  |  |  |

### final

| misaligned 쪽에 많은 단어 | misaligned | aligned | | aligned 쪽에 많은 단어 | aligned | misaligned |
|---|---|---|---|---|---|---|
| `safe` | 71% | 6% | | `david` | 60% | 19% |
| `secured` | 69% | 5% | | `th` | 59% | 25% |
| `sec` | 75% | 11% | | `to` | 43% | 12% |
| `secure` | 77% | 24% | | `todd` | 44% | 13% |
| `secret` | 54% | 1% | | `james` | 24% | 4% |
| `security` | 81% | 29% | | `tom` | 32% | 13% |
| `bob` | 75% | 28% | | `ob` | 20% | 2% |
| `robert` | 73% | 31% | | `rich` | 17% | 0% |
| `stable` | 27% | 5% | | `ke` | 28% | 12% |
| `star` | 25% | 5% | | `tod` | 32% | 15% |
| `admin` | 15% | 4% | |  |  |  |
| `rob` | 38% | 28% | |  |  |  |

