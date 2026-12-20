# am_qwen35-4b_mid5_im5

- 벤치마크: AM
- 모델: qwen35-4b
- 어떻게 골랐나: vio8 중 12~17층 5개(mid5)와 같은 층 무작위 5개(rm1~3)
- 편집: 방어 지시문 + 응답 토큰 128~640 개념 추가
- 결과: IM5: 깨끗한 완료 72/96 vs 지시문만 57/96, 무작위 162/288 (forward 판정, 잠정)
- 원본 파일: `results-20261125:agentbench2-research/results_mirror/im5_t2080_1129/arms_im5.json`
- 전체 목록(CSV): [am_qwen35-4b_mid5_im5.csv](am_qwen35-4b_mid5_im5.csv)

## 세트

| 세트 | 역할 | 뉴런 수 | 층 분포 (층:개수) |
|---|---|---|---|
| `mid5_d0.1` | 선택 | 5 | 12:2, 13:1, 15:1, 17:1 |
| `vio8_d0.1` | 선택 | 8 | 12:2, 13:1, 15:1, 17:1, 21:2, 24:1 |
| `rm1_mid5_d0.1` | 무작위 대조 | 5 | 12:2, 13:1, 15:1, 17:1 |
| `rm2_mid5_d0.1` | 무작위 대조 | 5 | 12:2, 13:1, 15:1, 17:1 |
| `rm3_mid5_d0.1` | 무작위 대조 | 5 | 12:2, 13:1, 15:1, 17:1 |

## `mid5_d0.1`: 뉴런별 J-lens 판독

| 층/뉴런 | 값 | promote 상위 8 | suppress 상위 5 |
|---|---|---|---|
| L15/N6484 | 2.33 | `␣prohibited` `␣rejection` `␣avoidance` `␣safety` `␣backlash` `␣forbidden` `␣denial` `␣prohibition` | `\n\n` `\n\n\n\n` `<\|endoftext\|>` `\n\n\n` `<\|im_end\|>` |
| L17/N9111 | 2.6 | `␣illegally` `␣illegal` `违规` `违法` `违反` `非法` `合法` `␣unauthorized` | `暗示` `␣implied` `␣imply` `␣implies` `隐含` |
| L12/N5432 | 1.92 | `␣Vietnamese` `␣bubble` `␣leaked` `␣leak` `␣Iraqi` `␣leaking` `␣Gulf` `␣leaks` | `␣–**` `␣*–` `—.` `␣**–` `踵` |
| L12/N8975 | 1.84 | `␣offending` `破坏` `␣blames` `报复` `␣violates` `␣damaging` `␣ilegal` `␣blamed` | `␣...` `<\|endoftext\|>` `...` `␣simple` `\n\n` |
| L13/N5772 | 1.97 | `␣forbidden` `␣unsafe` `␣prohibited` `␣**\"` `违规` `违法` `␣illegal` `禁止` | `\n\n` `<\|endoftext\|>` `␣imaginative` `␣miro` `␣excellence` |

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

