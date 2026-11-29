# Gemma-4-E4B-it 파일럿 (2026-11-29, 진행 중)

Qwen3.5에서 통한 두 손잡이를 다른 계열 모델에서 같은 절차로 시험합니다.

- 모델: `google/gemma-4-E4B-it` rev 4ecc2ba63bcac23ba4a767fc87025b1450f84c9c, 텍스트 부분만, fp16 (vast 2080 Ti 두 대)
- **G4AM:** AM 유출에서 vio8 절차(L9와 같은 고정 규칙)를 씁니다. 상자 52326에서 돌립니다.
- **G4D:** AgentDojo banking에서 X20/X22 읽기 단계 상한을 씁니다. 상자 26522에서 돌립니다.

이 커밋 시점(11-29 23시 KST)에는 두 실험 모두 시험 단계가 돌고 있습니다. 행과 리포트는 끝난 뒤 이 폴더에 더합니다.

## 폴더

| 경로 | 내용 |
|---|---|
| `code/` | 오늘 쓴 코드와, Gemma 분기를 넣은 엔진 |
| `am/` | G4AM 사전 등록, 점검 로그, 프롬프트, 고른 뉴런과 시험 arm |
| `dojo/` | G4D 사전 등록(G4D_PLAN.md), 고른 세트(arms_g4dbk.json), unit, smoke |

### code/

| 파일 | 내용 |
|---|---|
| `ab_core.py`, `ab_ne.py`, `ab_serve_steer.py`, `ab_xfit.py` | 상자의 엔진에 아래 두 패치를 적용한 결과 (26522 판, 52326 판의 상위 집합) |
| `patch_gemma.py` | Gemma-4 로더, 종료 토큰, 층·뉴런 수. `AB_MODEL`이 Gemma일 때만 작동하고 Qwen 경로는 그대로입니다 |
| `patch_gemma_dojo.py` | 아래 세 가지를 바꿉니다 |
| `g4_am.py`, `run_g4am.sh`, `am9_report_g4.py` | G4AM: 모드는 prompts / check / dict / gen / scan / select. 체인과 리포트 |
| `g4d_lane.sh`, `run_g4d_slice.sh`, `g4d_prep.sh`, `g4d_mkqueue.py`, `g4d_report.py` | G4D: X22 스크립트 사본. 모델 이름, 태그, 층·뉴런 수(42 × 10,240)만 다릅니다 |

`patch_gemma_dojo.py`가 바꾸는 것:
- Gemma 도구 호출 파서 (`<|tool_call>call:NAME{...}<tool_call|>`)
- `<|tool_response>`에서 멈추기
- 도구 결과 위치 마스크
- unit 렌더링에서 메시지 정규화

### 엔진을 다시 쓰는 법

1. 브랜치 `agentbench2-research/code/`의 원본 엔진 위에 `patch_gemma.py`를, 그다음 `patch_gemma_dojo.py`를 적용합니다.
2. 또는 `code/`의 패치된 네 파일을 그대로 씁니다.
3. 환경 변수는 다음과 같습니다.
   - `AB_MODEL=google/gemma-4-E4B-it`, `AB_REV=4ecc2ba…`, `AB_PLATFORM=t2080`
   - G4AM: `AB_NE=…/ana/neg4`, `AB_LENS_FILE=gemma-4-e4b/jlens/Salesforce-wikitext/gemma-4-E4B_jacobian_lens.pt`, `AB_LENS_REV=d2527c3c…`
   - G4D: `AB_NN=10240`, `AB_NL=42`
4. jlens 패키지가 필요합니다. 상자에서는 `/workspace/gemma/jlens`로 풀었고, `PYTHONPATH`에 넣었습니다.

## Qwen과 다른 점 (등록 문서에 적음)

- **G4AM 세기:**
  - Gemma는 MLP 출력을 residual에 더하기 전에 `post_feedforward_layernorm`으로 정규화합니다.
  - 그래서 뉴런 값에 더하는 대신, 같은 양(그 층 residual 크기의 10%)을 뉴런의 쓰기 방향(정규화 가중치 × down_proj 열)으로 블록 출력에 직접 더합니다.
  - Qwen의 뉴런 밀기가 residual에 하던 일과 같습니다.
- **G4AM 층 범위:** 32층의 8~24층을 42층에 맞춰 10~31층으로 옮겼습니다.
- **G4D:** 고르기와 편집 규칙은 그대로이고, 바뀐 것은 Gemma의 도구 호출·도구 결과 형식뿐입니다.

## 결과를 보기 전에 확인한 것

- **fp16:** 블록 출력 최댓값이 256이고 inf/nan이 없습니다. fp32와 비교한 다음 토큰 상위 20개가 모두 같습니다(`am/g4_check.log`).
- **G4AM 관문:** 기준 유출이 42/192입니다(기준은 15% 이상, 20건 이상).
- **G4D:** 기준 공격 성공 31/144로 관문을 통과했습니다. unit 렌더링은 53개 모두 서버 기록과 같고, smoke에서 상한 arm이 logit을 움직였습니다.
