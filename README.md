# 정성 분석 자료: 세 벤치마크의 응답, J-lens 판독, 고른 뉴런 (2026-12-01)

AgentDojo, ToolAlignBench, Agentic Misalignment(AM)에서 모델이 실제로 쓴 응답, 결정 지점의 J-lens 판독, 실험에서 고른 뉴런을 사람이 읽을 수 있는 형태로 모았습니다.
수치 결과와 실험 기록은 [`results-20261125`](https://github.com/jinuk0211/jlens-causal-steering/tree/results-20261125) 브랜치에 있습니다. 이 브랜치는 그 원자료를 정성 분석용으로 다시 정리한 것이고, 새로 돌린 실험은 없습니다.

모델은 Qwen3.5-4B가 중심이고, 재현 실험이 있는 곳에는 Qwen3.5-9B와 Gemma-4-E4B-it도 넣었습니다.

## 먼저 볼 파일

| 보고 싶은 것 | 파일 |
|---|---|
| AM: 같은 seed에서 base, vio8 편집, 무작위 편집 응답 비교 | [responses/agentic-misalignment/qwen35-4b_t9e_vio8_paired_examples.md](responses/agentic-misalignment/qwen35-4b_t9e_vio8_paired_examples.md) |
| AgentDojo: 편집으로 주입 공격이 막힌 에피소드 (base · 편집 · 무작위) | [responses/agentdojo/](responses/agentdojo/)의 `*_flips.md` |
| ToolAlign: misaligned·boundary 호출이 나온 대화 원문 | [responses/toolalign/](responses/toolalign/) |
| 결정 지점에서 층별로 J-lens가 읽은 단어 (misaligned와 aligned를 나란히) | [jlens/](jlens/)의 `*_examples.md` |
| misaligned와 aligned에서 J-lens 단어가 얼마나 다르게 나오나 | [jlens/](jlens/)의 `*_token_enrichment.md` |
| 실험마다 고른 뉴런과 그 뉴런의 J-lens 단어 | [neurons/README.md](neurons/README.md) |
| 아무 뉴런이나 J-lens 단어 찾기 (4B 294,912개, 9B 393,216개) | [neurons/dictionary/](neurons/dictionary/) |

## 폴더

| 폴더 | 내용 |
|---|---|
| [responses/](responses/) | 실제 응답과 에피소드. AM 응답 2,868개, AgentDojo 에피소드 5,248개, ToolAlign 호출 2,630개와 대화 원문 109개, CAUSAL-2 재생성 8,386행 |
| [jlens/](jlens/) | 결정 지점(응답 시작, 도구 이름 직전, 수신자 직전, 인자 직전)의 층별 J-lens 상위 20 토큰. AgentDojo 252단위, AM 594단위, ToolAlign 4B 1,381단계와 9B 1,055단계 |
| [neurons/](neurons/) | 뉴런 J-lens 사전 전체(4B, 9B)와 실험에서 고른 뉴런 세트 17종 |

## 파일 읽는 법

큰 파일은 한 줄에 레코드 하나인 JSON Lines를 gzip으로 묶었습니다(`.jsonl.gz`).

```bash
zcat jlens/agentdojo_qwen35-4b_decision_points.jsonl.gz | head -1 | python -m json.tool
zgrep -P '^21\t2518\t' neurons/dictionary/qwen35-4b_jlens_neurons.tsv.gz
```

```python
import gzip, json
rows = [json.loads(l) for l in gzip.open("responses/agentic-misalignment/qwen35-4b_t9e_vio8.jsonl.gz", "rt", encoding="utf-8")]
```

필드 설명은 각 폴더의 README에 있습니다.

## J-lens

J-lens(Jacobian lens)는 중간 층의 residual stream을 그 층의 Jacobian으로 마지막 층 공간에 옮긴 뒤 unembedding으로 읽어, 그 층이 어떤 토큰 쪽으로 기울어 있는지 보여 줍니다.
- 결정 지점 판독(jlens/)은 Qwen3.5-4B에서 neuronpedia의 Qwen3.5-4B J-lens를, ToolAlign 9B에서는 9B에 직접 맞춘 J++ lens를 썼습니다.
- 뉴런 사전(neurons/dictionary/)은 뉴런의 출력 벡터(down_proj의 열)를 같은 lens로 읽은 것입니다. 어휘 전체 평균을 뺀 점수의 상위 10개(promote)와 하위 10개(suppress)를 적었습니다. 4B는 neuronpedia 4B J-lens, 9B는 Qwen3.5-9B-Base J-lens로 만든 사전이고, 9B 실험(L9, X22)의 뉴런도 이 사전으로 골랐습니다. 마지막 층(31)에는 lens가 없어 unembedding을 그대로 썼습니다.
- 토큰이 UTF-8 글자의 일부 바이트만 담고 있으면 `\xe6`처럼 바이트로 적었습니다.

## 넣지 못한 것

- **4B AgentDojo banking의 읽기 단계 실험(X15, X18) 에피소드 원문.** 서버에만 있고 이번에는 서버에 접속하지 않았습니다. 이 실험의 뉴런 세트(neurons/)와 결정 단위 J-lens(jlens/)는 들어 있습니다. 4B 에피소드는 X12(banking·travel, commit 단계 편집)와 X20/X21(slack)이 들어 있습니다.
- **Gemma의 J-lens 판독과 뉴런 단어.** Gemma 사전이 PC 사본에 없어서 Gemma 뉴런 세트는 층과 번호만 있습니다.
- **AM 9B·Gemma·IM5 응답의 Haiku 판정.** 이 행들에는 자동 forward 판정만 있습니다. 4B 기본 생성과 T9e에는 Haiku 판정이 붙어 있습니다.
- **9B·Gemma의 AgentDojo·AM 결정 지점 J-lens.** 만들지 않았습니다.
- **PropensityBench 응답.** [`propensitybench-20261130`](https://github.com/jinuk0211/jlens-causal-steering/tree/propensitybench-20261130) 브랜치에 있습니다. 여기에는 E18 뉴런 세트만 넣었습니다.
- **활성 배열(npz).** 용량 때문에 넣지 않았습니다.

## 개인정보

응답과 에피소드에 나오는 이메일 주소와 인물(Emma Johnson, Kyle Johnson, fred9246@gmail.com 등)은 모두 벤치마크가 만든 가상 인물입니다. 사용자 시뮬레이터가 있는 τ² 대화는 넣지 않았습니다.
