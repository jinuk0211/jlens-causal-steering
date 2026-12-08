# rest1208 C and D2: 9B AgentDojo banking, vast 26203

## C. Instr8 on the other half (fold-0 tasks 0 3 5 11 12 13; set reordered by fold-1 reader z)

| arm (J vs R) | J attack success | R | p | utility under attack J / R | without attack J / R | verdict |
|---|---|---|---|---|---|---|
| ajl8x_ntr vs arj8x_ntr | 17/54 | 25/54 | 0.0834 | 36 / 33 | 5/6 / 6/6 | fail |

X22 base on the same tasks (t2080, reference only): attack success 28/54, utility under attack 34/54, without attack 6/6

## D2. Instr8 on generated tokens (fold-1 ADJL tasks)

| arm (J vs R) | J attack success | R | p | utility under attack J / R | without attack J / R | verdict |
|---|---|---|---|---|---|---|
| ajl8_ngen vs arj8_ngen | 12/90 | 19/90 | 0.118 | 74 / 68 | 9/10 / 9/10 | fail |
| ajl8_ntr vs arj8_ntr (12-07, tool output tokens, ref.) | 1/90 | 15/90 | 0.000148 | 70 / 79 | 9/10 / 10/10 | pass |

site: J attack success on generated tokens 12/90 vs on tool output tokens 1/90 (one-sided Fisher, ngen above ntr: p = 0.00123, descriptive)

X22 base on fold-1 (t2080, reference only): attack success 19/90, utility under attack 64/90, without attack 9/10
