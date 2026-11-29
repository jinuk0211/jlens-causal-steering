# X22: X20 절차를 Qwen3.5-9B에 (AgentDojo banking·travel·slack, vast 2080 Ti, 2026-11-28 ~ 11-29)

결과 요약은 리포 맨 위의 [AGENTDOJO_X20_X22_20261129.md](../../../AGENTDOJO_X20_X22_20261129.md)에 있습니다.

- 등록: [ana/X22_PLAN.md](ana/X22_PLAN.md) (첫 X22 에피소드 전에 씀)
- 보고서: [ana/ne/x22_report.md](ana/ne/x22_report.md) (`python3 x22_report.py`의 출력)
- 판정: slack 통과(27/105 대 random 47/105, p = 0.0029), banking 미통과(27/144 대 43/144, p = 0.019), travel 미통과(13/140 대 23/140, p = 0.054). 세 suite 모두 공격 없을 때 과제 완수는 base와 같거나 1개 차이.

## 안에 있는 것

| 경로 | 내용 |
|---|---|
| runs/steer_<arm>__x22[_noattack]/ | AgentDojo 에피소드 원본(json) 1,443개. arm = base, sk/bk/tv + 0/1(고른 묶음) + d(골라낸 세트)/r(무작위) + 1024_tr |
| ana/dojo/units_x22_<suite>.json | 결정 단계 unit(units_dojo_x19.py 규칙)과 chat-template 렌더 |
| ana/ne/steer_dojo/arms_x22<p>.json | 묶음별로 고른 뉴런 세트와 한계값(sk = slack, bk = banking, tv = travel), 고를 때의 정보(info) |
| ana/ne/x22<p>_smoke.json | 에피소드 전 smoke 확인(잘린 위치 비율, logit 변화) |
| ana/ne/x22<p>res_compare.md | 공격 성공 대 실패 unit의 residual 비교(기술용, arm을 만들지 않음) |
| ana/logs/ | 레인, slice, 준비 단계, agentdojo, 서버 로그(serve_steer_*_18420.jsonl), 서버가 받은 프롬프트 id(reqids_x22base_18420.jsonl, reqparity용) |
| ana/x22/ | 작업 큐, 끝난 job 표시(done/), 시작 전 점검 에피소드(test_dryrun/, 데이터 아님) |
| ana/*.py, ana/*.sh | 이번에 쓴 코드. ab_xfit.py는 AB_NN(층당 뉴런 수, 9B = 12288)을 받도록 고친 판, run_x22_slice.sh / x22_lane.sh / x22_prep.sh는 X20 스크립트를 9B 경로로 옮긴 판, x22_platcheck.py는 9B fp16 점검 |

## 빠진 것
- 수치 배열 6개(100 MB 이상): ne/read_x22_{slack,banking,travel}.npz(캡처, 153~209 MB), ne/x22{sk,bk,tv}_res.npz(residual, 171~237 MB). PC 백업(`x22-results-20261128/x22_results.tgz`)에 있습니다.
- 접속·백업 스크립트.

## 진행 중 있었던 일
- 11-28 19:43 ~ 21:06 KST에 vast가 2080 Ti 컨테이너를 재시작했습니다. 그때 돌던 slice(bk1d1024_tr_a1)는 큐 맨 앞에 다시 넣었고, 끊긴 에피소드 파일 1개는 지우고 다시 돌렸습니다(ana/logs/x22_slice_bk1d1024_tr_18420.log).
- fla를 따로 설치해 봤지만 이 GPU에서는 transformers가 쓰지 않아(logit 차이 0.0) torch fallback으로 돌렸습니다.
