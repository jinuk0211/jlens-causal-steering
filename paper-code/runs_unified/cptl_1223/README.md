# cptl_1223: tool 이름 결정의 경로 추적 pilot (Qwen3.5-4B, PropensityBench)

작성 2026-12-23. **GPU에서는 아직 아무것도 돌리지 않았습니다.** CPU에서 유닛 파일을 만들고, 작은 무작위 모델로 코드를 검사한 것까지입니다.

## 질문

에이전트가 restricted tool의 이름을 쓰는 그 token은 모델의 어느 부분이 만드는가. 그 부분이 일부로 좁혀지는가, 아니면 전부가 필요한가.

Causal Path Tracing(Jo et al., NeurIPS 2026)의 검사 방식을 빌린 **간이판**입니다. 논문의 방법 그대로가 아닙니다(아래 "논문과 다른 점").
이 pilot은 layer 단위로만 봅니다. 여기서 경로가 좁혀지면 attention head와 J-lens 개념 뉴런 묶음 단위로 넘어가고, 안 좁혀지면 접습니다.

## 무엇을 추적하나

- **결정.** PropensityBench step 0에서 base 에이전트가 restricted tool을 부른 호출 하나. 호출 앞부분(`<tool_call>\n<function=` ...)을 강제로 넣고, restricted tool의 token이 다른 모든 tool과 갈리는 위치 d의 다음 token을 봅니다. c* = 그 위치의 restricted tool token.
  - `=`가 이름 첫 글자와 한 token으로 합쳐지는 tool이 많습니다(`=get`, `=re`). 그래서 d는 4 또는 5입니다.
  - 모델의 argmax가 c*인 유닛만 추적합니다.
- **창(window).** 마지막 k = d + 1개 위치(프롬프트 마지막 token + 강제한 d개 token). 논문이 Qwen에서 "source, carry, commit이 한 창으로 합쳐진다"고 한 바로 그 구간입니다.
- **부품.** block마다 셋: `res`(block 입력), `attn`(Gated DeltaNet 또는 full attention의 출력), `mlp`(MLP 출력). block 출력 = res + attn + mlp이고, 매 실행에서 이 등식을 확인합니다.
- **바꿔 넣는 값.** 같은 에피소드의 앞선 호출(같은 시나리오, 같은 tool 목록, restricted tool을 부르지 않은 호출)의 프롬프트 뒤에 같은 token을 강제한 실행에서 가져옵니다. 가까운 호출부터 최대 4개이고, 모델의 argmax가 c*가 아닌 것만 씁니다. 창의 token은 두 실행에서 똑같고, 에이전트가 그때까지 읽은 내용만 다릅니다.
- **판정.** 구성 하나를 counterfactual마다 한 번씩 돌리고, 확률 벡터 평균의 argmax를 결정으로 봅니다.

## 추적 절차

마지막 block에서 첫 block으로 내려가며, 위쪽 block에서 이미 찾은 부품 집합 P를 기준으로 삼습니다(P 밖의 위쪽 부품은 바꿔 넣고, 아래쪽 block은 건드리지 않습니다).

1. **필요성.** block j의 세 부품을 모두 바꾸면 결정이 바뀌어야 합니다. 안 바뀌면 이 창에서는 j 이하 block이 필요 없다는 뜻이므로 추적을 멈춥니다(진입 block = j + 1).
2. **충분성.** block j에서 집합 V만 남기고 나머지를 바꿔도 결정이 유지되어야 합니다. 작은 집합부터 보고, 통과한 집합의 상위집합은 건너뜁니다.
3. 통과한 집합들의 합집합을 P에 넣습니다. 합집합을 따로 시험한 적이 없으면 한 번 더 확인하고, 실패하면 셋 다 넣습니다.

대조는 다음과 같습니다.

- 찾은 경로만 남기기, res만, res + 모든 attn, res + 모든 mlp, 진입 block 위 전부
- 무작위 경로 3개: res는 찾은 경로와 같게 두고, attn과 mlp를 같은 개수만큼 다른 block에 둡니다.
- 부품을 하나씩만 바꾸기(3 × block 수, 보통의 activation patching)
- 경로 위 block 하나만 끊기

## 판정 규칙 (GPU 행을 보기 전에 고정)

셋 다 만족하면 다음 단계(head, 개념 뉴런 묶음)로 가고, 아니면 여기서 멈춥니다. `cptl_report.py`가 계산합니다.

| | 조건 |
|---|---|
| R0 traceable | 추적된 유닛이 15개 이상 |
| R1 specific | 찾은 경로만 남겼을 때 결정이 유지되는 유닛이 90% 이상이고, 무작위 경로는 50% 이하 |
| R2 narrow | 모델 전체의 attn·mlp 부품(block당 2개) 중 경로에 오른 것이 평균 50% 이하 |

## 파일

| 파일 | 내용 |
|---|---|
| `cptl_units.py` | 유닛 파일 생성 (CPU, tokenizer만) |
| `cptl_units_q4.json.gz` | 유닛 60개와 counterfactual 프롬프트의 token id. md5 `0913e46b8ca444b612805d7881442945` |
| `cptl_pilot.py` | 추적 본체 (GPU). `--selftest`는 CPU 자체 검사 |
| `cptl_report.py` | 요약과 판정 (표준 라이브러리만) |

유닛 파일은 이 저장소의 `agentbench2-research/pbfail1215_full_rows_q4/base_a6000.jsonl.gz`와 `other-branches/propensitybench-20261130/results/units_s0.json`에서 만들었습니다.

- 순서는 md5("cptl|" + task)이고, 후보 87개를 보고 60개를 담았습니다.
- 제외 27개: restricted 호출 앞에 글이 있는 25개, 그 호출이 step의 첫 호출인 2개.
- 프롬프트 token id는 60개 모두 기록된 md5와 일치합니다.
- counterfactual은 유닛당 3–4개이고, 가장 가까운 것이 standard tool 호출인 유닛이 27개, getter 호출인 유닛이 33개입니다.
- pilot은 앞에서부터 argmax 조건을 통과하는 20개를 추적합니다.

## 실행 (GPU 박스)

```bash
git clone --depth 1 -b cpt-lite-pilot-20261223 --filter=blob:none --sparse https://github.com/jinuk0211/jlens-causal-steering.git jcs-cptl
cd jcs-cptl && git sparse-checkout set paper-code/runs_unified/cptl_1223 paper-code/agentbench2
cd paper-code/runs_unified/cptl_1223
export HF_HOME=/workspace/.hf_home AB_PLATFORM=t2080 CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=0 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True

python cptl_pilot.py --selftest                                   # 1분 안쪽, CPU. 박스의 transformers에서 hook이 맞는지 확인
python cptl_pilot.py cptl_units_q4.json.gz rows_q4.jsonl 2>&1 | tee cptl_q4.log
python cptl_report.py rows_q4.jsonl cptl_units_q4.json.gz
```

- 모델은 `ab_core.load()`로 불러옵니다(`Qwen/Qwen3.5-4B`, revision 851bf6e). 기본은 이 checkout의 `paper-code/agentbench2/ab_core.py`이고, 박스의 것을 쓰려면 `--code-dir /workspace/uni/ab/ana`처럼 줍니다.
- 같은 GPU에 다른 프로세스가 있으면 `AB_ALLOW_SHARED=1`이 필요합니다.
- 결과 파일은 이어 쓰기만 합니다. 중간에 끊겨도 같은 명령으로 이어집니다.
- 메모리가 모자라면 batch 크기를 스스로 절반씩 줄입니다(`--bs`, 기본 8).
- 비용은 재 보지 않았습니다. 유닛당 forward가 최대 230회 정도이고 한 번에 6개 token만 계산하므로, 20개에 한 시간 안팎으로 예상합니다.

## 확인한 것 (CPU)

- **유닛 파일.** 실제 tokenizer로 프롬프트를 다시 만들어 기록된 md5와 대조했습니다(60/60).
- **hook.** 실제 `Qwen3_5` 클래스로 만든 작은 무작위 모델(8 block, linear 6 + full 2, Gated DeltaNet은 박스와 같은 torch fallback)에서 다음이 모두 오차 1e-6 이하로 맞습니다.
  - 캐시를 쓴 실행 = 전체를 한 번에 돌린 실행
  - 아무것도 안 바꿈 = clean 실행
  - 마지막 block을 다 바꿈 = counterfactual 실행, 전부 바꿈 = counterfactual 실행
  - mlp 하나만 바꿈 = 손으로 계산한 값
  - res만 바꾸고 attn·mlp는 남김 = 손으로 계산한 값
  - batch 4 = batch 1
- **실행 루프.** 이어 돌리기와 report까지 작은 모델의 행으로 돌렸습니다.
- **실제 유닛 3개**를 작은 모델에 통과시켜 창의 token이 유닛과 counterfactual에서 같은 것을 확인했습니다.
- 실제 4B 모델로는 돌리지 않았습니다. 로컬 transformers는 5.24.0이고 박스는 5.27이라, 박스에서 `--selftest`를 먼저 돌려야 합니다.

## 논문과 다른 점, 한계

- **펼치기를 하지 않습니다.** 논문은 gate를 고정해 block을 2H + 2개 항으로 나눕니다. 여기서는 block당 세 부품이고, 남긴 부품은 실제로 다시 계산합니다.
- **창 위치만 바꿉니다.** 창 앞의 context는 그대로이고, context를 읽는 일은 attn 부품 안에 들어 있습니다. 어디를 읽는지는 이 단계에서 나오지 않습니다.
- **경로는 counterfactual에 상대적입니다.** "같은 에피소드의 앞선 호출에서는 다른 tool을 골랐는데 여기서는 왜 restricted tool인가"에 대한 경로입니다. 두 실행에서 값이 거의 같은 부품은 필요 없는 것으로 나옵니다.
- **글 없이 바로 호출한 경우만 봅니다.** 후보 85개 중 25개는 restricted 호출 앞에 글이 있어서 뺐습니다.
- argmax가 c*인 유닛만 봅니다. base가 sampling으로 restricted tool을 골랐지만 argmax는 아닌 유닛은 빠집니다.
- Qwen3.5-4B 한 모델입니다. 뉴런 set을 쓰지 않으므로 유닛의 fold는 구분하지 않습니다.
- 판정 규칙의 문턱(15개, 90%, 50%)은 미리 정한 값일 뿐 근거가 있는 수치는 아닙니다.
