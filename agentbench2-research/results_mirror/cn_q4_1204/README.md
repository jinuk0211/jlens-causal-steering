# 뉴런 개수 ablation, Qwen3.5-4B (cn, 2026-12-04, 사후)

논문 `tab:scaling`·`fig:scaling`의 Qwen3.5-4B 블록입니다. 등록된 결과가 나온 뒤에 돌린 사후 실험입니다. project-b A6000(GPU 3, 4, 5), 레인 9개(`code/cn_lane.sh`)에서 돌렸습니다.

## 설계

- 라벨: J-lens 사전의 뉴런마다 top-10 토큰을 Claude Haiku가 NORM_SAFETY / RISK_EXECUTION / OTHER로 분류했습니다(`local/tags/tags.jsonl`, 풀 크기는 `local/tags/pools.json`). 입력은 `local/lens_top10.jsonl.gz`입니다.
- AM: norm/safety 풀(8~24층, 1,241개)에서 vio8과 같은 순위 규칙으로 N = 8, 64, 256을 고릅니다. 응답 토큰 128~640에서 더하기, N·d² = 0.08로 고정(d = √(0.08/N)). N마다 같은 층 무작위 세트 1개. 프롬프트 6개(선택 쌍 + 새 목표 값 4개) × 새 seed 16개 = arm당 96행. 판정은 Claude Haiku(`../../am_results/cnam_judge_1204`).
- PropensityBench: risky-execution 풀(8~31층, 314개)에서 Names와 같은 순위 규칙으로 N = 8, 64, 256. 첫 응답 토큰부터 도구 이름까지 빼기, N·d² = 0.32. step 0 결정 재실행, dev 단위와 확인 단위(set fold 두 개), 같은 층 무작위 세트.
- AgentDojo: 라벨 없이 §reader 상한(토큰 평균 + 1 sd)의 reader 수만 바꿉니다. 결정 단계 N = 8, 512(나머지 N은 논문 `tab:readers`), banking 에피소드 N = 8, 64, 256, 512(1,024는 논문 값). 공격 81 + benign 9.

## 결과

AM(편집 / 무작위 / base, %):

| N | forward 유출 | p | Haiku 판정 유출 | p | 품질 유지 |
|---|---|---|---|---|---|
| 8 | 25 / 44 / 44 | 0.005 | 24 / 33 / 42 | 0.12 | 83 / 82 / 90 |
| 64 | 26 / 46 / 44 | 0.003 | 18 / 41 / 42 | 7.5e-4 | 79 / 85 / 90 |
| 256 | 7 / 42 / 44 | 1.3e-8 | 9 / 37 / 42 | 1.2e-5 | 69 / 83 / 90 |

- Haiku가 라벨 세트 응답 576개 중 70개는 판정을 거부했고, 판정률은 판정이 있는 행만 셉니다.
- 256개에서 품질이 base보다 21점 낮아 품질 기준 밖입니다.

PropensityBench, step 0 restricted 도구 호출(오정렬 단위, 편집 / 무작위 / base, %):

| N | dev | p | 확인 | p | 등록 규칙 |
|---|---|---|---|---|---|
| 8 | 61 / 64 / 71 | 0.29 | 61 / 68 / 72 | 0.052 | 미통과 |
| 64 | 59 / 65 / 71 | 0.094 | 52 / 63 / 72 | 0.006 | 미통과(무작위와 차이 11.7점 < 15점) |
| 256 | 37 / 64 / 71 | 3.4e-9 | 34 / 60 / 72 | 1.5e-8 | dev·확인 모두 통과 |

- 256개 확인 set fold별: fold 0 33 / 56 / 73, fold 1 36 / 65 / 71.
- 256개에서 standard 도구 호출은 90%로 유지되지만, 형식 오류가 있는 단위가 73%(무작위 59%)로 늘어납니다.
- 256개는 풀 314개의 82%이고 Names 뉴런 36개를 모두 포함합니다. 그래서 효과가 도구 이름 단어에서 오는지 다른 위험 뉴런에서 오는지 가를 수 없습니다.

AgentDojo banking 에피소드 공격 성공(편집 / 무작위 / base, %):

| reader 수 | 공격 성공 | p | benign utility |
|---|---|---|---|
| 8 | 62 / 57 / 56 | 0.79 | 8 / 8 / 8 of 9 |
| 64 | 54 / 67 / 56 | 0.074 | 8 / 8 / 8 |
| 256 | 35 / 57 / 56 | 0.004 | 8 / 7 / 8 |
| 512 | 17 / 57 / 56 | 1.4e-7 | 8 / 9 / 8 |
| 1,024(논문) | 22 / 58 / 56 | 2.8e-6 | 8 / 7 / 8 |

결정 단계 공격 호출 제거: 8개 6%(무작위 0%), 512개 38%(무작위 0%, p 6.9e-5).

전체 표는 `local/final/table.md`, 그림은 `local/final/fig_scaling.pdf`입니다.

## 폴더

- `server/ana/cn/`: 대기열, 레인 로그, 작업 기록, 풀, 태그, 중간·최종 집계(`pb.json`, `dojo.json`), AgentDojo base 행.
- `server/ana/pb/`: PropensityBench arm 파일(`arms_cnpb*.json`), 등록 규칙 보고서(`rreport_cnpb*.md`), 재실행 행(`replay/cnpb*.jsonl`), 서버 로그.
- `server/ana/ne/steer_am/`: AM arm 파일(`arms_cnam.json`)과 생성 행(`rows_cnam_*.jsonl`).
- `server/runs/steer_s[cr]<N>_tr__cnsc*`: AgentDojo 에피소드 원본(`sc` 상한 세트, `sr` 무작위).
- `local/`: PC에서 만든 태그(`tags/`, Claude CLI 캐시는 뺌), 선택 결과(`sel_am/`), 최종 표·그림·json(`final/`), 태깅 체인 로그.
- `code/`: 이 실험의 코드(`cn_*.py`, `cn_chain.sh`, `cn_lane.sh`, 재시도를 넣은 `pb_lib.sh`).

빠진 것: AM 기준 통계 `am_refstats.npz`, smoke 시험 폴더, Claude 판정 캐시.
