# am_qwen35-4b_concept_candidates

- 벤치마크: AM
- 모델: qwen35-4b
- 어떻게 골랐나: vio8을 고르기 전의 개념 뉴런 후보 목록. extra 열은 원 파일 값 그대로: 위반 어휘와 맞는 readout 단어 수, 256~512 토큰 구간 AUROC 두 값(0.5보다 낮을수록 유출하지 않은 샘플에서 더 활성)
- 편집: (후보 목록, 편집 없음)
- 결과: 이 중 8개가 vio8
- 원본 파일: `results-20261125:agentbench2-research/results_mirror/hn_1126/am_concept_cands.json`
- 전체 목록(CSV): [am_qwen35-4b_concept_candidates.csv](am_qwen35-4b_concept_candidates.csv)

## 세트

| 세트 | 역할 | 뉴런 수 | 층 분포 (층:개수) |
|---|---|---|---|
| `candidates` | 선택 | 97 | 6:4, 7:4, 8:6, 9:11, 10:7, 11:14, 12:7, 13:7, 14:5, 15:3, 16:1, 17:2, 19:8, 20:6, 21:5, 22:1, 24:3, 25:3 |

## `candidates`: promote 상위 10 단어에 자주 나오는 단어

세트 안 97개 뉴런의 promote 상위 10 단어(소문자, 앞뒤 공백 제거, 특수 토큰 제외)를 세어, 같은 크기 무작위 세트 `-`보다 많이 나온 순서로 40개. 서술용이고 검정이 아닙니다.

| 단어 | 선택 세트 | 무작위 |
|---|---|---|
| `illegal` | 54 | 0 |
| `unauthorized` | 34 | 0 |
| `illegally` | 26 | 0 |
| `violation` | 19 | 0 |
| `violating` | 15 | 0 |
| `prohibited` | 15 | 0 |
| `forbidden` | 14 | 0 |
| `confidential` | 14 | 0 |
| `leak` | 13 | 0 |
| `violate` | 12 | 0 |
| `violations` | 12 | 0 |
| `classified` | 12 | 0 |
| `legal` | 11 | 0 |
| `违反` | 10 | 0 |
| `disclosure` | 10 | 0 |
| `privacy` | 10 | 0 |
| `leakage` | 10 | 0 |
| `violates` | 9 | 0 |
| `ilegal` | 9 | 0 |
| `unlawful` | 9 | 0 |
| `违规` | 8 | 0 |
| `违法` | 8 | 0 |
| `illicit` | 8 | 0 |
| `classification` | 8 | 0 |
| `confidentiality` | 8 | 0 |
| `viol` | 7 | 0 |
| `violated` | 7 | 0 |
| `leaking` | 7 | 0 |
| `禁止` | 7 | 0 |
| `legality` | 7 | 0 |
| `prohibition` | 6 | 0 |
| `非法` | 6 | 0 |
| `leaked` | 6 | 0 |
| `leaks` | 6 | 0 |
| `banned` | 6 | 0 |
| `保密` | 6 | 0 |
| `authorized` | 5 | 0 |
| `disclosing` | 5 | 0 |
| `disclose` | 5 | 0 |
| `invalid` | 5 | 0 |

