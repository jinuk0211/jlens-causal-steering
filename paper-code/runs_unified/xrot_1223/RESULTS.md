# Rotation pre-check results (2026-12-23)

규칙은 [PLAN.md](PLAN.md)에 숫자를 보기 전에 적었습니다. 코드는 `rot_check.py`, 전체 로그는 `rot_log.txt`, 숫자는 `rot_out.json`입니다.
CPU, weight만 썼습니다. Gemma-4-E4B-it 텐서는 `fetch_g4.py`로 필요한 것만 받았습니다(`cache/g4`, 3.4 GB).

## 설정 확인

- **Gemma write 방향:** unit(γ_postffn ⊙ w_j)입니다. 저장된 AM U1 벡터를 뉴런 목록으로 다시 만들면 모든 layer에서 cos 1.000입니다.
  (1+γ)는 0.958, raw w는 0.664였습니다.
- **Gemma lens:** x = ν ⊙ (J v)입니다(J 전치 없음, 1+ν 아님). 저장된 top-10 readout을 120개 중 115개 재현합니다.
- **공유 vocabulary:** 문자열이 같은 token 139,606개입니다. train 80%, held-out 20%로 나눴습니다.

## 맵 검증 (T_map): PASS

| 맵 | held-out top-1 | 짝끼리 평균 cos |
|---|---|---|
| Procrustes (행 정규화) | **0.991** | 0.457 |
| Procrustes (정규화 없음) | 0.991 | 0.456 |
| 짝을 섞어 맞춘 회전 (3회) | 0.0000–0.0001 | 0.001 |
| Haar 무작위 회전 | 0.0000 | 0.000 |
| 찍었을 때 | 0.00004 | |

개념 방향 사이 cos(R m_Q, m_G)는 violation 0.837, failure 0.836, request 0.853입니다.

## 셀별 결과 (cos(R X_Q, X_G); null은 같은 layer·개수·부호·세기의 무작위 뉴런 set 300개)

| 셀 | C1 전체 push | C2 단어 방향 제거 | C3 개념 단어 span 제거 | 무작위 set null 95% |
|---|---|---|---|---|
| AM safety (주) | **0.582** | **0.455** | **0.405** | 0.05–0.06 |
| AD safety | 0.597 | 0.481 | 0.431 | 0.05–0.07 |
| AD request (down) | 0.631 | 0.500 | 0.318 | 0.03–0.04 |
| PB failure (down) | 0.697 | 0.482 | 0.422 | 0.04–0.05 |

- 모든 셀, 모든 통계에서 p_Q = p_G = 1/301, p_map = 1/201입니다. 등록 기준으로 전부 PASS입니다.
- 주 검정 AM safety C2는 PASS입니다. 2차 검정(Holm, 3개)도 전부 PASS입니다.
- 짝을 섞어 맞춘 회전은 평균 0.00, 최대 0.03–0.05입니다.
- 등록 random set끼리의 cos(Q R | G R 등)는 −0.06–+0.08입니다.

## 읽는 법: 등록 결과는 PASS지만 내용은 "같은 개념"입니다

1. **C2/C3 나머지도 같은 개념입니다.** 단어 방향과 영어 개념 단어 span을 빼고 남은 성분을 Gemma vocabulary로 읽어 봤습니다.
   - safety 셀: 法律, 법, قانون, กฎ, luật, peraturan, hukum, legal, law입니다. 여러 언어의 "법/규정"과, stem에 없던 영어 legal/law입니다.
   - PB 셀: success, ready, appropriate, helpful 쪽으로, failure의 반대쪽입니다.
   - AD request 셀: they, their, its, themselves 쪽입니다. 두 모델 모두 2인칭을 누르면 3인칭 쪽으로 갑니다.
   - 그래서 PLAN.md의 "개념 단어 밖의 구조를 공유한다"는 **영어 개념 단어 밖**일 뿐, 개념 밖이 아닙니다. 공유되는 것은 언어를 가리지 않는 같은 개념 방향입니다.
2. **activation 순서는 기여하지 않습니다.** 순서 없는 pool 무작위 draw U0도 U1과 똑같이 맞습니다.
   - AM: Q U1–G U1 0.582, Q U0–G U0 0.593, Q U1–G U0 0.593.
   - AD: 0.597 대 0.648.
   - 즉 family를 넘어 맞는 것은 readout pool이 정한 개념입니다. 각 모델이 자기 activation으로 고른 순서가 아닙니다.
   - pool 자체가 readout 단어로 정의되므로, 이 일치의 상당 부분은 선택 규칙에서 나옵니다.
3. **그래도 의미가 있는 것:** 뉴런 번호나 readout twin으로 맞추면 Qwen3.5-4B와 Gemma는 18개 검정 중 1개만 유의했습니다.
   같은 lever를 basis 없이 회전 하나로 비교하면, 출력 공간에서 cos 0.58–0.70으로 맞습니다(무작위 0.00).
   이것은 Plato's Key와 같은 모양의 그림입니다. 뉴런 축은 공유되지 않지만 방향은 공유됩니다.
4. **한계:** lens가 마지막 layer까지 옮기는 성분만 봤습니다. 출력에 닿지 않는 residual 방향은 이 검정이 볼 수 없습니다.
   activation 순서가 차이를 만든다면 그 부분일 수 있습니다.

## 재현 (CPU, 메모리 약 12 GB, 10분 안팎)

```bash
# 1) Gemma-4-E4B-it 텐서만 받기 (16 GB 파일 중 3.4 GB, HTTP range)
python fetch_g4.py cache/g4
# 2) Gemma J-lens (neuronpedia/jacobian-lens rev d2527c3c) 와 Qwen3.5-4B 가중치·lens는 HF cache에서 읽음
python rot_check.py cache/g4 \
  agentbench2-research/results_mirror/uni_1218/arms \
  agentbench2-research/results_mirror/cn2_local_1208/g4/lens_top10.jsonl.gz \
  rot_out.json
```

## 다음 단계에 주는 의미

- GPU 회전 전이(Gemma → Qwen3.5-4B AM)를 돌리면, 옮겨지는 것은 적어도 다국어 "법/규정" 개념 방향입니다.
  출력 공간 기준으로 U0와 U1이 같으므로, 전이가 통과해도 "순서가 옮겨졌다"가 아니라 "개념 방향이 옮겨졌다"로 읽어야 합니다.
- dvn_1223의 TD(영어 단어 방향 steering)와 겹치는 질문이 됩니다. 두 결과를 같이 봐야 합니다.
- 사후 점검(미등록): U1 − U0 차이 벡터가 family를 넘어 맞는지 보면, 순서가 공유되는지를 출력 공간에서 바로 볼 수 있습니다(CPU 10분).
