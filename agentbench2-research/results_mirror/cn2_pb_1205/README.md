# 뉴런 개수 ablation, Qwen3.5-9B·Gemma-4-E4B-it, project-b 실행 (cn2, 2026-12-04 19:36 ~ 12-05 00:02, 사후)

`../cn_q4_1204`(Qwen3.5-4B)의 규칙을 9B와 E4B로 넓힌 첫 실행입니다. project-b GPU 1~5에서 레인 8개(`cn2/ana/cn2_lane.sh`)로 93개 작업을 모두 끝냈습니다.

- AM: 9B(`ne9/steer_am`, arm `cn9`)와 E4B(`neg4/steer_am`, arm `cng4`), N = 8, 64, 256과 같은 층 무작위, seed 묶음 두 개(시작값 20000, 20006).
- AgentDojo: banking, 9B(`arms_cn2bk9.json`, `c9d<N>`·`c9r<N>`)와 E4B(`arms_cn2bkg4.json`, `cgd<N>`·`cgr<N>`), 공격과 benign. 에피소드 원본은 `cn2/dojo/`.
- E4B 태그는 `neg4/tags.jsonl`, 선택 보고서는 `neg4/g4_sets_report.json`입니다.

집계와 판정:
- 이 실행의 집계 보고서는 없습니다. AM 9B 판정은 1,008행 중 110행에서 멈췄습니다(`../../am_results/cn2_judge_1204`).
- 논문 `tab:scaling`의 9B·E4B 블록에 들어간 수치는 이후 vast 상자에서 돌린 실행에서 왔습니다. 9B는 `../cnq_q9_1206`, E4B는 `../cng_e4b_1205`이고, 등록 문서와 판정이 그쪽에 있습니다.

빠진 것: E4B 스캔과 사전 배열(`neg4/g4scan.npy`, `dict.npz`, `g4_resnorm*.npy`).
