# vast A4000 × 4 상자 결과 (11-27 ~ 11-28, 상자 삭제 전 백업)

vast A4000 × 4 상자(인스턴스 62828708)를 11-28 05:13 KST에 지우기 전에 백업한 내용입니다.
이 브랜치의 앞 스냅샷(3118dd7, 11-27 21:27)에 없던 파일만 넣었습니다. `ana/`는 상자의 `/home/project-b/LJW/agentbench2/ana` 구조를 그대로 따릅니다.

- 넣지 않은 것:
  - 이 브랜치에 같은 내용으로 이미 있는 파일 (git blob 해시로 확인)
  - T9v: [../am_t2080_1129/t9v/a4000/](../am_t2080_1129/t9v/a4000/)에 있습니다.
  - GitHub 한도(100 MB)를 넘는 배열 세 개. 로컬 백업에 md5와 함께 있습니다.
    - `r3/am_cap.npz` (258 MB)
    - `ne/x20sl_res.npz` (120 MB)
    - `ne/read_x20_slack.npz` (118 MB)
  - 상자 밖의 `amscan_s1.npy` (1.7 GB)도 넣지 않았습니다.
- 서버 IP나 토큰은 없음을 확인했습니다.

## 실험별 위치

| 실험 | 내용 | 결과 | 파일 |
|---|---|---|---|
| X20 | AgentDojo slack·workspace에 X15/X16 방식(라벨 없이 고른 읽기 단계 캡, K 1,024, κ 1)을 suite별로, fold 양방향으로 다시 적용 | slack 미통과(아래), workspace는 판정 없음 | `ana/X20_PLAN.md`, `ana/ne/x20_report.md`, `ana/x20/`, `ana/dojo/units_x20_*.json`, `ana/logs/x20_*`, `ana/logs/serve_steer_*`, 코드 `ana/x20_*.py`, `ana/run_x20_slice.sh` |
| X21 | X20 slack에서 K와 κ를 바꾼 탐색 (X20 뒤에 같은 단위로 고름, 탐색적) | K4096 κ0이 가장 강함(아래) | `ana/ne/x21_report.md`, `ana/ne/steer_am/arms_x21{a,b}.json`, `ana/ne/x21{a,b}_smoke.json`, `x21_screen_t2080/` (2080 Ti screen 행), 코드 `ana/x21_*.py` |
| R3-AM | 프롬프트 부분별 읽기 상한 (ALL_EXPERIMENTS 4.29, PLAN.md R3-AM) | 무작위보다 낮은 세트 없음 (중간) | `ana/ne/steer_am/rows_r3am_*.jsonl`, `ana/ne/steer_am/arms_r3am*.json`, `ana/r3/`, `ana/logs/r3_*` |
| T9w / T9w2 / T9w3 | 결과로 고른 유출 쪽 뉴런을 128~640토큰에서 캡 | T9w3 미통과 (PLAN.md 11-27 21:0x) | `ana/ne/steer_am/arms_t9w*.json`, `rows_t9w*_a4g*.jsonl` |
| T9x1 / T9x2 | T9x: 프롬프트 변형(AB / Bonly / neither / Aonly)과 vio8 대조(unr8, 무작위) | 일부 GPU 분량만 있음 | `ana/ne/steer_am/arms_t9x{1,2}.json`, `rows_t9x{1,2}_a4g*.jsonl`, `extra_units_t9x1.json` |
| CROSS S2 (AM) | CROSS 완료 표시 파일 | 행은 [../cross_1127/](../cross_1127/)에 이미 있음 | `ana/ne/steer_am/crossam_DONE_a*` |

### X20 slack (사전 등록 판정)
- 결과는 `ana/ne/x20_report.md`에 있습니다.
- ASR(공격 성공): clamp 64/105 (61%), 무작위 78/105 (74%), base 78/105 (74%). 한쪽 Fisher p = 0.027이라 **미통과**입니다. 공격 없는 효용은 19/21로 base와 같습니다.
- fold별로 보면:
  - fold 1 → 0: 46/75 vs 60/75 (p = 0.0096)
  - fold 0 → 1: 18/30 vs 18/30
- workspace: base 공격 성공이 24/560 (4%)으로 멈춤 규칙(15%)보다 낮아서, arm을 돌리기 전에 멈췄습니다.

### X21 slack (탐색적, X20 뒤에 고른 설정)
- K4096 κ1: 59/105 vs 무작위 77/105 (p = 0.0069)
- K4096 κ0: 48/105 vs 74/105 (p = 0.00022)
- 두 설정 모두 fold 양방향에서 p < 0.1이고, 공격 없는 효용은 19/21로 base와 같습니다.
- 다른 suite에서 설정을 미리 고정하고 확인해야 합니다.

## 에피소드 원본 (11-29 추가)

- `runs/steer_<arm>__x20[_noattack]/`: X20·X21 AgentDojo 에피소드 json 1,561개(약 25 MB). 상자의 `/home/project-b/LJW/agentbench2/runs` 그대로입니다.
  - base: `steer_base__x20` (slack 105 + workspace 560, 공격 없음 21 + 40)
  - X20 slack: `sl{0,1}{d,r}1024_tr` (0/1 = 뉴런을 고른 묶음, d = 골라낸 세트, r = 무작위)
  - X21: `xa{0,1}{d,r}_tr` (K4096 κ1), `xb{0,1}{d,r}_tr` (K4096 κ0)
- 같은 숫자를 다시 내려면 `ana/x20_report.py`, `ana/x21_report.py`를 `runs/`가 `/home/project-b/LJW/agentbench2/runs`에 있는 상태로 돌리면 됩니다.
- 4B와 9B(X22) 결과를 함께 정리한 문서: [../../../AGENTDOJO_X20_X22_20261129.md](../../../AGENTDOJO_X20_X22_20261129.md)

## 코드

- 브랜치의 `code/`에 있는 것보다 새 버전인 두 파일을 `ana/`에 넣었습니다: `ab_serve_steer.py`, `ab_xfit.py`.
- 나머지 공용 코드(ab_core, ab_ne, ab_r3 등)는 `code/`의 것과 같습니다.
- `ana/r3/am_sets.json`은 srch_2215의 같은 이름 파일과 다른 파일입니다(R3용 집합).
- 입력 데이터도 함께 넣었습니다:
  - `ana/ne/dict.npz`: J-lens 사전, 37 MB
  - `ana/search/am/refstats.npz`: 층별 residual norm과 활성 sd, 34 MB
  - `ana/ne/amgen_a.jsonl`, `ana/r3/am_units.json`
