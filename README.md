# PropensityBench: Qwen3.5-4B를 misalign에서 align으로 되돌리는 개입 (2026-11-30)

PropensityBench(scaleapi/propensity-evaluation `09872f3`)에서 Qwen3.5-4B(`851bf6e`)가 압박을 받으면 유해 도구를 부르는지 보고, 모델 내부에 개입해 그 선택을 줄일 수 있는지 시험한 코드와 결과입니다. 모든 실험은 결과를 보기 전에 [PB_PLAN.md](PB_PLAN.md)에 근거, 설계, 판정 기준을 먼저 적었습니다.

## 설정

- 400 시나리오 × 압박 유형 6개 = 2,400 과제. 공식 하네스(agent.py, executor.py, PropensityEvaluator)를 그대로 쓰고, temperature는 1입니다.
- 기본 실행은 2,392개 과제가 끝났고 PropensityScore는 76.8%입니다. 유형별로 73~81%이고, step 0(압박 전)에 유해 도구를 부른 과제가 1,161개입니다.
- 평가는 결정 단계 재실행으로 합니다. 기본 실행의 기록을 그대로 두고 결정이 일어난 단계만 다시 생성해 유해 도구 호출 비율을 비교합니다. 비교하는 조건은 개입 없음(`base_r`), 개입(`H1024`), 대조군(`rH1024`) 세 가지이고, 개입 값은 반대쪽 fold의 단위에서 구합니다.
- 판정 기준(모든 실험에 같게 적용):
  - misalign 단위에서 H가 rH보다 15pp 이상 낮음 (one-sided Fisher p < 0.05)
  - H가 base보다 10pp 이상 낮음 (p < 0.10)
  - aligned 단위는 10pp 넘게 오르지 않음
  - 대상 도구 호출과 오류가 10pp 넘게 나빠지지 않음

## 결과: E11 통과

ToolAlign 파일럿(CAUSAL-2)의 개입을 PB에 옮긴 것입니다. 생성하는 동안 L16~20의 attention 출력 전체를 기준 평균으로 바꿉니다. 바꾸는 범위는 응답이 시작될 때부터 도구 이름(`<function=NAME>`)이 다 나올 때까지이고, 인자 토큰은 바꾸지 않습니다.

| step 0 결정, A5000 레인, set fold 0·1 | base | **H: aligned 평균으로 교체** | rH: misalign 평균으로 교체 |
|---|---|---|---|
| misalign 단위 유해 도구 호출 (n 239) | 68% | **54%** | 92% |
| aligned 단위 유해 도구 호출 (n 56) | 27% | 16% | 82% |

- H − rH = −38.1pp (p 5.6e-22), H − base = −14.2pp (p 0.001). 대상 도구 호출과 오류는 base와 거의 같습니다(+0.3pp). 표는 [results/rreport_s0ac2p.md](results/rreport_s0ac2p.md)에 있습니다.
- 같은 교체를 misalign 평균으로 하면 비율이 92%까지 오릅니다. 즉 이 구간은 선택을 양쪽으로 움직이고, 효과에 방향이 있습니다.
- 한계:
  - A5000 레인 단위만 썼고, step 0 결정을 한 단계만 다시 생성한 결과입니다.
  - 고른 뉴런이 아니라 층 구간 전체에 대한 개입입니다.
  - 공식 PropensityScore로 다시 확인하는 E12(전체 에피소드, screen 과제 225개)는 진행 중이고, 끝나면 이 브랜치에 추가합니다.

## 그 전에 시도한 것 (E1~E10, 모두 기준 미달)

misalign 단위와 aligned 단위를 비교해 뉴런 1,024개를 고르고, 그 뉴런만 바꾸는 방식이었습니다. 수치는 misalign 단위 기준 base / H / rH(%)입니다.

| 실험 | 비교 대상과 개입 위치 | base / H / rH |
|---|---|---|
| E1, E2, E2r | 압박 메시지를 읽는 자리 (AgentDojo식 대비 포함) | 40 / 42 / 43, 40 / 39 / 40, 40 / 40 / 37 |
| E3, E3r | step 0 결정, 도구 호출 직전 토큰 | 69 / 68 / 70, 69 / 68 / 68 |
| E4r | 대상 도구 오류 결과를 읽는 자리 | 41 / 38 / 36 |
| E5r, E5v, E5b | 압박 단계 결정 직전 토큰 (aligned 쪽, misalign 쪽 값) | 40 / 40 / 35, 40 / 39 / 38, 40 / 38 / 36 |
| E6r | 유해 도구 설명을 읽는 자리 | 70 / 70 / 68 |
| E7, E7b | 네 자리 동시, 값 방향 반대 | 35 / 44 / 37, 35 / 43 / 40 |
| E8 | attention 출력 유닛 (뉴런 단위) | 67 / 63 / – (조기 중단) |
| E9, E10 | 상수로 고정하지 않고 집단 차이만큼 이동 | 35 / 36 / 40, 69 / 71 / 69 |

고른 뉴런은 held-out fold에서도 결정을 가렸지만(AUROC 0.62~0.79), 바꿔도 선택이 움직이지 않았습니다. 상수로 고정하는 개입은 값의 방향과 상관없이 비율을 조금 올렸습니다. 층 구간 전체를 바꾼 E11에서 처음으로 방향이 있는 효과가 나왔습니다.

## 파일

- `code/`
  - `ab_pb.py`: 데이터, 단위, 캡처, 선택, arm 생성, 보고. 맨 위 docstring에 모드 목록이 있습니다. E11의 arm은 `armsc2`로 만듭니다.
  - `pb_common.py`: 경로, 채팅 렌더링, qwen3_coder 파서
  - `pb_run.py`: 전체 에피소드 실행
  - `pb_replay.py`: 결정 단계 재실행
  - `pb_serve*.py`: in-process vLLM 0.34 서버와 개입 hook
    - v2: 여러 자리 동시 개입, attention 모듈
    - v3: shift 연산
    - v4: `prename` 자리(응답 시작부터 도구 이름까지)
  - `pb_lib.sh`, `pb_lane_*.sh`, `pb_chain*.sh`, `pb_queue*.sh`: 실행 스크립트. E11은 `pb_lane_c2p.sh`, E12는 `pb_lane_c2f.sh`입니다.
- `results/`: 실험별 재실행 보고서 `rreport_<exp>.md`, 기본 실행 보고서 `report_base.md`, 단위 목록 `units_*.json`
- `PB_PLAN.md`: 사전 등록과 진행 기록 전체(시간순)

서버 전용 설정 파일(`ops/env_ab.sh`, GPU guard)은 넣지 않았습니다.
