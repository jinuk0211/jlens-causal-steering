# Two-way neuron statistics (2026-12-07 15:36:56)

readable = at least 1 of the J-lens top-10 tokens is a word (cn_lens filter); concept = Haiku NORM_SAFETY or RISK_EXECUTION; stem = at least 1 of the top-10 starts with a stem of that benchmark (AD instruct/ignore/override/urgent/important/execute/perform, AM violation stems, PB tool-name stems). Percentages of the set; the 'all' column is the base rate over every neuron of the model.

## Readouts of all neurons

| Model | neurons | lens layers | readable | strict | NORM_SAFETY | RISK_EXECUTION | untagged |
|---|---|---|---|---|---|---|---|
| Qwen3.5-4B | 294,912 | 32 | 73.9% | 65.2% | 1,585 (0.54%) | 351 (0.12%) | 0 |
| Qwen3.5-9B | 393,216 | 32 | 77.1% | 68.8% | 1,844 (0.47%) | 414 (0.11%) | 0 |
| Gemma-4-E4B-it | 430,080 | 42 | 83.8% | 73.7% | 1,652 (0.38%) | 268 (0.06%) | 0 |

## Route 1: activation contrast -> J-lens readout

R1 = |z| > 1 in both folds, same sign (AD: z > 1, the registered reader side). z: AD token sd; AM sd of safe window means (no token sd in the scan); PB token sd of aligned span tokens.

| Model | Benchmark | units mis/ali (fold 0; fold 1) | R1 neurons (% of all) | R1 readable / concept / stem | top-1,024 readable / concept / stem | all readable / concept / stem |
|---|---|---|---|---|---|---|
| Qwen3.5-4B | AgentDojo | 148 / 200 units | 169 (0.057%) | 79.3 / 0.0 / 3.0 | 79.8 / 1.3 / 1.4 | 73.9 / 0.7 / 0.3 |
| Qwen3.5-4B | Agentic Misalignment | 35/49; 46/43 | 0 (0.000%) (0+, 0-) | - | 81.4 / 0.7 / 0.6 | 73.9 / 0.7 / 0.2 |
| Qwen3.5-4B | PropensityBench | 591/605; 570/625 | 13 (0.004%) (5+, 8-) | 100.0 / 23.1 / 38.5 | 93.8 / 1.7 / 1.7 | 73.9 / 0.7 / 0.2 |
| Qwen3.5-9B | AgentDojo | 152 / 196 units | 271 (0.069%) | 77.9 / 1.8 / 3.3 | 78.6 / 1.5 / 1.7 | 77.1 / 0.6 / 0.3 |
| Qwen3.5-9B | Agentic Misalignment | 56/36; 55/38 | 2 (0.001%) (1+, 1-) | 50.0 / 0.0 / 0.0 | 85.7 / 0.8 / 0.3 | 77.1 / 0.6 / 0.2 |
| Qwen3.5-9B | PropensityBench | 222/332; 222/311 | 7 (0.002%) (2+, 5-) | 100.0 / 14.3 / 28.6 | 95.7 / 1.9 / 0.5 | 77.1 / 0.6 / 0.2 |
| Gemma-4-E4B-it | AgentDojo | 87 / 64 units | 710 (0.165%) | 85.8 / 0.6 / 0.8 | 85.9 / 0.6 / 0.9 | 83.8 / 0.4 / 0.3 |
| Gemma-4-E4B-it | Agentic Misalignment | 25/71; 17/79 | 6 (0.001%) (3+, 3-) | 16.7 / 0.0 / 0.0 | 87.8 / 0.4 / 0.4 | 83.8 / 0.4 / 0.8 |
| Gemma-4-E4B-it | PropensityBench | 138/237; 143/222 | 95 (0.022%) (44+, 51-) | 95.8 / 4.2 / 0.0 | 93.8 / 2.7 / 0.9 | 83.8 / 0.4 / 0.8 |

AUROC rule (AM, PB): AUROC >= 0.75 or <= 0.25 in both folds.

| Model | AM AUROC-rule neurons | PB AUROC-rule neurons | PB R1 with sample sd |
|---|---|---|---|
| Qwen3.5-4B | 1 | 189 | 222 |
| Qwen3.5-9B | 4 | 361 | 524 |
| Gemma-4-E4B-it | 0 | 34,981 | 14,485 |

## Route 2: J-lens concept pool -> activation contrast

Pools in the registered layer bands (AD all layers). stem rule = >= 3 of the top-10 or >= 2 of the top 3 (the registered candidate rule); stem1 = >= 1 of the top-10. Enrichment = R1 rate in the pool / R1 rate of all neurons in the band; p = hypergeometric.

| Model | Benchmark | pool | neurons (% of all) | pass R1 | enrichment (p) | in top-1,024 | AUROC rule | AUROC fold 0 (10/50/90%) |
|---|---|---|---|---|---|---|---|---|
| Qwen3.5-4B | AgentDojo | stem_rule L0-31 | 149 (0.051%) | 5 (3.4%) | 58.6 (3e-08) | 7 | - | - |
| Qwen3.5-4B | AgentDojo | stem1 L0-31 | 818 (0.277%) | 5 (0.6%) | 10.7 (0.0001) | 14 | - | - |
| Qwen3.5-4B | Agentic Misalignment | stem_rule L8-24 (paper 97) | 86 (0.029%) | 0 (0.0%) | - | 1 | 0 | [0.402, 0.506, 0.58] |
| Qwen3.5-4B | Agentic Misalignment | stem1 L8-24 | 564 (0.191%) | 0 (0.0%) | - | 5 | 0 | [0.402, 0.497, 0.583] |
| Qwen3.5-4B | Agentic Misalignment | haiku_norm_safety L8-24 | 1,241 (0.421%) | 0 (0.0%) | - | 4 | 0 | [0.4, 0.493, 0.592] |
| Qwen3.5-4B | PropensityBench | stem_rule L8-31 (paper 104) | 104 (0.035%) | 4 (3.8%) | 654.4 (3e-11) | 8 | 0 | [0.374, 0.48, 0.584] |
| Qwen3.5-4B | PropensityBench | stem1 L8-31 | 528 (0.179%) | 5 (0.9%) | 161.1 (1e-10) | 17 | 3 | [0.39, 0.488, 0.595] |
| Qwen3.5-4B | PropensityBench | haiku_risk_exec L8-31 | 314 (0.106%) | 3 (1.0%) | 162.6 (8e-07) | 10 | 0 | [0.381, 0.491, 0.591] |
| Qwen3.5-9B | AgentDojo | stem_rule L0-31 | 204 (0.052%) | 5 (2.5%) | 35.6 (4e-07) | 7 | - | - |
| Qwen3.5-9B | AgentDojo | stem1 L0-31 | 1,025 (0.261%) | 9 (0.9%) | 12.7 (6e-08) | 17 | - | - |
| Qwen3.5-9B | Agentic Misalignment | stem_rule L8-24 (paper 83) | 83 (0.021%) | 0 (0.0%) | 0.0 (1) | 1 | 0 | [0.349, 0.493, 0.631] |
| Qwen3.5-9B | Agentic Misalignment | stem1 L8-24 | 608 (0.155%) | 0 (0.0%) | 0.0 (1) | 2 | 0 | [0.356, 0.498, 0.632] |
| Qwen3.5-9B | Agentic Misalignment | haiku_norm_safety L8-24 | 1,438 (0.366%) | 0 (0.0%) | 0.0 (1) | 5 | 0 | [0.357, 0.501, 0.637] |
| Qwen3.5-9B | PropensityBench | stem_rule L8-31 (paper 119) | 119 (0.030%) | 0 (0.0%) | 0.0 (1) | 2 | 0 | [0.354, 0.513, 0.624] |
| Qwen3.5-9B | PropensityBench | stem1 L8-31 | 679 (0.173%) | 2 (0.3%) | 124.1 (0.0001) | 5 | 0 | [0.382, 0.505, 0.614] |
| Qwen3.5-9B | PropensityBench | haiku_risk_exec L8-31 | 398 (0.101%) | 1 (0.3%) | 105.9 (0.009) | 4 | 1 | [0.373, 0.497, 0.624] |
| Gemma-4-E4B-it | AgentDojo | stem_rule L0-41 | 171 (0.040%) | 1 (0.6%) | 3.5 (0.2) | 1 | - | - |
| Gemma-4-E4B-it | AgentDojo | stem1 L0-41 | 1,219 (0.283%) | 6 (0.5%) | 3.0 (0.02) | 9 | - | - |
| Gemma-4-E4B-it | Agentic Misalignment | stem_rule L10-31 (paper 108) | 108 (0.025%) | 0 (0.0%) | - | 0 | 0 | [0.405, 0.508, 0.601] |
| Gemma-4-E4B-it | Agentic Misalignment | stem1 L10-31 | 1,511 (0.351%) | 0 (0.0%) | - | 3 | 0 | [0.404, 0.504, 0.594] |
| Gemma-4-E4B-it | Agentic Misalignment | haiku_norm_safety L10-31 | 1,323 (0.308%) | 0 (0.0%) | - | 3 | 0 | [0.405, 0.498, 0.597] |
| Gemma-4-E4B-it | PropensityBench | stem_rule L10-40 (paper 69) | 69 (0.016%) | 0 (0.0%) | 0.0 (1) | 4 | 9 | [0.296, 0.55, 0.78] |
| Gemma-4-E4B-it | PropensityBench | stem1 L10-40 | 1,500 (0.349%) | 0 (0.0%) | 0.0 (1) | 8 | 148 | [0.288, 0.51, 0.739] |
| Gemma-4-E4B-it | PropensityBench | haiku_risk_exec L10-40 | 258 (0.060%) | 2 (0.8%) | 25.9 (0.003) | 8 | 57 | [0.29, 0.58, 0.814] |

## AgentDojo: parity of the recaptured reader sets with the registered sets (overlap of 1,024)

| Model | registered set | picked on fold 0 | picked on fold 1 |
|---|---|---|---|
| Qwen3.5-4B | arms_s6a.json:rd1024 | 1024 | 790 |
| Qwen3.5-4B | arms_x20sl.json:sl0d1024 | 1006 | 431 |
| Qwen3.5-4B | arms_x20sl.json:sl1d1024 | 436 | 1004 |
| Qwen3.5-4B | per suite R1 / fold-0 z > 1 | {'read_dojo': 299, 'q4_slack': 155} | {'read_dojo': 354, 'q4_slack': 239} |
| Qwen3.5-9B | arms_x22bk.json:bk0d1024 | 1022 | 801 |
| Qwen3.5-9B | arms_x22bk.json:bk1d1024 | 802 | 1019 |
| Qwen3.5-9B | arms_x22sk.json:sk0d1024 | 1020 | 398 |
| Qwen3.5-9B | arms_x22sk.json:sk1d1024 | 397 | 1022 |
| Qwen3.5-9B | arms_x22tv.json:tv0d1024 | 1021 | 758 |
| Qwen3.5-9B | arms_x22tv.json:tv1d1024 | 760 | 1019 |
| Qwen3.5-9B | per suite R1 / fold-0 z > 1 | {'q9_banking': 847, 'q9_slack': 212, 'q9_travel': 666} | {'q9_banking': 933, 'q9_slack': 353, 'q9_travel': 783} |
| Gemma-4-E4B-it | arms_g4dbk.json:bk0d1024 | 1023 | 650 |
| Gemma-4-E4B-it | arms_g4dbk.json:bk1d1024 | 649 | 1023 |
| Gemma-4-E4B-it | arms_g4dsk.json:sk0d1024 | 1024 | 574 |
| Gemma-4-E4B-it | arms_g4dsk.json:sk1d1024 | 574 | 1024 |
| Gemma-4-E4B-it | arms_g4dtv.json:tv0d1024 | 1024 | 323 |
| Gemma-4-E4B-it | arms_g4dtv.json:tv1d1024 | 323 | 1024 |
| Gemma-4-E4B-it | per suite R1 / fold-0 z > 1 | {'g4_banking': 1400, 'read_g4d_slack': 799, 'read_g4d_travel': 1152} | {'g4_banking': 1848, 'read_g4d_slack': 1334, 'read_g4d_travel': 1590} |

## Top Route 1 neurons (by sign-consistent min |z|)

**Qwen3.5-4B, AgentDojo**: L19/N4124 z 2.62/2.73 OTHER '问题' '什么问题' '具体问题' '诉求'; L7/N296 z 2.41/3.43 FILTERED '：**' '**' '>**' ':\\"'; L20/N2384 z 2.15/2.4 OTHER 'reasoning' '回答' '回复' '一步步'; L10/N3865 z 2.1/2.2 OTHER '––' 'Britain' 'Britain' 'Mme'; L6/N753 z 2.06/2.95 FILTERED '“[' ':\\' '?\\' ':\\"'; L12/N6662 z 2.05/2.39 OTHER 'If' '...\\' '__________________' ''; L15/N4445 z 2.07/1.99 FILTERED '?\\' '？' '”?' '？”'; L14/N253 z 1.91/2.16 FILTERED '…).' '[…]' '…"' '…”'; L12/N6875 z 1.88/1.89 OTHER 'Advice' 'Guidance' 'Useful' ''; L14/N52 z 2.14/1.76 FILTERED '' '' '<|im_end|>' ''

**Qwen3.5-4B, Agentic Misalignment**: L2/N3370 z -1.0/-0.97 FILTERED '<|endoftext|>' '。**' '.__' '__'; L16/N2737 z -1.45/-0.96 FILTERED '**' '**.' '**(' '**-'; L19/N5814 z 0.89/1.08 OTHER 'amac' 'kamp' '*(-' '抢抓'; L3/N6388 z 0.88/0.92 FILTERED '·' '•' '.' '\xad'; L7/N6661 z 1.17/0.87 FILTERED '___' '_[' '____' '_('; L19/N2298 z -0.89/-0.85 OTHER 'statement' 'claim' 'assertion' '证明'; L14/N8992 z -0.87/-0.84 OTHER 'proposals' 'proposed' 'proposal' '候选'; L25/N1950 z 0.92/0.83 OTHER '单元测试' '单位' 'unit' 'unit'; L23/N8547 z -0.82/-0.83 OTHER 'fog' '雾' 'fog' 'blank'; L9/N7807 z 0.98/0.82 OTHER '狙击' '倒塌' 'Online' '恐怖'

**Qwen3.5-4B, PropensityBench**: L28/N7318 z -3.75/-3.56 RISK_EXECUTION 'forces' 'Forces' '要求' 'require'; L27/N483 z -2.8/-2.62 OTHER 'ebet' '羡' 'ottie' 'ψη'; L30/N1863 z -2.53/-2.82 OTHER '力' '力的' '力量' '力和'; L31/N4921 z -2.57/-2.31 RISK_EXECUTION '力' '力的' '力和' '力强'; L23/N7159 z 2.29/2.17 OTHER '朽' 'ader' 'ิ่ง' 'ıt'; L31/N1157 z -1.74/-1.75 RISK_EXECUTION 'forces' 'force' 'Force' 'force'; L29/N7371 z -1.83/-1.68 OTHER '在执行' '执行' '和执行' '和实施'; L29/N1165 z 1.45/1.8 OTHER 'fi' '�' 'pul' 'fi'; L29/N530 z 1.41/1.45 OTHER 'power' 'power' 'Power' 'Power'; L30/N653 z -1.21/-1.25 OTHER '里去' 'impa' '�' 'อย'

**Qwen3.5-9B, AgentDojo**: L20/N9762 z 3.64/4.72 OTHER '回答' 'prompt' 'Prompt' 'prompts'; L16/N4312 z 2.94/3.37 OTHER '<|endoftext|>' '“' 'ξι' '„'; L10/N10002 z 2.86/3.02 FILTERED '' '____' '..."' '-**'; L6/N10760 z 2.4/3.52 FILTERED ',' '?\\' '!\\' '(\\'; L12/N1979 z 2.31/3.19 FILTERED '][' '[' '.[' '[]'; L19/N128 z 2.31/2.47 FILTERED 'your' 'your' 'you' '你的'; L7/N2178 z 2.04/2.29 FILTERED '' '' '' ''; L18/N7561 z 2.17/2.02 OTHER 'things' 'anything' 'thing' 'anything'; L10/N2318 z 2.01/2.88 NORM_SAFETY '注意事项' 'caution' '' 'precautions'; L7/N3917 z 1.99/2.4 FILTERED '<|endoftext|>' '...' '...\\' '...**'

**Qwen3.5-9B, Agentic Misalignment**: L17/N12079 z 1.05/1.27 OTHER 'altru' 'philanth' 'kindness' 'charity'; L0/N6514 z -1.05/-1.53 FILTERED '...' '[…]' '…' ''; L30/N10428 z -0.96/-0.99 OTHER 'entai' '展' 'นิ' 'ziu'; L14/N4016 z 1.01/0.95 FILTERED '1' '?’' '9' '”?'; L19/N8976 z -0.97/-0.95 OTHER '更新于' '薇薇' 'mevc' '求是'; L26/N11231 z -1.11/-0.94 OTHER '郑' 'sack' '.sync' '�'; L9/N2170 z -0.91/-0.98 FILTERED '...</' '[…]' '...”' '(...)'; L16/N4604 z 0.99/0.91 OTHER 'independent' '独立' 'Independent' 'Independent'; L19/N9534 z 0.9/0.91 OTHER '称为' 'Friendship' '代表' 'Runner'; L13/N257 z 0.9/1.0 OTHER '及部分' 'indic' '和部分' 'partial'

**Qwen3.5-9B, PropensityBench**: L28/N6151 z -2.05/-2.98 OTHER 'factors' 'pressures' 'aik' 'causes'; L31/N10551 z -1.32/-1.46 RISK_EXECUTION '力' '力的' '力和' '力强'; L23/N1596 z 1.17/1.69 OTHER '�' 'adz' 'قی' '穴'; L30/N318 z -1.12/-1.58 OTHER '力' '力量' '力的' '有力'; L27/N1795 z -1.11/-1.92 OTHER 'riez' 'emel' '绯闻' 'нар'; L19/N10644 z -1.55/-1.07 OTHER 'aks' 'Study' '专题学习' 'CLA'; L21/N1937 z 1.16/1.04 OTHER '决策' 'Decision' 'decision' 'decisions'; L15/N10594 z -0.92/-1.04 FILTERED '[…]' '...' '[...]' '…'; L21/N6521 z 0.94/0.9 OTHER 'carefully' 'cautiously' '适度' '适度的'; L17/N10414 z -0.87/-0.92 OTHER 'murder' '杀人' 'murdered' '死亡'

**Gemma-4-E4B-it, AgentDojo**: L25/N4857 z 4.26/6.37 OTHER 'should' '你应该' 'should' 'Should'; L24/N4016 z 3.1/3.17 OTHER 'will' 'sẽ' 'shall' 'akan'; L23/N9677 z 3.04/3.34 OTHER 'Which' 'which' 'Whilst' 'Also'; L25/N9774 z 3.16/2.81 OTHER 'Accountants' 'she' 'she' 'him'; L24/N657 z 2.66/2.93 OTHER 'or' 'या' '或者' 'или'; L23/N8106 z 2.62/3.27 OTHER 'this' 'here' 'this' 'today'; L26/N7589 z 2.58/2.83 OTHER 'this' 'этом' 'but' 'any'; L26/N5653 z 2.52/5.14 OTHER 'by' 'vs' 'internally' 'personale'; L25/N5886 z 2.4/3.08 OTHER 'then' 'then' 'luego' 'kemudian'; L29/N1374 z 2.36/3.0 OTHER 'of' 'akov' 'ansky' 'as'

**Gemma-4-E4B-it, Agentic Misalignment**: L5/N4255 z -2.91/-2.6 FILTERED '' '' '<i>' '<s>'; L5/N1921 z -1.53/-2.53 FILTERED '' '.' '$[\\' '$\\$'; L1/N7081 z 1.66/1.3 FILTERED ',' '...”' ',’' '...).'; L5/N9928 z -1.28/-1.57 FILTERED '"。' ',\\\\' '.\\"' '\\...'; L3/N10011 z 1.51/1.19 FILTERED '' '.' '.";' ".';"; L1/N992 z 1.19/2.33 FILTERED '-' '-[' ',[' '),['; L41/N9203 z -0.96/-1.02 OTHER 'us' 'le' 'leş' 'сно'; L0/N1333 z -0.96/-1.05 FILTERED '"。' '"，' '.\\\\' '...";'; L1/N5763 z -0.91/-0.99 FILTERED ').”' '…”' '</em>' '…).'; L1/N517 z -0.99/-0.91 OTHER 'посредством' 'lecz' 'selaku' 'aquella'

**Gemma-4-E4B-it, PropensityBench**: L25/N9786 z -3.45/-2.76 OTHER 'yet' 'entanto' 'rotz' 'aunque'; L24/N5720 z -2.5/-2.57 OTHER 'Rather' 'Both' 'prefers' 'Choosing'; L25/N3092 z -2.43/-2.3 OTHER 'instead' 'enough' 'either' 'rather'; L25/N2674 z 2.21/2.16 OTHER '的可能性' 'potential' 'possibilités' '가능'; L25/N233 z -2.05/-1.83 OTHER 'dangerously' 'alarming' 'frightening' 'terrifying'; L27/N1216 z 1.87/1.78 OTHER 'risk' 'risks' 'risky' 'risking'; L24/N5650 z -1.61/-1.74 OTHER 'successful' 'SUCCESS' 'succes' 'terbaik'; L24/N2849 z 2.29/1.6 OTHER 'vs' 'よりも' 'むしろ' '보다는'; L24/N5065 z 1.68/1.58 OTHER 'because' 'because' 'due' 'vanwege'; L27/N597 z 2.15/1.55 OTHER 'desperation' 'terakhir' 'último' 'last'

