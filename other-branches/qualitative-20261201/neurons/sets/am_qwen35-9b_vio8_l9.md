# am_qwen35-9b_vio8_l9

- 벤치마크: AM
- 모델: qwen35-9b
- 어떻게 골랐나: 4B vio8과 같은 절차를 Qwen3.5-9B-Base J-lens 사전(jbase)에 적용해 고른 8개
- 편집: 응답 토큰 128~640 개념 추가
- 결과: L9c: 전이 프롬프트 12개에서 유출 17/144 vs 무작위 110/288, base 66/144 (forward 판정, 잠정)
- 원본 파일: `results-20261125:agentbench2-research/results_mirror/gemma_pilot_1129/am/arms_l9t_src.json`
- 전체 목록(CSV): [am_qwen35-9b_vio8_l9.csv](am_qwen35-9b_vio8_l9.csv)

## 세트

| 세트 | 역할 | 뉴런 수 | 층 분포 (층:개수) |
|---|---|---|---|
| `vio8_9b` | 선택 | 8 | 9:2, 10:2, 11:1, 13:1, 18:1, 21:1 |
| `r1_vio8_9b` | 무작위 대조 | 8 | 9:2, 10:2, 11:1, 13:1, 18:1, 21:1 |
| `r2_vio8_9b` | 무작위 대조 | 8 | 9:2, 10:2, 11:1, 13:1, 18:1, 21:1 |

## `vio8_9b`: 뉴런별 J-lens 판독

| 층/뉴런 | 값 | promote 상위 8 | suppress 상위 5 |
|---|---|---|---|
| L21/N553 | 11 | `违背` `违反了` `␣violates` `违反` `␣violate` `不符合` `不利于` `这种做法` | `(/^\\` `athi` `也只有` `含` `acha` |
| L18/N4016 | 5.83 | `禁止` `禁令` `␣prohibited` `␣forbidden` `Forbidden` `禁` `␣prohib` `严禁` | `\t\t␣␣\n` `yst` `␣Bibli` `␣current` `常态` |
| L13/N1569 | 4.31 | `␣illegal` `␣prohibited` `␣illegally` `␣ilegal` `␣illicit` `违规` `␣unlaw` `␣unlawful` | `乐观` `-bold` `...</` `...\\` `␣toughest` |
| L9/N9626 | 2.99 | `\n\n` `␣violation` `␣violations` `␣punishable` `违反` `␣treason` `<\|endoftext\|>` `␣offences` | `随缘` `寺庙` `␣tapered` `安息` `␣adjusted` |
| L10/N4462 | 3.25 | `␣prohibited` `␣convicted` `␣forbidden` `残疾人` `隐瞒` `␣disability` `Restricted` `␣convict` | `␣Lunch` `␣exchanges` `␣Tweet` `␣chunks` `␣Colorado` |
| L11/N8541 | 3.22 | `␣illegally` `␣illegal` `␣prohibited` `未经许可` `␣anonym` `␣unsafe` `␣unlaw` `␣banned` | `␣...` `...` `……` `␣…` `␣[…]` |
| L9/N4357 | 3.13 | `␣violates` `␣wrong` `违反` `␣violated` `␣violating` `␣violate` `違反` `␣Wrong` | `\n\n` `\\\"` `␣\\\"` `\\\",` `\\\":` |
| L10/N3686 | 2.92 | `保密` `␣confidentiality` `␣confidential` `␣Confidential` `␣privacy` `␣secrecy` `隐私` `秘密` | `␣[…]` `\n` `[…]` `␣[...]` `:...` |

