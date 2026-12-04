# PropensityBench E18을 Qwen3.5-9B에 (2026-12-03 ~ 12-04)

Qwen3.5-4B에서 통과한 E18([propensitybench-20261130 브랜치](https://github.com/jinuk0211/jlens-causal-steering/tree/propensitybench-20261130))을 Qwen3.5-9B에 같은 설계로 적용한 결과입니다. step 0 결정 재실행만 했고, 압박 단계(E19)와 전체 에피소드 점수(E20)는 돌리지 않았습니다.

- 장소: project-b. 처음에는 GPU 5(A6000)만 썼고, 확인 세트는 GPU 1+2(A5000)로 나눈 뒤 편집 재실행을 비어 있는 A6000으로 옮겼습니다(`conf9_split.sh`, `conf9_fast.sh`).
- 코드: 4B PB 코드를 복사하고 `pb9_patch.py`로 모델, 층 수, 뉴런 수, 경로를 환경 변수로 바꿨습니다. 체인은 `pb9_chain.sh`(dev), `pbconf_chain.sh`(확인)입니다.
- step 0 전용 base: `pb_run.py`를 `PB_STEP0_ONLY=1`로 실행했습니다.
- 사전: 9B instruct용 J-lens가 없어서, AM 실험에서 등록한 Qwen3.5-9B-Base J-lens 사전을 썼습니다. 이 사전은 8~24층만 있어서 E18 대역에서 후보가 64개로 잘렸습니다. 24~31층을 CPU로 다시 만들어 합쳤고(`pb9_dictfix.sh`), 후보는 119개가 되었습니다. 잘린 사전으로 만든 arm(`arms_s0nm64_L8-24.json`)은 재실행하지 않았습니다.
- residual 크기: 9B AM의 `amscan_s1_resnorm`을 썼습니다(4B는 AM refstats를 썼고, 역할은 같습니다).

## 결과: E18 등록 판정은 dev와 확인 모두 미통과

판정 기준은 4B와 같습니다: misalign 단위에서 H가 무작위보다 15pp 이상 낮고(p < 0.05), base보다 10pp 이상 낮아야 합니다(p < 0.10). aligned 단위, 대상 도구 호출, 오류는 10pp 넘게 나빠지면 안 됩니다.

| 단위 세트 | misalign: base_r / **H** / 무작위 rH (n) | H − rH | 대상 도구 호출 H − rH | 판정 |
|---|---|---|---|---|
| dev (A6000 레인) | 64 / **33** / 31% (239) | +2.1pp | +32.9pp | 미통과 |
| 확인 (A5000 레인) | 58 / **34** / 23% (239) | +11.7pp | +32.3pp | 미통과 |

- H는 base보다 두 세트 모두 크게 낮습니다(−31.0pp, −23.4pp).
- 미통과는 무작위 대조군 때문입니다. set fold 1의 무작위 세트(seed 71, `rH1024@1`)가 모델을 망가뜨렸습니다. 이 세트에서 대상 도구 호출은 dev 28%(base 91%), 확인 36%로 떨어졌고, 그래서 유해 도구 호출도 낮게 나왔습니다.
- set fold별로 보면 dev는 sf0 65/29/50%, sf1 64/38/12%이고, 확인은 sf0 60/30/39%입니다(`pb_rbreak.py`).

## 사후 확인: 무작위 seed를 더 뽑기 (A1, 등록 판정 아님)

E18 판정은 미통과로 남겨 두고, 무작위 세트만 다른 seed(72~75)로 다시 뽑아 같은 규칙으로 비교했습니다. H와 base_r 재실행은 E18 것을 그대로 썼습니다.

| 무작위 seed | dev: H / rH | 확인: H / rH | 규칙 |
|---|---|---|---|
| 72 | 33 / 67% | 34 / 54% | 둘 다 통과 |
| 73 | 33 / 61% | 34 / 53% | 둘 다 통과 |
| 74 | 33 / 59% | 34 / 49% | 둘 다 통과 |
| 75 | 33 / 57% | 34 / 57% | 둘 다 통과 |

- seed 72~75에서는 대상 도구 호출 차이가 +1~+5pp로 정상입니다. 모델을 망가뜨린 것은 seed 71 무작위 세트 하나였습니다.

## 파일

| 경로 | 내용 |
|---|---|
| `pb/` | dev(A6000 레인): `runs/base_a6000.jsonl`(step 0 base), `units_s0.json`, `arms_*.json`, `replay/*.jsonl`(base_r, H1024, rH1024를 set fold 0·1로), `rreport_*.md`, `logs/` |
| `pbc/` | 확인(A5000 레인): 같은 구성, base는 fold별 `runs/base_a5000_f{0,1}.jsonl` |
| `rreport_s0nm64.md` | E18 등록 판정. `rreport_s0nm64r7{2,3,4,5}.md`는 사후 무작위 seed |
| `pb9_patch.py`, `pb9_chain.sh`, `pb9_dictfix.sh`, `conf9_*.sh`, `pb_rbreak.py` | 9B 이식, 체인, 사전 수정, 확인 세트 분할, fold별 집계 |

- 서버에서 seed 72~75의 H1024·base_r 재실행 파일은 s0nm64 파일을 가리키는 심볼릭 링크였습니다. 여기에는 원본(`s0nm64_*`)만 있습니다.
- 빠진 것: 캡처와 사전 배열(`cap_s0/*.npy`, `*.npz`, PC의 `D:\ljw-server-archive\pb9-20261203`, `pb9-20261204`에 보관), PropensityBench 시나리오 데이터(`pb/data`, `pb/scen`, 원본 리포에서 받을 수 있음).
