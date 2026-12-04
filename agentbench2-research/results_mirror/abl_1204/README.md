# abl: 12-04 사후 ablation 실행 스크립트 (05:50 ~ 10:00)

등록 판정이 나온 뒤 원인을 보려고 돌린 사후 ablation의 큐, 레인, arm 생성 스크립트입니다. 판정을 바꾸지 않는 탐색입니다. 결과 파일은 각 실험 폴더에 있습니다.

| 이름 | 내용 | 결과 위치 |
|---|---|---|
| A1 | PB 9B: 무작위 대조 세트를 seed 72~75로 더 뽑기(dev와 확인) | [`../pb9_1204/`](../pb9_1204/) `rreport_s0nm64r7*.md` |
| A2 | PB E4B: E18 세기 × 0.5, × 0.25, × 0.5 + 무작위 seed 72·73, × 0.7(미완료) | [`../pbg_1204/`](../pbg_1204/) `rreport_s0nm64gd*.md` |
| A3 | G12 AM: 세기 × 0.5(g12h), × 0.25(g12q), × 0.5 새 seed 재현 두 번(g12r, g12s) | [`../g12_1204/`](../g12_1204/) `ana/ne12/steer_am/`, 판정 `../../am_results/g12{h,q,r,s}_judge_1204/` |

| 파일 | 내용 |
|---|---|
| `abl_lane.sh`, `q_a6000.txt`, `q_a5000.txt` | GPU 1~5 레인과 GPU 종류별 작업 큐 |
| `abl_arms.py`, `abl_garms.py` | A1(9B 무작위 seed) arm, A2(E4B 세기, 세기 + 무작위 seed) arm 생성 |
| `g12h_arms.py`, `g12x_setup.sh` | A3 × 0.5(g12h)와 × 0.25(g12q) arm 생성. seed 20000~20011이고 base arm은 g12t 것을 다시 씀 |
| `abl_last.sh` | 마지막 묶음: A3 새 seed 재현(g12r, seed 20012~20017, base arm 포함) 등 |
| `abl_setup2.sh`, `abl_phase2.sh`, `abl_fix1.sh`, `abl_end.sh` | 단계 추가, GPU 1 레인 수정, 10:00 종료 |
| `abl_report.sh` | 보고서 생성 |
| `logs/` | 레인 로그 |
