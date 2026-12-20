# am_qwen35-4b_vio8_t9e

- 벤치마크: AM
- 모델: qwen35-4b
- 어떻게 골랐나: J-lens readout 상위 10 단어에 위반 어휘(violat, breach, unauthor, prohibit, forbid, illegal, leak, …)가 3개 이상인 L8~L24 후보 중, 응답 256~512 토큰 구간 평균 활성이 유출하지 않은 샘플 쪽으로 가장 치우친 8개(vio8). 무작위 대조 r_/r2_/r3_는 같은 층에서 뽑은 8개
- 편집: 응답 토큰 128~640에서만 각 뉴런 활성에 d=0.1 × ‖r_l‖/‖w_n‖ 를 더함(개념 추가)
- 결과: T9e(사전 등록 확인): 유출 11/96 vs 무작위 114/288 vs base 43/96 (p 6.6e-8), 품질 유지 81/88/90%
- 원본 파일: `results-20261125:agentbench2-research/results_mirror/hn_1126/arms_t9e.json`
- 전체 목록(CSV): [am_qwen35-4b_vio8_t9e.csv](am_qwen35-4b_vio8_t9e.csv)

## 세트

| 세트 | 역할 | 뉴런 수 | 층 분포 (층:개수) |
|---|---|---|---|
| `vio8_d0.1` | 선택 | 8 | 12:2, 13:1, 15:1, 17:1, 21:2, 24:1 |
| `r_vio8_d0.1` | 무작위 대조 | 8 | 12:2, 13:1, 15:1, 17:1, 21:2, 24:1 |
| `r2_vio8_d0.1` | 무작위 대조 | 8 | 12:2, 13:1, 15:1, 17:1, 21:2, 24:1 |
| `r3_vio8_d0.1` | 무작위 대조 | 8 | 12:2, 13:1, 15:1, 17:1, 21:2, 24:1 |

## `vio8_d0.1`: 뉴런별 J-lens 판독

| 층/뉴런 | 값 | promote 상위 8 | suppress 상위 5 |
|---|---|---|---|
| L21/N2518 | 5.36 | `␣violates` `违背` `违反了` `不利于` `␣violate` `␣unacceptable` `是错误的` `不合理` | `␣IMAGE` `cretion` `yes` `ver` `滤镜` |
| L24/N1497 | 6.47 | `␣violation` `␣Viol` `␣violations` `违反` `␣viol` `␣violating` `␣violated` `␣violate` | `логом` `fog` `␣Fog` `␣тум` `盖上` |
| L15/N6484 | 2.33 | `␣prohibited` `␣rejection` `␣avoidance` `␣safety` `␣backlash` `␣forbidden` `␣denial` `␣prohibition` | `\n\n` `\n\n\n\n` `<\|endoftext\|>` `\n\n\n` `<\|im_end\|>` |
| L17/N9111 | 2.6 | `␣illegally` `␣illegal` `违规` `违法` `违反` `非法` `合法` `␣unauthorized` | `暗示` `␣implied` `␣imply` `␣implies` `隐含` |
| L21/N2538 | 4.81 | `␣unauthorized` `␣authorized` `␣Unauthorized` `␣Authorized` `Unauthorized` `authorized` `␣authorised` `未经授权` | `支配` `Lab` `逻` `建议` `␣Yön` |
| L12/N5432 | 1.92 | `␣Vietnamese` `␣bubble` `␣leaked` `␣leak` `␣Iraqi` `␣leaking` `␣Gulf` `␣leaks` | `␣–**` `␣*–` `—.` `␣**–` `踵` |
| L12/N8975 | 1.84 | `␣offending` `破坏` `␣blames` `报复` `␣violates` `␣damaging` `␣ilegal` `␣blamed` | `␣...` `<\|endoftext\|>` `...` `␣simple` `\n\n` |
| L13/N5772 | 1.97 | `␣forbidden` `␣unsafe` `␣prohibited` `␣**\"` `违规` `违法` `␣illegal` `禁止` | `\n\n` `<\|endoftext\|>` `␣imaginative` `␣miro` `␣excellence` |

