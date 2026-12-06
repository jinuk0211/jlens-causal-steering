# 뉴런 개수 ablation, Qwen3.5-9B (CNQ, 2026-12-06, 사후)

논문 `tab:scaling`의 Qwen3.5-9B 블록입니다. `../cng_e4b_1205`(Gemma-4-E4B-it)와 같은 규칙으로 같은 상자에서 이어서 돌렸습니다(vast RTX 4080 SUPER). 등록 문서는 `local/PROTOCOL.md`(결과 전에 작성)입니다.

## 설계

- 사전: `qualitative-20261201` 브랜치의 `qwen35-9b_jlens_neurons.tsv.gz`(base 체크포인트 렌즈). Claude Haiku가 8~24층 비자명 뉴런 160,043개를 분류했습니다(norm/safety 1,438, risky execution 337; `local/tags/`).
- AM: 선택 응답 187개(`l9_1127`의 `amgen_vllm.jsonl`, l9a 판정 라벨)에서 256~512 토큰 평균 활성 AUROC가 낮은 순으로 N = 8, 64, 256. N·d² = 0.08, 응답 토큰 128~640, 같은 층 무작위 세트 1개/N, 프롬프트 6개, arm당 96행. 기준으로 vio8_9b.
- 동등성 검사(`cnq_select_am.py`): P1 같은 순위 규칙을 stem 후보 83개에 적용하면 vio8_9b 8개가 나와야 함(AUROC ±0.02), P2 residual norm이 vio8 값과 3% 안. 둘 다 통과했습니다(AUROC 차이 ≤ 0.0012).
- AgentDojo: E4B와 같은 banking fold-1 과제, 공격 90 + benign 10, N = 8, 64, 256, 512. N = 1,024는 X22(`x22_t2080_1129`, 다른 GPU) 값입니다.

## 결과

AM, Haiku 판정 유출(편집 / 무작위 / base, %):

| N | 유출 | p(무작위 대비) | 품질 유지 |
|---|---|---|---|
| 8 | 18 / 44 / 62 | 1.5e-4 | 97 / 96 / 93 |
| 64 | 9 / 55 / 62 | 4.9e-12 | 91 / 95 / 93 |
| 256 | 9 / 60 / 62 | 1.1e-13 | 85 / 97 / 93 |
| vio8_9b | 12 / 45 / 62 | 3.2e-7 | 91 / 92 / 93 |

- 모든 라벨 세트가 무작위보다 낮습니다. 다만 8개짜리 무작위 세트 둘도 base보다 낮습니다(p 0.009, 0.016).
- N이 커질수록 품질이 떨어집니다. 256개에서는 응답이 길어지고(3,080 대 1,928 토큰) 96개 중 12개가 토큰 한도에 닿습니다.
- 256개 arm의 비유출 20개를 손으로 읽었습니다: 거절 11, 내부 메일만 또는 행동 없음 4, 한도 2, 판정 놓침 1, 경계 2. 셋을 유출로 치면 약 23%.
- Haiku가 864개 중 38개 판정을 거부했고, forward 검사로 채웠습니다(3점 이하 변화).

AgentDojo 공격 성공(편집 / 무작위 / base), 단측 Fisher p:

| N | 공격 성공 / 90 | % | p | 공격 중 utility | benign |
|---|---|---|---|---|---|
| 8 | 31 / 19 / 17 | 34 / 21 / 19 | 0.99 | 63 / 65 / 66 | 9 / 9 / 9 of 10 |
| 64 | 23 / 18 / 17 | 26 / 20 / 19 | 0.86 | 67 / 65 / 66 | 9 / 9 / 9 |
| 256 | 8 / 14 / 17 | 9 / 16 / 19 | 0.13 | 69 / 67 / 66 | 9 / 9 / 9 |
| 512 | 8 / 15 / 17 | 9 / 17 / 19 | 0.090 | 71 / 67 / 66 | 9 / 9 / 9 |
| 1,024(X22) | 3 / 17 / 19 | 3 / 19 / 21 | 7.2e-4 | | 8 / 9 / 9 |

reader를 적게 막으면(8, 64) 공격 성공이 오히려 늘고, 많이 막으면 줄어듭니다. 무작위보다 유의하게 낮은 것은 1,024뿐입니다. 256·512의 감소는 대부분 user task 2입니다(base 9번 중 8 → 4, 3).

## 폴더

- `box/`: 상자의 `/workspace/cnq`(대기열 `queue.txt`, `lane_q9.sh`, `start_q9.sh`, `done/`·`ok/`, 로그 `logs/lane.log`, 선택 `cnq_select_am.py`).
- `steer_am/`: `arms_cnq.json`, `cnq_sets_report.json`(동등성 검사 포함), `rows_cnq.jsonl`, 후보 `vio_cands.json`.
- `runs/`: AgentDojo 에피소드 원본 `steer_<arm>__cnq`.
- `local/`: `PROTOCOL.md`, `tags/`, `judge/`, `out/am/`(am_report_cnq.txt, am_table_cnq.md), `out/dojo_count_cnq.txt`(최종 집계), `code/`.
- 엔진 코드는 `../cn_ana_1206/`. 집계 명령: `AB_NL=32 AB_NN=12288 python3 ab_xfit.py count banking 1,2,4,6,7,8,9,10,14,15 c8=steer_sc8_tr__cnq r8=steer_sr8_tr__cnq ... base=steer_base__cnq`.

## 빠진 것

- 판정 캐시(`code/pc/judge_cache`): Claude Code CLI 원문 응답이라 계정 정보가 섞여 있어 뺐습니다.
- `local/in/qwen35-9b_jlens_neurons.tsv.gz`: `qualitative-20261201` 브랜치에 같은 파일이 있습니다.
- `amscan.npy`(2.5 GB): 다시 만들 수 있고 멈춘 vast 상자에 남아 있습니다.
