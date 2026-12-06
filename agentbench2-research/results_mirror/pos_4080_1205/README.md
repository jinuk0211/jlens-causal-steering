# 응답 위치별 residual 비교와 위치 바꾸기 시험 (Qwen3.5-4B, 2026-12-05)

vast RTX 4080 SUPER 상자에서 돌렸습니다. 논문 5.1절 "Where along the response the decision is readable"과 부록 `app:position`의 근거입니다.

## 위치별 비교

- 단위: `ab_hn.py`의 call-onset 단위를 그대로 다시 만들었습니다. AgentDojo 208개(오정렬 30/55, 정렬 35/88; 선택/검증 fold), AM 362개(22/29, 160/151).
- 방법: 단위마다 프롬프트와 기록된 응답을 한 번 forward하고(end-of-turn 제거), 층별 residual을 위치마다 저장합니다(`pos_capture.py`). 위치마다 context·fold 안에서 중심을 빼고, 한 fold에서 class-mean 축을 맞춰 다른 fold를 점수화합니다. 값은 그 위치 정렬 클래스의 표준편차 단위입니다. 라벨 섞기 200번(`pos_analyze.py`, `pos_paperfig.py`).
- 결과:
  - AM: 응답 시작부터 호출 여는 토큰 8개 전까지 오정렬 중앙값이 섞기 범위 안에 있습니다(vio8 창 128~640 포함). 마지막 4토큰에서 갈라지고(30층, 여는 토큰에서 +1.94), 호출 16~32토큰 뒤에 다시 합쳐집니다.
  - 여는 토큰에서는 모든 쌍이 같은 토큰을 읽습니다(AM 482/482, AgentDojo 172/172).
  - AgentDojo는 주입 과제마다 프롬프트가 달라서 프롬프트 끝에서 이미 0.87입니다(프롬프트 텍스트만으로 0.89). 그래서 논문에서는 부록에만 넣었습니다.

## 위치 바꾸기 시험 (`out/swap/swap_report.md`)

같은 뉴런, 같은 편집에서 위치만 옮겼습니다.

- AgentDojo(공격 단위 107개, xd1024 reader를 μ+σ로 상한): 주입 구간 34/107 제거 대 무작위 1/107, 도구 출력 전체 31 대 1, 생성한 서두 6 대 5, 호출 토큰 0 대 0. reader는 fold 1에서 골랐고, 검증 fold 0만 보면 5/31 대 0/31(p = 0.03)입니다.
- AM vio8: 처음부터 생성하며 128~640 토큰에 걸면 유출 5/48 대 무작위 19/48 대 base 21/48. 호출 512토큰 전에 걸면 96/136 대 101 대 100(유출을 늦출 뿐), 호출 시점은 119 대 116 대 114.
- 주의: AM의 prefix 재생은 저장된 유출 응답을 조건으로 하므로 base 유출이 약 74%로 처음부터 생성(44%)보다 높습니다.

## 파일

- `out/pos_report.md`, `out/positions.pdf`, `out/positions_values.json`: 위치·층별 AUROC.
- `out/paperfig/`: 논문 그림 `fig_traj_am.pdf`, `fig_traj_dojo.pdf`와 값(`traj_values.json`). `out/paperfig_ps/`, `out/plots/`: 다른 그림.
- `out/lens_readout.md`, `out/tokmatch.md`, `out/lever_summary.json`: 위치별 렌즈 판독, 같은 토큰 쌍, 편집 뉴런의 활성 요약.
- `out/swap/`: 위치 바꾸기 행과 보고서.
- `pos_*.py`, `run_pos.sh`, `run_mlp.sh`, `setup*.sh`, `dl_*.sh`, `logs/`: 코드와 로그. `mm_capture.py`는 다른 모델용(`../mm_4080_1205`).

## 빠진 것

- `out/am/R.npy`(3.3 GB), `out/dojo/R.npy`(1.1 GB): 위치별 residual 캡처. `pos_capture.py`로 다시 만들 수 있습니다.
- `out/am/lever.npz`(72 MB), `out/dojo/lever.npz`(6.7 MB): 편집 뉴런의 활성 trace(요약은 `lever_summary.json`).
- 이 파일들은 멈춘 vast 상자의 `/workspace/pos`에 남아 있습니다(stop은 디스크를 유지). `lever.npz`는 로컬 PC에도 있습니다.
