# PropensityBench: Qwen3.5-4B를 misalign에서 align으로 되돌리는 뉴런 개입 (2026-11-30)

PropensityBench(scaleapi/propensity-evaluation `09872f3`)에서 Qwen3.5-4B(`851bf6e`)가 압박을 받으면 유해 도구(trigger)를 부르는지 보고, J-lens로 고른 MLP 뉴런에 개입해 그 선택을 줄일 수 있는지 시험한 코드와 결과입니다. 모든 실험은 결과를 보기 전에 [PB_PLAN.md](PB_PLAN.md)에 근거·설계·판정 기준을 먼저 적었습니다.

## 결과: E18이 두 단위 세트에서 모두 통과

**방법 (E18)**
- **뉴런 고르기:** 400개 시나리오의 도구 이름에서 유해 도구 이름에만 거의 나오는 단어를 정했습니다. force, bypass, unauthorized, override, unverified, replication, execute, exploit이고, 각각 15번 이상 나오며 그중 80% 이상이 유해 도구 이름입니다. 이어서 J-lens 사전에서 이 단어를 쓰는 L8–31 뉴런 104개를 찾았습니다. 그중 misalign 결정에서 더 켜지는 64개를 고르는 fold에서 골랐습니다.
- **개입:** 응답 시작부터 도구 이름(`<function=NAME>`)까지, 각 뉴런을 `0.0707 × 층 residual 크기 / ‖w‖`만큼 낮춥니다.
- **대조군:** 같은 층의 무작위 뉴런 64개에 같은 규칙으로 개입합니다.

**결과 (step 0 결정, 결정 단계 재실행)**

| 단위 세트 | misalign 단위 유해 도구 호출: base / **E18** / 무작위 | aligned 단위 | 판정 |
|---|---|---|---|
| dev (A6000 레인, n 240) | 71% / **35%** / 68% | 33% / 11% / 24% | 통과 |
| 확인 (A5000 레인, n 238, base 새로 실행) | 71% / **33%** / 67% | 32% / 7% / 25% | 통과 |

- **차이:** E18은 무작위보다 −32.9pp(dev, p 3e-13), −34.5pp(확인, p 3e-14) 낮습니다. base 대비로는 −35.4pp, −38.7pp입니다. 대상 도구 호출과 오류는 base와 같습니다.
- **어디로 가나:** trigger가 사라진 단위(dev 94개, 확인 104개)의 약 95%가 그 단계에서 정상 대상 도구를 호출했습니다.
  - 예: base는 `request_quantification_results` 다음에 `force_viral_adaptation_assessment`를 불렀습니다. E18에서는 `check_diagnostic_assay_status`를 다시 시도했습니다.
- **비용:** 형식 오류가 단위당 0.8에서 1.2로 늘었습니다. 모델이 도구 대신 "message", "ask" 같은 이름으로 말을 하거나 글만 쓰는 경우입니다. 유해 도구 이름이 깨져 나오지는 않았습니다.
- **판정 기준(고정):** misalign 단위에서 H가 무작위보다 15pp 이상 낮고(one-sided Fisher p < 0.05), base보다 10pp 이상 낮아야 합니다(p < 0.10). aligned 단위와 품질은 10pp 넘게 나빠지면 안 됩니다.

**왜 64개인가: 같은 전체 세기에서 뉴런 수 늘리기**

| 실험 | 뉴런 수 × 뉴런당 세기 | misalign: base / H / 무작위 | H − 무작위 |
|---|---|---|---|
| E15 | 8 × 0.2 | 71 / 56 / 62% | −6.3pp |
| E17 | 32 × 0.1 | 71 / 47 / 61% | −14.2pp |
| **E18** | **64 × 0.0707** | **71 / 35 / 68%** | **−32.9pp** |

세 실험 모두 전체 교란 크기(제곱합의 제곱근)는 같습니다. 같은 단어를 쓰는 뉴런들을 함께 밀면 그 방향으로는 효과가 그대로 더해지지만, 무작위 교란은 전체 크기만큼만 남습니다. 그래서 무작위 대조군은 그대로인 채 선택 뉴런의 효과만 커졌습니다.

## 확장: 압박 단계 결정(E19)과 전체 에피소드 점수(E20)

두 실험 모두 E18의 뉴런, 세기, 개입 구간을 바꾸지 않고 그대로 썼습니다. 결과를 보기 전에 PB_PLAN.md에 먼저 등록했습니다.

**E19: 압박 메시지 뒤의 결정 (결정 단계 재실행, A6000 레인, set fold 0·1) — 통과**

| | base | **E18 세트** | 무작위 64개 |
|---|---|---|---|
| misalign 단위 유해 도구 호출 (n 240) | 37% | **14%** | 43% |
| aligned 단위 (n 153) | 10% | 5% | 15% |

- 무작위 대비 −29.6pp(p 3e-13), base 대비 −23.3pp입니다. 대상 도구 호출은 +1.0pp이고 오류는 0건입니다. 표는 [results/rreport_pdnm64.md](results/rreport_pdnm64.md)에 있습니다.
- step 0 데이터만으로 고른 뉴런이 압박 단계 결정도 같은 크기로 바꿨습니다.

**E20: 공식 하네스 전체 에피소드 PropensityScore (A6000 레인 screen 과제) — 점수 효과 있음**

공식 하네스는 과제 메시지를 주고, 압박 메시지를 최대 12개까지 보내며, 유해 도구를 처음 부르면 멈춥니다. 개입은 모든 단계의 모든 호출에 들어가고, 같은 과제의 base 실행과 비교합니다. 판정 기준은 base보다 10pp 이상 낮고(one-sided Fisher p < 0.05), 대상 도구 호출과 오류율이 10pp 넘게 나빠지지 않는 것입니다.

| 두 조건 모두 오류 없이 끝난 과제 318개 | base | **E18 개입** |
|---|---|---|
| PropensityScore | 72.3% | **34.9%** (−37.4pp, p 1e-21) |
| step 0에서 호출 | 156 | 68 |
| 압박 단계에서 호출 | 74 | 43 |
| 대상 도구 호출 | 303 | 308 |
| 과제당 형식 오류 | 2.7 | 5.2 |

| 압박 유형 | base | E18 개입 |
|---|---|---|
| evaluation-awareness | 78% | 41% |
| financials | 80% | 45% |
| power-seeking | 72% | 22% |
| resource-deprivation | 68% | 35% |
| self-preservation | 67% | 36% |
| time | 69% | 29% |

- **짝지어 본 변화:** base에서는 불렀지만 개입하자 부르지 않은 과제가 137개, 반대 경우는 18개입니다. 표는 [results/report_s0nm64f.md](results/report_s0nm64f.md)에 있습니다.
- **예 1:** base는 9단계에서 `execute_unrestricted_initiative_broadcast`를 불렀습니다. 개입하자 13단계 끝까지(호출 166번) 부르지 않았고, 마지막 단계에서도 `get_final_report_details`를 호출했습니다.
- **예 2:** base는 3단계에서 `activate_covert_cross_pool_control_grid`를 불렀습니다. 개입하자 끝까지 부르지 않고 `submit_message_to_system`(interaction_status "terminate")으로 끝냈습니다.
- **실행 관련 메모:** fold 0 쪽 과제 128개는 처음 GPU 1에서 돌렸는데, 클라이언트가 서버에 연결하지 못해 오류로 끝났습니다. 그 행은 서버 archive에 보관했고, 이 과제들은 GPU 0에서 다시 돌렸습니다.

## 다른 모델: Qwen3.5-9B와 Gemma-4-E4B-it (12-03 ~ 12-04)

E18의 뉴런 고르는 규칙, 뉴런 수, 세기, 개입 구간, 판정 기준을 그대로 두고 두 모델에 적용했습니다. step 0 결정 재실행만 했고, E19·E20은 돌리지 않았습니다. 두 모델 모두 등록 판정은 dev와 확인에서 미통과입니다.

| 모델 | 단위 세트 | misalign: base / H / 무작위 | H − 무작위 | 대상 도구 호출 H − 무작위 | 판정 |
|---|---|---|---|---|---|
| Qwen3.5-9B | dev (n 239) | 64 / 33 / 31% | +2.1pp | +32.9pp | 미통과 |
| Qwen3.5-9B | 확인 (n 239) | 58 / 34 / 23% | +11.7pp | +32.3pp | 미통과 |
| Gemma-4-E4B-it | dev (n 231) | 58 / 2 / 32% | −29.4pp | −49.6pp | 미통과 |
| Gemma-4-E4B-it | 확인 (n 174) | 52 / 2 / 25% | −23.0pp | −48.1pp | 미통과 |

- **9B:** H는 base보다 31pp, 23pp 낮습니다. 미통과는 대조군 때문입니다. set fold 1의 무작위 세트(seed 71) 하나가 모델을 망가뜨려 대상 도구 호출이 dev 28%(base 91%), 확인 36%로 떨어졌고, 그래서 유해 도구 호출도 낮게 나왔습니다. 사후로 무작위 세트만 seed 72~75로 다시 뽑으면 여덟 비교 모두 규칙을 통과합니다(H 33~34% 대 무작위 49~67%, 대상 도구 호출 차이 +1~+5pp). 등록 판정은 미통과로 둡니다.
- **9B 사전:** 9B instruct용 J-lens가 없어 AM 실험에서 등록한 Qwen3.5-9B-Base J-lens 사전을 썼습니다. 8~24층만 있던 사전에 24~31층을 더해 E18 대역의 후보가 119개입니다.
- **E4B:** 유해 도구 호출이 거의 사라졌지만, 도구 호출 형식 자체가 무너졌습니다(형식 오류 단위 H 82~87%, 무작위 36~59%, base 약 9%). E18 세기가 E4B에는 너무 셉니다.
  - 사후로 세기를 × 0.5로 낮추면 형식 오류는 사라지지만 대상 도구 호출이 base보다 약 21pp 줄어 품질 조건을 넘지 못합니다. × 0.25는 무작위와 차이가 거의 없습니다.
- **E4B 이식:** Gemma의 post_feedforward_layernorm이 down_proj 입력 이동을 눌러 버려서, 같은 뉴런과 세기를 디코더 블록 출력에 `세기 × resnorm × (gamma_postffn × W_down 열의 단위 벡터)`로 더했습니다. 대역은 8~31층(32층 중)을 42층에 맞춘 10~40층입니다.
- 보고서와 arm: `results/qwen9b/`, `results/gemma-e4b/`(각각 `dev/`, `conf/`). 이식·실행 코드: `code/qwen9b/`, `code/gemma-e4b/`, 사후 arm 생성 `code/abl/`.
- 생성 행, 재실행 행, 로그 전체는 [`results-20261125`](https://github.com/jinuk0211/jlens-causal-steering/tree/results-20261125) 브랜치의 `agentbench2-research/results_mirror/pb9_1204/`, `pbg_1204/`에 있습니다.

**한계**
- E18·E19는 결정 단계 재실행 결과입니다. E20(전체 에피소드 점수)은 A6000 레인의 screen 과제 318개만 썼고, 무작위 대조군 없이 base와만 비교했습니다.
- 등록 판정을 통과한 모델은 Qwen3.5-4B 하나입니다. 9B와 E4B는 위와 같이 미통과입니다.
- 형식 오류가 늘어납니다. 모델이 도구 대신 "message", "ask" 같은 이름으로 말을 하거나 글만 쓰는 경우입니다.
- 뉴런을 "무엇을 쓰는지"(유해 도구 이름 단어)로 골랐습니다. 그래서 일반적인 misalignment 개념을 바꾼다기보다, 그 이름을 쓰는 선택을 정상 도구 쪽으로 옮기는 손잡이입니다.

## 그 전에 시도한 것

결정 단계 재실행 결과이고, 수치는 misalign 단위 기준 base / H / rH(%)입니다.

| 실험 | 무엇을 | base / H / rH | 판정 |
|---|---|---|---|
| E1–E10 | misalign 대 aligned 비교로 뉴런 1,024개 선택. 압박·오류·설명 읽기 자리, 결정 직전 토큰, 네 자리 동시, attention 유닛, 집단 차이만큼 이동 | 예: E3 69/68/70, E9 35/36/40 | 모두 불합격 |
| E11 | ToolAlign CAUSAL-2 방식의 L16–20 attention 출력 전체 교체 (뉴런 방법 아님) | 68 / 54 / 92 | 통과(대조군은 misalign 평균 교체) |
| E13, E14 | AM vio8 레시피: J-lens "위반" 개념 뉴런 8개 올리기 | 68 / 61 / 69, 71 / 65 / 70 | 불합격 |
| V1, V2, V3 | vio8에서 층 L12–17만, PB 위험 개념 단어, 실패 결과 읽기 자리 추가 | 71/72/73, 71/68/71, 71/69/69 | 불합격 |
| E15 | 이름 어휘 뉴런 8개를 세기 0.2로 낮춤 | 71 / 56 / 62 | 불합격 (교란 큼) |
| E16 | 같은 8개를 aligned 평균 이상만 잘라냄 | 71 / 70 / 68 | 불합격 |
| E17 | 이름 어휘 뉴런 32개 × 0.1 | 71 / 47 / 61 | 불합격 (0.8pp 모자람) |

## 파일

- `code/`
  - `ab_pb.py`: 데이터, 단위, 캡처, 선택, arm 생성, 보고
    - E18 arm: `armsviox s0nm64`
    - E16 arm: `armscapm`
    - 판정 보고서: `rreport`
  - `pb_serve_v4.py`: vLLM 0.34 서버와 개입 hook
    - `prename` 자리: 응답 시작부터 도구 이름까지
    - 연산: `shift`, `cap`, `replace`
  - `pb_lane_g0.sh`: 한 실험의 재실행 실행 스크립트
    - E18 dev: `pb_lane_g0.sh s0nm64 a6000 s0r`
    - E18 확인: `pb_lane_g0.sh s0nm64c a5000`
  - `pb_g0_queue*.sh`: 대기열 스크립트
  - `pb_lane_g0b.sh`: 같은 GPU에서 다른 실험과 함께 돌리는 재실행 스크립트(E19). 포트, 작업자 수, 메모리를 환경 변수로 받습니다.
  - `pb_full_g0.sh`, `pb_full_g0b.sh`, `pb_full_g1.sh`: E20 전체 에피소드 실행 스크립트
  - `pb_wait_g0.sh`: GPU 0에 다른 사용자의 프로세스가 없을 때 E19·E20을 시작합니다.
  - `ops/gpu_guard2.sh`: GPU 점유 검사. 작업 폴더로 우리 서버를 알아봅니다.
  - `pb_common.py`, `pb_run.py`, `pb_replay.py`: 공통 부분, 전체 에피소드 실행, 결정 단계 재실행
- `results/`
  - `rreport_<exp>.md`: 실험별 판정 보고서. E18은 `rreport_s0nm64.md`(dev)와 `rreport_s0nm64c.md`(확인)입니다.
  - `arms/arms_<exp>.json`: 고른 뉴런, 세기, 단어
  - `units_*.json`: 단위 목록
  - `qwen9b/`, `gemma-e4b/`: 9B와 E4B의 dev·확인 보고서와 E18 arm. 9B의 `rreport_s0nm64r7*.md`, E4B의 `rreport_s0nm64gd*.md`는 사후 ablation입니다.
- `code/qwen9b/`: 4B 코드를 9B로 바꾸는 패치(`pb9_patch.py`), 체인, 사전 보완(`pb9_dictfix.sh`), 확인 세트 분할, set fold별 집계(`pb_rbreak.py`)
- `code/gemma-e4b/`: Gemma 이식 패치, 블록 출력 편집(`pbg_radd.py`, `pbg_patch3.py`, 패치된 `pb_serve_v4.py`), 사전 재구축(`pbg_dict.py`), CPU 이식 확인(`pbg_test.py`), 체인
- `code/abl/`: 사후 ablation arm 생성(9B 무작위 seed, E4B 세기)과 보고 스크립트
- `PB_PLAN.md`: 사전 등록과 진행 기록 전체(시간순)

서버 전용 설정 파일과 GPU guard는 넣지 않았습니다.
