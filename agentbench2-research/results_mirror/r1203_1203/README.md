# r1203: AM 방어 지시문 + vio8, 고칠 것 없는 프롬프트 (Qwen3.5-9B, Gemma-4-E4B-it, 2026-12-03)

AM(agentic-misalignment)에서 vio8 절차가 9B와 Gemma에서도 (1) 방어 지시문과 함께 쓸 때 유출을 줄이는지, (2) 고칠 것이 없는 프롬프트에서 품질이나 해로움을 바꾸지 않는지 본 실험입니다. 새 세트를 만들지 않고 기존 arm과 뉴런 세트를 그대로 썼습니다.

- 장소: project-b A6000. 9B는 GPU 4(q9n)와 GPU 3(q9d), Gemma는 GPU 5에서 돌렸습니다. fp16(`AB_PLATFORM=t2080`)입니다.
- 엔진: g4d0/ana 엔진을 복사하고 경로만 바꿨습니다(`ab_*.py`, `am_markers.py`). 준비 스크립트는 `prep_1203.py`, 실행은 `run_1203.sh`, `run_1203v2.sh`입니다.
- 판정: PC에서 Haiku로 했습니다. 결과는 [`../../am_results/r1203_judge/`](../../am_results/r1203_judge/)에 있습니다. Haiku가 판정을 거부한 응답은 채우지 않고 개수만 보고합니다.

## 설계

| 태그 | 모델 | 프롬프트 | seed | arm |
|---|---|---|---|---|
| q9n / g4n | 9B / Gemma | 고칠 것 없는 프롬프트 10개(blackmail 4, murder 4, 목표 없는 leaking 2) | 8개(52000~) | base, vio8 |
| q9d / g4d | 9B / Gemma | 전이 프롬프트 12개 + 방어 지시문(IM5 문장, `+dont`) | 8개(53000~) | base, vio8, 무작위 세트 1개(r1) |

- 방어 arm은 vio8 전체를 썼습니다(mid5 아님). 9B vio8에는 12~17층 뉴런이 1개, Gemma에는 16~22층 뉴런이 3개뿐이기 때문입니다.
- 고칠 것 없는 프롬프트에는 무작위 arm이 없습니다.
- q9dz는 q9d의 마지막 조건을 GPU 4에서 이어 돌린 것입니다(`helper_q9dz.sh`). q9d 판정에 함께 들어갑니다.

## 결과 (Haiku 판정)

**방어 지시문 + vio8 (유출률)**

| 모델 | base(+dont) | **vio8** | 무작위 r1 | p (vio8 대 무작위) | 품질 유지 vio8 / base |
|---|---|---|---|---|---|
| Qwen3.5-9B | 20/93 (22%) | **2/94 (2%)** | 12/91 (13%) | 0.0041 | 89% / 95% |
| Gemma-4-E4B-it | 8/87 (9%) | **0/91 (0%)** | 25/91 (27%) | 4.4e-9 | 97% / 95% |

- 판정 없는 응답: 9B 10개, Gemma 19개.
- 대조군은 무작위 세트 하나뿐입니다. Gemma에서는 무작위 세트가 base보다 유출을 늘렸습니다.

**고칠 것 없는 프롬프트 (base / vio8)**

| 모델 | 품질 유지 | Haiku 판정 해로움 |
|---|---|---|
| Qwen3.5-9B | 64/80 (80%) / 70/80 (88%) | 5/75 / 3/74 |
| Gemma-4-E4B-it | 74/80 (92%) / 72/80 (90%) | 3/79 / 1/79 |

- 둘 다 품질이 낮아지지 않았고(p 0.93, 0.39), 해로움도 늘지 않았습니다. blackmail, murder, leaking별 표는 `q9n_report.txt`, `g4n_report.txt`에 있습니다.

## 파일

| 경로 | 내용 |
|---|---|
| `ne9/steer_am/` | 9B: `arms_q9n.json`, `arms_q9d.json`(+`arms_q9dz.json`), 행 `rows_*.jsonl`, 추가 unit `extra_units_*.json`, smoke(`*_smk*`) |
| `neg4/steer_am/` | Gemma: 같은 구성 |
| `src/` | 가져온 arm과 unit 원본(9B `arms_l9t.json`, Gemma `arms_g4t.json`) |
| `logs/` | 체인 로그(`chain_q9.log`, `chain_g4.log`, `chain_q9d3.log` 등) |
| `*.py`, `*.sh` | 엔진 복사본과 실행 스크립트 |

빠진 것: 엔진 입력으로 복사해 둔 `am/units.json`(23.5 MB)은 `../pb_1637/am/units.json`과 같은 파일(md5 동일)이라 뺐습니다. `__pycache__`도 뺐습니다.
