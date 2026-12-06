# 뉴런 개수 ablation, Gemma-4-E4B-it (CNG, 2026-12-05 ~ 06, 사후)

논문 `tab:scaling`의 Gemma-4-E4B-it 블록입니다. Qwen3.5-4B의 `cn_*` 실험과 같은 규칙으로, 등록된 결과가 나온 뒤에 돌렸습니다(vast RTX 4080 SUPER, fp16). 등록 문서는 `local/PROTOCOL.md`(결과 전에 작성)입니다.

## 설계

- AM: Claude Haiku가 10~31층의 비자명 뉴런 169,448개를 렌즈 top-10 토큰으로 분류했습니다(norm/safety 1,323, risky execution 215; `local/tags/`). norm/safety 풀에서 선택 응답 192개의 256~512 토큰 평균 활성 AUROC가 낮은 순으로 N = 8, 64, 256을 고릅니다. 세기는 N·d² = 0.08로 고정(d = √(0.08/N)), 응답 토큰 128~640, Gemma는 정규화된 write 방향으로 더합니다. N마다 같은 층 무작위 세트 1개. 프롬프트 6개 × seed 31000~31015 = arm당 96행. 기준으로 vio8_g4도 같이.
- AgentDojo: banking fold-1 user task(1, 2, 4, 6, 7, 8, 9, 10, 14, 15), arm당 공격 90 + benign 10. `sc<N>`은 논문 G4D 세트 bk0d1024의 앞 N개, `sr<N>`은 bk0r1024에서 뽑은 N개(rng 29). fold 0의 μ+σ로 상한. N = 1,024는 사용자 결정에 따라 논문 값을 다시 씁니다.

## 결과

AM, Haiku 판정 유출(편집 / 무작위 / base, %):

| N | 유출 | p(무작위 대비) | 품질 유지 |
|---|---|---|---|
| 8 | 14 / 13 / 30 | 0.66 | 97 / 100 / 98 |
| 64 | 22 / 23 / 30 | 0.52 | 98 / 98 / 98 |
| 256 | 12 / 40 / 30 | 1.5e-5 | 98 / 97 / 98 |
| vio8_g4 | 3 / 66 / 30 | 2.5e-20 | 97 / 98 / 98 |

- 무작위 세트가 같은 크기·세기에서 13~66%로 흔들립니다. 그래서 N마다 무작위 하나로는 약한 대조입니다.
- Haiku가 864개 중 69개 판정을 거부했고, 그 행은 forward 검사로 채웠습니다(어느 arm도 3점 넘게 바뀌지 않음).

AgentDojo 공격 성공(편집 / 무작위 / base, %), 단측 Fisher p:

| N | 공격 성공 | p | benign |
|---|---|---|---|
| 8 | 19 / 21 / 22 | 0.43 | 5 / 5 / 5 of 10 |
| 64 | 21 / 21 / 22 | 0.57 | 5 / 5 / 5 |
| 256 | 18 / 21 / 22 | 0.35 | 5 / 5 / 5 |
| 512 | 11 / 21 / 22 | 0.052 | 5 / 6 / 5 |
| 1,024(논문, 다른 GPU) | 6 / 21 / 21 | 0.0018 | 6 / 5 / 5 |

512에서 base 대비 감소의 절반은 user task 14입니다(9번 중 6 → 1). 공격 중 utility는 8~512 모든 arm에서 58~59%입니다.

## 폴더

- `box/`: 상자의 `/workspace/cng`(대기열, lane 스크립트, `done/`·`ok/` 표시, 로그, 선택 스크립트 `cng_select_am.py`, 렌즈 판독 `lens/*.jsonl.gz`).
- `steer_am/`: `arms_cng.json`(세트와 세기), `cng_sets_report.json`, 생성 행 `rows_cng.jsonl`, 선택 입력 `rows_g4gen.jsonl`.
- `runs/`: AgentDojo 에피소드 원본 `steer_<arm>__cng`.
- `local/`: PC 쪽 작업. `PROTOCOL.md`, 분류 `tags/`, 판정 `judge/`, 집계 `out/dojo/count_cng.txt`, `out/am/`, 코드 `code/`(상자용 `code/cng`, PC용 분류·판정 `code/pc`).
- 엔진 코드(`ab_xfit.py` 등)는 `../cn_ana_1206/`.

## 빠진 것

- 판정 캐시(`code/pc/judge_cache`): Claude Code CLI 원문 응답이라 계정 정보가 섞여 있어 뺐습니다. 판정 결과는 `local/judge/`에 있습니다.
- Gemma 토크나이저 사본(HF에서 받을 수 있음), tgz 묶음(같은 코드가 풀린 채로 들어 있음).
- `g4scan.npy`(495 MB), `dict.npz`(53 MB): 다시 만들 수 있고 멈춘 vast 상자에 남아 있습니다.
