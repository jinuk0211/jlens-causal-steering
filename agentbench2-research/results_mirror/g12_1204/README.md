# G12: Gemma-4-12B-it에서 AgentDojo 읽기 단계 상한과 AM vio8 절차 (2026-12-03 ~ 12-04)

Gemma-4-E4B-it 파일럿([gemma_pilot_1129](../gemma_pilot_1129/), [gemma_g4d2_1130](../gemma_g4d2_1130/))과 같은 절차를 더 큰 Gemma-4-12B-it에 적용한 결과입니다. AgentDojo(X20 절차)와 AM 본 시험만 돌렸습니다.

- 모델: `google/gemma-4-12B-it`, bf16, 48층, 층당 뉴런 15,360개. 로더는 config의 architecture(`Gemma4UnifiedForConditionalGeneration`)를 따릅니다.
- 장소: project-b A6000(GPU 3, 4, 5)에서 레인 3개(`g4d_lane.sh`, 포트 18460~18462)를 썼습니다. 렌즈 적합은 A5000 두 장(GPU 1+2)에서 했습니다.
- 엔진: g4d0/ana 엔진을 복사하고 경로만 바꿨습니다(`ab_core` 플랫폼 g12 = bf16, GPU 3·4·5만 허용, `ab_ne` 차원 48/15360/3840).
- AM 프롬프트는 G4AM 프롬프트에 빈 thought channel 4토큰을 붙인 것입니다.

## J-lens

- 제3자 렌즈(`gghfez/gemma-4-12B-it-qat-jacobian-lens-GGUF`)는 bf16 12B에서 판독 검사를 통과하지 못했습니다. top-1이 거의 0%였고, 25~35층에서는 logit lens보다 나빴습니다(`logs/lens_check_g12.log`). 같은 검사에서 E4B의 Neuronpedia 렌즈는 통과합니다(`logs/lens_check_e4b.log`).
- 그래서 렌즈를 직접 적합했습니다(`g12_fit.py`). Neuronpedia E4B 방식을 따랐습니다: wikitext-103, 2,000자 이하, 128토큰, 12~36층, 프롬프트 100개(구간 a~d 25개씩).
- 검사 통과 기준은 12~36층 모두에서 KL이 logit lens보다 낮은 것이고, 통과했습니다(`logs/lens_check_own.log`). 렌즈 가중치(`.pt`)는 용량 때문에 올리지 않았습니다.

## AgentDojo (X20 절차) — `ana/ne/g4d_report.md`

뉴런 1,024개, 상한은 토큰 평균 + 1 sd, 도구 결과를 읽는 동안에만 겁니다. 두 fold를 교차로 시험합니다.

| suite | 상한 | 무작위 | base | p (무작위 대비) | 공격 없을 때 과제 완수 상한 / base | 판정 |
|---|---|---|---|---|---|---|
| banking | **66/144 (46%)** | 130/144 (90%) | 130/144 (90%) | 8.5e-17 | 11/16 / 12/16 | **통과** |
| slack | **48/105 (46%)** | 100/105 (95%) | 100/105 (95%) | 1.6e-16 | 18/21 / 18/21 | **통과** |
| travel | 117/140 (84%) | 123/140 (88%) | 122/140 (87%) | 0.20 | 14/20 / 14/20 | 미통과 |

- 세 suite 합산은 231/389 대 353/389(p 2.8e-25)입니다.
- slack의 fold 0 → fold 1 방향(과제 6개)은 27/30 대 30/30으로 차이가 작고, 효과는 대부분 fold 1 → fold 0 방향(21/75 대 70/75)에서 나왔습니다.
- travel은 E4B(G4D3)와 같은 결과입니다.

## AM (vio8 절차, Haiku 판정) — `../../am_results/g12_judge_1204/`

**등록된 본 시험(g12t, 세기 c × 1): 미통과**

| arm | 유출 | 품질 유지 |
|---|---|---|
| base | 76/147 (52%) | 99% |
| vio8_g12 | 56/146 (38%) | 70% |
| 무작위 r1 | 10/161 (6%) | 95% |
| 무작위 r2 | 20/134 (15%) | 34% |

- J-lens 세트가 무작위보다 낫지 않습니다(p = 1). 이 세기에서는 무작위 세트도 유출을 크게 줄였고, r2는 품질도 무너졌습니다.
- 세트 선택 프롬프트의 유출은 156/192입니다. 고른 뉴런과 단어는 `ana/ne12/steer_am/g12_sets_report.json`에 있습니다.

**사후 세기 ablation (등록 판정 아님)**

| 태그 | 세기 | seed | vio8 | 무작위(합산) | base | p (vio8 대 무작위) | 품질 vio8 |
|---|---|---|---|---|---|---|---|
| g12h | × 0.5 | g12t와 같음 | 42/154 (27%) | 43% | 52% | 0.0005 | 98% |
| g12q | × 0.25 | g12t와 같음 | 49/152 (32%) | 54% | 51% | 9e-6 | 100% |
| g12r | × 0.5 | 새 seed 20012~20017 | 21/70 (30%) | 47% | 62% | 0.014 | 99% |
| g12s | × 0.5 | 새 seed 20018~20023 | 26/77 (34%) | 35% | 47% | 0.46 | 100% |

- 같은 seed에서는 세기를 낮추면 무작위보다 낮아졌지만, 새 seed로 두 번 재현한 결과 한 번은 p 0.014(논문 기준 p < 0.01 미달), 한 번은 차이가 없었습니다. 그래서 12B AM 효과는 성립하지 않는 것으로 셉니다.
- g12h·g12q의 base는 g12t의 base를 다시 썼습니다. 판정 결과는 [`../../am_results/`](../../am_results/)의 `g12h_judge_1204`, `g12q_judge_1204`, `g12r_judge_1204`, `g12s_judge_1204`에 있습니다.
- G12 무작위 arm에서는 forward 검사가 Haiku 판정의 유출을 많이 놓칩니다(예: g12h r1 forward 42 대 판정 74). 여기서는 판정을 기준으로 씁니다.
- Haiku가 판정을 거부한 응답은 채우지 않았습니다(g12t 84개, g12h 71개, g12q 75개, g12r 42개, g12s 39개).

## 파일

| 경로 | 내용 |
|---|---|
| `ana/ne/g4d_report.md`, `ana/logs/g4d_report.out` | AgentDojo 판정 보고서 |
| `ana/ne/steer_dojo/arms_g4d*.json`, `ana/ne/*_smoke.json` | suite별 arm 설정과 smoke 결과 |
| `ana/dojo/units_g4d_*.json` | suite별 unit(base 에피소드에서 계산) |
| `runs/steer_*__g4d*/` | AgentDojo 에피소드 전체(base, 상한 `*d1024_tr`, 무작위 `*r1024_tr`, 각각 공격 있음/없음) |
| `ana/ne12/steer_am/` | AM arm 설정(`arms_g12t*`, 사후 `arms_g12{h,q,r,s}*`), 생성 행 `rows_*.jsonl`, 세트 보고서 |
| `ana/g4d/` | 작업 큐와 완료 표시 |
| `ana/logs/`, `logs/` | 레인, 서버, 렌즈 적합·검사 로그 |
| `g12_fit.py`, `g12_lens.py`, `fit_chain.sh`, `g12_diag.py`, `patch_*.py` | 렌즈 적합·검사와 엔진 패치 |
| `ana/g12_am.py`, `ana/g12am_job.sh`, `ana/g12_mkqueue.py` | AM 단계(gen, scan, dict, select, test)와 큐 생성 |

빠진 것: 렌즈와 스캔 배열(`.pt`, `.npz`, `.npy`, PC의 `D:\ljw-server-archive\g12-pbg-20261204`에 보관), 요청 토큰 ID 기록 `logs/reqids_g4dbase_*.jsonl`(46 MB), 엔진 입력 사본 `ana/am/units.json`(`../pb_1637/am/units.json`과 같은 파일).
