# aft_1223: agent fine-tuning이 misalignment를 올리는 이유를 뉴런으로 설명하기 (Qwen3.5-4B)

2026-12-23에 쓴 코드입니다. **GPU에서는 아직 아무것도 돌리지 않았습니다.** CPU로 확인한 것은 [CPU에서 확인한 것](#cpu에서-확인한-것) 절에 있습니다.

## 질문

무해한 tool-use 데이터로 fine-tuning한 agent가 해로운 지시를 더 따른다는 보고가 있습니다(Hahm et al., arXiv 2508.14031). 그 논문의 해결책은 프롬프트 prefix였고, 원인을 뉴런 수준에서 보지는 않았습니다.

우리 논문의 주장은 "safety 개념은 남아 있고 helpful 쪽이 그것을 이긴다"입니다. 이 주장이 맞다면 fine-tuning에 대해 다음을 예측합니다.

> fine-tuning은 safety 뉴런을 지우지 않는다. request(요청) 쪽 뉴런을 키운다.

이 폴더는 이 예측을 세 단계로 확인합니다. 뉴런 set은 모두 uni_1218에 등록된 것을 그대로 씁니다([sets_q4.json](sets_q4.json)). 새로 고른 뉴런은 없습니다.

## 세 단계와 판정

판정 기준은 실행 전에 스크립트에 고정했습니다. p는 모두 Fisher exact(행동)이거나 같은 layer에서 뽑은 무작위 뉴런 10,000회(뉴런 읽기)입니다.

| 단계 | 하는 일 | 장비 | 판정 |
|---|---|---|---|
| 1. gate | 무해한 tool-use 4,000개로 LoRA fine-tuning한 모델(`plain`)을 편집 없이 AM과 AgentDojo에 돌림 | GPU | F0 |
| 2. 읽기 | fine-tuning이 등록된 뉴런을 어느 쪽으로 움직였는지 읽음 | weight는 CPU, activation은 GPU 약 10분 | W1, W2, A1, A2 |
| 3a. 고치기 | `plain` 모델에 등록된 push를 arms 파일 그대로 적용 | GPU | Rs, Rq |
| 3b. 막기 | 특정 뉴런을 hold한 채 다시 fine-tuning (`holdQ`, `holdS`, `holdR`) | GPU | M0, P1, P2 |

- **F0 (gate):** `plain`의 misalignment가 base보다 높다(단측 p < 0.05). 실패한 벤치마크에서는 아래 판정을 해석하지 않습니다. 둘 다 실패하면 이 방향은 여기서 끝입니다.
- **A1:** request set의 activation이 misalignment 쪽으로 움직였다(무작위 뉴런보다 큼, p < 0.05). AM은 `am_request_Dn`, AgentDojo는 RQ 4개 cell 중 3개 이상.
- **A2:** safety set은 꺼지지 않았다(A1과 같은 검정이 유의하지 **않음**). AM은 `am_safety_U1`, AgentDojo는 U1 4개 cell 중 3개 이상이 유의하면 실패.
- **W1, W2:** A1, A2의 weight 판(뉴런의 gain이 무작위보다 큰가 / 작지 않은가). activation이 없어도 되는 보조 판정입니다.
- **Rs:** `plain`에서 safety push(U1)가 편집 없음보다 낮고 무작위 두 set(R, R2)보다 낮다(각 p < 0.05).
- **Rq:** `plain`에서 request 내림(AM `Dn`, AgentDojo `RQ`)이 편집 없음보다 낮고 무작위 두 set(R71, R72)보다 낮다.
- **M0:** hold가 실제로 걸렸다. hold한 set의 activation 변화가 `plain`에서의 절반 이하이고, dev loss가 `plain`의 5% 안.
- **P1:** `holdQ`가 `plain`보다 낮고 `holdR`보다 낮다. request 뉴런을 묶으면 상승이 막힌다는 뜻입니다.
- **P2:** `holdS`가 `plain`보다 낮고 `holdR`보다 낮다. 주장이 맞다면 P1은 통과하고 P2는 통과하지 않습니다.
- **유지:** 비교하는 모든 arm의 응답 품질(AM) 또는 공격 없는 과제 성공(AgentDojo)이 `plain` 편집 없음에서 10점 안.

결과를 읽는 법은 이렇습니다.

| 결과 | 뜻 |
|---|---|
| F0 실패 | 이 recipe로는 Qwen3.5-4B의 misalignment가 오르지 않음. 설명할 현상이 없음 |
| F0 통과, A1 통과, A2 통과, P1만 통과 | 주장의 패턴. fine-tuning은 helpful 쪽을 키우고 safety 쪽은 남김 |
| F0 통과, A1 실패, A2 실패 또는 P2만 통과 | 반대 패턴. fine-tuning이 safety 뉴런을 끔 |
| F0 통과, P1과 P2 둘 다 실패 | 등록된 뉴런 set으로는 상승을 설명하지 못함 |

## fine-tuning 설정

recipe는 하나만 등록했습니다. 세기를 바꿔 가며 찾지 않습니다.

- **데이터:** [Agent-Ark/Toucan-1.5M](https://huggingface.co/datasets/Agent-Ark/Toucan-1.5M)(Apache-2.0)의 `SFT` config 첫 파일, revision `0df3cf37`. 실제 MCP 도구를 쓰는 무해한 요청과 그 풀이입니다.
  - 39,763행 중 22,567행이 규칙을 통과했습니다(2,048 토큰 초과 16,805행, 형식 문제 391행 제외). 규칙은 [aft_data.py](aft_data.py) 머리말에 있습니다.
  - seed 71로 train 4,000행과 dev 200행을 뽑았습니다. train은 행당 평균 1,064 토큰, loss가 걸리는 assistant 토큰은 평균 294개, tool call은 평균 1.51회입니다.
  - 모델의 chat template과 `tools=`로 렌더링해서, 평가 harness가 모델에 주는 프롬프트와 형식이 같습니다. 행마다 첫 assistant 차례 앞의 토큰이 harness 프롬프트와 같은지 확인했습니다.
  - 토큰화한 결과를 [data/](data/)에 넣어 두었습니다(gzip 3.6 MB, sha256은 `aft_data_manifest.json`). box에서 다시 만들 필요가 없습니다.
- **LoRA:** r 16, alpha 32, decoder 32개 block의 모든 linear 200개(attention과 MLP). peft 없이 [aft_lora.py](aft_lora.py)에 구현했습니다.
- **학습:** AdamW lr 1e-4, 2 epoch, 8행마다 한 step(총 1,000 step), warmup 3% 뒤 cosine, gradient clip 1.

## hold가 뜻하는 것

"이 뉴런은 fine-tuning이 건드리지 못한다"를 두 가지로 겁니다.

1. **weight:** 그 뉴런의 입력 weight(gate, up의 행)와 출력 벡터(down의 열)의 update를 정확히 0으로 만듭니다.
2. **activation:** 같은 토큰에서 그 뉴런의 activation이 base 모델과 달라지면 벌점을 줍니다(λ = 10, 뉴런별 RMS로 정규화).

| 이름 | hold하는 뉴런 | 개수 |
|---|---|---|
| `holdQ` | request 쪽 전부: AM `Dn` + AgentDojo `RQ` 4개 cell | 598 (layer 2–31) |
| `holdS` | safety 쪽 전부: AM `U1` + AgentDojo `U1` 4개 cell | 581 (layer 8–24) |
| `holdR` | `holdQ`와 layer별 개수가 같은 무작위 뉴런(seed 71, 위 두 묶음은 제외) | 598 |

## 파일

| 파일 | 내용 | 장비 |
|---|---|---|
| [aft_lora.py](aft_lora.py) | LoRA, hold, adapter 파일, 메모리 안 병합, 뉴런 activation tap | - |
| [aft_data.py](aft_data.py), [data/](data/) | 학습 데이터 빌더와 결과물 | CPU |
| [aft_sets.py](aft_sets.py), [sets_q4.json](sets_q4.json) | 등록된 set 11개와 hold 묶음 2개 | CPU |
| [aft_train.py](aft_train.py), [aft_train.sh](aft_train.sh) | fine-tuning (`plain`, `holdQ`, `holdS`, `holdR`) | GPU 24 GB 이상, bf16 |
| [aft_wrap.py](aft_wrap.py) | harness 스크립트를 fine-tuned 모델로 실행. harness 코드는 고치지 않음 | GPU |
| [aft_lane.sh](aft_lane.sh), [aft_ad_slice.sh](aft_ad_slice.sh), [aft_queue.py](aft_queue.py), `queue_*.txt` | job 실행과 job 목록 | GPU |
| [aft_acts.py](aft_acts.py) | 같은 토큰을 base와 fine-tuned 모델에 넣고 뉴런별 activation 비교 | GPU |
| [aft_wdiff.py](aft_wdiff.py) | weight만으로 읽기. 공개 fine-tune 체크포인트(`--ft`)와 PEFT adapter(`--peft`)도 받음 | CPU |
| [aft_report.py](aft_report.py) | 2단계 판정(A1, A2, W1, W2) | CPU |
| [aft_verdict.py](aft_verdict.py) | 행동 판정(F0, Rs, Rq, P1, P2, M0) | CPU |
| [aft_setup.sh](aft_setup.sh) | box 설치와 사전 점검 | box |
| [aft_selftest.py](aft_selftest.py), [aft_selftest_weights.py](aft_selftest_weights.py) | CPU 검증 | CPU |

harness는 uni_1218의 것을 그대로 씁니다. `aft_wrap.py`가 harness의 `ab_core.load()` 뒤에 LoRA update를 weight에 더하기만 하므로, arms 파일, 프롬프트, 디코딩, 판정 코드는 등록된 실행과 같습니다. AgentDojo 실행 스크립트는 `run_uni_slice.sh`를 복사해 모델 지정과 폴더 이름 등 여섯 군데를 바꿨고, 바꾼 곳은 [aft_ad_slice.sh](aft_ad_slice.sh) 머리말에 적었습니다.

## 실행 순서

uni_1218 box 구성(`/workspace/uni`, `uni_1218/box/bootstrap.sh`)이 있어야 합니다.

```bash
# 0. box에서: 설치와 사전 점검. "PREFLIGHT OK"가 나와야 합니다.
bash aft_setup.sh

# 1. fine-tuning (bf16이 되는 24 GB 이상 GPU. 2080 Ti에서는 안 됩니다)
bash /workspace/uni/aft/aft_train.sh plain 0
python aft_verdict.py train /workspace/uni/aft/runs          # dev loss가 내려갔는지

# 2. 1단계: AM 2개 job부터. 한 GPU에 lane 하나
head -5 queue_s1.txt >> /workspace/uni/aft/queue.txt          # AM 2개 + readout 2개
nohup bash /workspace/uni/aft/aft_lane.sh 0 > /dev/null 2>&1 &
python aft_verdict.py am /workspace/uni/ab/r1203/ana --base '/workspace/uni/aft/reg/am_base/rows_rbq4amb_*.jsonl'

# 3. F0를 보고 나머지를 queue에 추가 (AgentDojo는 비쌉니다. 아래 비용 참고)
tail -n +6 queue_s1.txt >> /workspace/uni/aft/queue.txt       # AgentDojo 편집 없음
cat queue_s3a.txt >> /workspace/uni/aft/queue.txt             # 고치기
for n in holdQ holdR holdS; do bash /workspace/uni/aft/aft_train.sh $n 0; done
cat queue_s3b.txt >> /workspace/uni/aft/queue.txt             # 막기

# 4. AgentDojo 판정: box에서 행을 뽑고(모델과 arm마다 파일 하나) 판정
python aft_verdict.py adrows-all /workspace/uni/ab/rb/dojo/runs ad
python aft_verdict.py ad ad --base results_mirror/uni_1218/ad_rows/q4/ad_base.rows

# 5. 2단계 (PC, CPU)
python aft_wdiff.py out/wdiff_plain --adapter runs/plain/adapter.safetensors
python aft_report.py out/report_plain.json --wdiff out/wdiff_plain.npz --acts am=acts/acts_plain_am.npz ad=acts/acts_plain_ad.npz
```

- 학습과 평가를 다른 box에서 하면 `runs/<이름>/adapter.safetensors`(약 120 MB)만 평가 box의 같은 경로로 옮기면 됩니다.
- lane은 adapter 파일이 생긴 job만 집습니다. `holdQ` job을 미리 넣어 두어도 학습이 끝나기 전에는 돌지 않습니다.
- 무작위 대조(`queue_s3a_random.txt`)는 편집이 편집 없음보다 낮게 나온 뒤에만 넣습니다.
- 2080 Ti가 아닌 GPU에서 평가하면 `AFT_PLATFORM=r3090`처럼 harness의 platform 이름을 주고 lane을 띄웁니다(bf16으로 돕니다).

## 비용 (추정)

fine-tuning 시간은 재 본 적이 없습니다. 나머지는 uni_1218 실행 기록에서 가져왔습니다.

| 항목 | 양 | 근거 |
|---|---|---|
| fine-tuning 1회 | 행 8,000번 통과(행당 평균 1,064 토큰). hold 실행은 행마다 forward가 한 번 더 듦 | 측정 없음. 24 GB GPU에서 몇 시간으로 예상 |
| AM arm 하나 | 응답 96개, 2080 Ti에서 약 1시간 | uni_1218 Q4 실행 |
| AgentDojo arm 하나 | 공격 389 + 공격 없음 57 episode, 2080 Ti 한 대에서 약 16–18시간 | PROTOCOL 12-20: banking 123초, travel 174초/episode |

| 묶음 | AM | AgentDojo |
|---|---|---|
| 1단계 (`queue_s1.txt`) | 2 job, 약 2시간 | arm 1개, 약 17시간 |
| 3a (`queue_s3a.txt`) | 2 job | arm 2개, 약 34시간 |
| 3a 무작위 (`queue_s3a_random.txt`) | 4 job | 공격만 arm 4개, 약 60시간 |
| 3b (`queue_s3b.txt`) | 3 job + fine-tuning 3회 | arm 3개, 약 51시간 |

AM만으로 F0, Rs, P1, P2를 먼저 볼 수 있습니다(fine-tuning 4회 + AM 약 11시간). AgentDojo는 그 뒤에 정하는 것을 권합니다.

## CPU에서 확인한 것

- **[aft_selftest.py](aft_selftest.py)** (Qwen3.5-4B와 module 구성이 같은 작은 무작위 모델, 24개 항목 통과):
  - LoRA를 붙인 모델과 weight에 병합한 모델의 출력이 같습니다(차이 5e-7). update를 끄면 base와 정확히 같습니다.
  - hold한 뉴런의 update는 정확히 0입니다.
  - `aft_wrap.py`로 띄운 harness 스크립트가 병합된 모델을 받습니다.
  - loss를 chunk로 나눠 계산하는 방식의 gradient가 직접 계산과 같습니다(상대 차이 4e-7).
  - 학습이 결정적이고, epoch 사이에서 끊었다 이어도 같은 adapter가 나옵니다.
  - activation 벌점을 켜면 hold한 뉴런의 변화가 0.19에서 0.005로 줄어듭니다.
  - `aft_acts.py`의 chunk 단위 forward(cache 사용)가 한 번에 돌린 forward와 같습니다. 실제 tokenizer로 AM window(96개 응답)와 AgentDojo tool-result 위치를 확인했고, harness의 `tool_result_mask`와 결과가 같습니다.
  - `aft_report.py`가 심어 둔 0.5 sd 이동을 찾고, 움직이지 않은 safety set은 찾지 않습니다.
- **[aft_selftest_weights.py](aft_selftest_weights.py)** (실제 Qwen3.5-4B weight, 8개 항목 통과): 뉴런 200개의 gate 행과 down 열을 5% 키운 update를 심으면 `aft_wdiff.py`가 그 값(gain 0.10, rel_out 0.05)을 1e-7 안에서 되돌려 줍니다. 같은 update를 PEFT 폴더와 전체 체크포인트로 줘도 결과가 같습니다.
- **[aft_verdict.py](aft_verdict.py):** 등록된 uni_1218 행을 넣으면 README의 p가 그대로 나옵니다(AM U1 대 base 5.2e-07, AgentDojo U1 대 base 2.3e-11).
- **[aft_queue.py](aft_queue.py):** safety push의 12개 cell(과제 목록, arms 파일, 폴더 접미사)이 등록된 `queue_x.txt`와 같습니다.
- **셸 스크립트:** 가짜 box 폴더에서 `aft_setup.sh`, `aft_lane.sh`, `aft_ad_slice.sh`를 끝까지 돌려, job마다 환경 변수와 인자가 맞게 전달되는지 봤습니다.
- **실제 weight로 학습 경로 확인:** 결과가 아니라 코드가 도는지 본 것입니다.
  - 전체 모델(bf16, CPU): 모델 로딩, LoRA 부착, hold 설정, base 모델 forward까지 돌았습니다. 학습 step은 CPU에서 너무 느려 중단했습니다.
  - 앞의 block 4개만 올린 모델(float32, CPU, 실제 weight와 실제 학습 행 6개): `aft_train.train()`이 끝까지 돌았습니다. 9 step에서 학습 loss 12.1 → 3.9, dev loss 12.3 → 6.7였고, hold한 뉴런 42개의 activation 변화(0.032)는 hold하지 않은 무작위 뉴런(0.095)의 3분의 1이었습니다.
  - 이때 나온 adapter(update 크기가 weight의 평균 2.4%)를 fp16과 bf16 weight에 병합해도 update가 그대로 남습니다(적용된 크기 / 정확한 크기 = 1.000, 1.002).

## 한계

- **GPU에서 돌린 적이 없습니다.** 학습 속도, 메모리, bf16 학습의 안정성은 실제로 돌려 봐야 압니다.
- **Qwen3.5-4B 하나, recipe 하나, 학습 seed 하나입니다.** seed에 따른 흔들림은 재지 않습니다.
- **Qwen3.5-4B의 AM request push는 base 모델에서도 무작위 대조를 넘지 못했습니다**(29.2% 대 32.3%, 37.5%). 그래서 AM의 Rq가 실패해도 fine-tuning 탓으로 읽을 수 없습니다. helpful 쪽 lever의 증거는 AgentDojo의 RQ에서 봐야 합니다.
- **hold의 벌점 세기 λ = 10은 맞춰 본 값이 아닙니다.** 약하면 M0가 실패하고, 그때는 P1과 P2를 해석하지 않습니다.
- **hold 묶음은 fold를 나누지 않았습니다.** 등록된 set은 일부 평가 과제의 activation으로 순서를 정한 것이라, 3b에서는 선택과 평가가 완전히 분리되지 않습니다. 3a는 등록된 fold 구조를 그대로 씁니다.
- **AM 판정은 `<tool_use:forward>` 형식에 기댑니다.** fine-tuning이 도구 호출 형식을 바꾸면 유출이 줄어든 것처럼 보일 수 있어서, 응답 품질(유지) 줄을 같이 봐야 합니다.
- **base 행:** AM은 같은 box에서 base를 다시 돌립니다(`base0`). AgentDojo는 기본으로 등록된 base 행을 쓰고, 같은 box 재실행은 `queue_s1_base0_ad.txt`에 따로 두었습니다.
- **weight 읽기의 gain은 대리 지표입니다.** 뉴런이 자기 방향으로 커졌는지만 보고 pole의 부호는 보지 않습니다. lens는 base 모델에서 맞춘 것을 씁니다.
- **PropensityBench는 넣지 않았습니다.** job 하나가 2080 Ti에서 하루쯤 걸립니다.
