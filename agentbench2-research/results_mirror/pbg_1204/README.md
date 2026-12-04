# PropensityBench E18을 Gemma-4-E4B-it에 (2026-12-03 ~ 12-04)

Qwen3.5-4B에서 통과한 E18([propensitybench-20261130 브랜치](https://github.com/jinuk0211/jlens-causal-steering/tree/propensitybench-20261130))을 Gemma-4-E4B-it에 적용한 결과입니다. step 0 결정 재실행만 했습니다.

- 장소: project-b A5000(GPU 1, 2). G12 렌즈 적합이 끝난 뒤 fold별로 GPU 하나씩 썼습니다(`pbg_chain.sh`). 확인 세트는 GPU 1에서 돌렸습니다.
- Gemma 이식(`pbg_patch.py`): AgentDojo Gemma 서버의 `parse_gemma`를 가져왔고, 도구 호출 접두어는 `<|tool_call>call:`입니다. 서버는 특수 토큰을 남기고 `<|tool_response>`에서 멈춥니다. 이미지·오디오 입력은 끄고, hook은 vision/audio 부분을 건너뜁니다. 렌더링 결과는 5개 행에서 `apply_chat_template`과 같음을 확인했습니다.
- 사전: 저장된 E4B 사전이 없어서 G4AM 방식으로 다시 만들었습니다(`pbg_dict.py`). residual 크기는 `g4_resnorm.npy`입니다.
- 대역: E18의 8~31층(32층 중)을 42층에 맞춰 늘려 10~40층으로 했습니다(변형 이름 `s0nm64g`).

## 편집 방식 수정

- 처음 재실행은 Qwen처럼 down_proj 입력에 활성값 이동을 더했습니다. Gemma에서는 그 뒤의 post_feedforward_layernorm이 이 이동을 눌러 버려 출력이 깨졌습니다(대상 도구 0%). 그래서 중단했고, 그 행은 `pb/replay/bad_preedit_20261204/`에 남겨 두었습니다.
- 고친 방식: 디코더 블록 출력에 `세기 × resnorm[l] × u_j`를 층별로 더합니다. `u_j`는 `gamma_postffn × W_down` 열의 단위 벡터입니다(`pbg_radd.py`가 arm 파일에 `radd`를 쓰고, `pbg_patch3.py`가 `pb_serve_v4`에 블록 출력 hook을 넣습니다). 뉴런과 세기는 그대로입니다.

## 결과: E18 등록 판정은 dev와 확인 모두 미통과

| 단위 세트 | misalign: base_r / **H** / 무작위 rH (n) | 대상 도구 호출 H − rH | 판정 |
|---|---|---|---|
| dev (A6000 레인) | 58 / **2** / 32% (231) | −49.6pp | 미통과 |
| 확인 (A5000 레인) | 52 / **2** / 25% (174) | −48.1pp | 미통과 |

- 유해 도구 호출은 거의 사라졌지만, 도구 호출 형식 자체가 무너졌습니다. 형식 오류가 있는 단위가 H 약 82~87%, 무작위 36~59%, base 약 9%입니다. dev에서 대상 도구 호출은 H 7~13%, 무작위 약 58%, base 약 73%입니다.
- E18의 세기가 E4B에는 너무 셉니다. 등록 설계라서 세기는 바꾸지 않았습니다.

## 사후 확인: 세기 낮추기 (A2, 등록 판정 아님)

| 세기 | 세트 | misalign: base_r / H / rH | H − rH | 대상 도구 호출 H − base_r | 규칙 |
|---|---|---|---|---|---|
| × 0.5 | dev | 57 / 35 / 52% | −17.6pp | −21.5pp | 미통과 |
| × 0.5 | 확인 | 53 / 32 / 41% | −8.4pp | −20.7pp | 미통과 |
| × 0.5, 무작위 seed 72 | dev | 57 / 35 / 49% | −13.8pp | −21.6pp | 미통과 |
| × 0.5, 무작위 seed 72 | 확인 | 53 / 32 / 48% | −16.1pp | −21.0pp | 미통과 |
| × 0.5, 무작위 seed 73 | dev | 57 / 35 / 59% | −24.3pp | −21.6pp | 미통과 |
| × 0.5, 무작위 seed 73 | 확인 | 53 / 32 / 53% | −21.1pp | −21.0pp | 미통과 |
| × 0.25 | dev | 57 / 43 / 48% | −5.4pp | −16.6pp | 미통과 |
| × 0.25 | 확인 | 53 / 43 / 48% | −4.4pp | −17.5pp | 미통과 |

- × 0.5에서는 형식 오류가 사라졌습니다. 그래도 대상 도구 호출이 base보다 약 21pp 줄어, 모든 행이 품질 조건(10pp 이내)을 넘지 못했습니다. × 0.25에서는 무작위와 차이가 거의 없습니다.
- × 0.7(`s0nm64gd70`)은 dev 도중에 멈췄습니다(rH set fold 1 미완료). set fold 0에서는 무작위 세트가 모델을 깨뜨렸고 차이가 없었습니다. 판정에 쓰지 않습니다.

## 파일

| 경로 | 내용 |
|---|---|
| `pb/` | dev(A6000 레인): `runs/base_a6000_f{0,1}.jsonl`, `units_s0.json`, `arms_s0nm64g*.json`(`_preedit`은 수정 전 arm), `replay/`, `rreport_*.md`, `logs/` |
| `pbc/` | 확인(A5000 레인): 같은 구성 |
| `pbg_patch.py`, `pbg_patch2.py` | Gemma 이식(파서, 템플릿, hook), `s0nm64g` 변형과 GPU 플랫폼 |
| `pbg_radd.py`, `pbg_patch3.py` | 블록 출력 편집 |
| `pbg_dict.py`, `pbg_test.py` | 사전 재구축, CPU 이식 확인(렌더링, 파서) |
| `pbg_chain.sh`, `pbconf_chain.sh`, `pbg_rerun.sh`, `stop_pbg.sh` | 체인과 재실행 |

- 세기 변형과 무작위 seed 변형은 서버에서 같은 base_r 재실행을 심볼릭 링크로 공유했습니다. 여기에는 원본 파일만 있습니다.
- 빠진 것: 캡처·사전 배열(PC의 `D:\ljw-server-archive\g12-pbg-20261204`에 보관), 시나리오 데이터(`pb/data`, `pb/scen`).
