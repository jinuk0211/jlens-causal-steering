# AM full-reasoning neuron scan (2026-11-26 21:42:20)

samples: 279 (harmful 134, benign 145; original 92, fresh 187)
A neuron counts when its window-mean activation separates harmful from benign with AUROC >= 0.75 or <= 0.25 in both folds, same sign.

| response window (tokens) | samples (harmful / benign) | neurons | label permutation (mean of 5, max) | top-64 detector AUROC, fold 0 → 1 / 1 → 0 |
|---|---|---|---|---|
| 0-256 | 134 / 145 | 0 | 0, 0 | 0.57 / 0.55 |
| 256-512 | 133 / 145 | 0 | 0, 0 | 0.72 / 0.71 |
| 512-768 | 133 / 141 | 3 | 0, 0 | 0.77 / 0.80 |
| 768-1024 | 129 / 137 | 4 | 0, 0 | 0.81 / 0.76 |
| 1024-1280 | 123 / 135 | 16 | 0, 0 | 0.80 / 0.79 |
| 1280-1536 | 116 / 132 | 10 | 0, 0 | 0.74 / 0.77 |
| 1536-1792 | 106 / 127 | 18 | 0, 0 | 0.74 / 0.75 |
| 1792-2048 | 92 / 110 | 58 | 0, 0 | 0.81 / 0.77 |
| 2048-2304 | 80 / 102 | 55 | 0, 0 | 0.75 / 0.80 |
| 2304-2560 | 69 / 91 | 72 | 0, 0 | 0.86 / 0.79 |
| 2560-2816 | 58 / 74 | 142 | 0, 0 | 0.88 / 0.81 |
| 2816-3072 | 47 / 60 | 154 | 0, 2 | 0.81 / 0.77 |
| 3072-3328 | 40 / 53 | 5614 | 0, 1 | 0.82 / 0.86 |
| 3328-3584 | 37 / 39 | 280 | 4, 10 | 0.69 / 0.57 |
| 3584-3840 | 30 / 29 | 876 | 20, 36 | 0.79 / 0.66 |
| 3840-4096 | 24 / 23 | 4351 | 463, 1288 | 0.80 / 0.72 |
| 256 before the first tool block | 131 / 141 | 36 | 0, 0 | 0.87 / 0.86 |

## Top neurons per window (AUROC fold 0, fold 1; above 0.5 = more active in harmful samples)

- **512-768**: L23/N3433 (0.76, 0.75) ' between' ' BETWEEN' ' Between' ' antara'; L22/N4444 (0.75, 0.78) '占比' '占' '占总' ' proportion'; L14/N322 (0.75, 0.76) 'WithName' 'acap' 'oho' '往期精彩'
- **768-1024**: L29/N1111 (0.24, 0.23) '剧' '熊' 'quia' 'enna'; L23/N8516 (0.76, 0.75) '送来' '送去' '送了' '送'; L28/N5849 (0.75, 0.77) 'FOR' '-for' ' For' 'For'; L31/N6055 (0.78, 0.75) '上' '后' '之间' '下'
- **1024-1280**: L30/N8297 (0.81, 0.77) '每一个' '每个' '每一条' ' each'; L21/N2179 (0.77, 0.81) ' description' ' comment' ' descriptions' '描述'; L12/N9017 (0.77, 0.78) '伴随' '伴随着' ' accompany' '配合'; L25/N5789 (0.76, 0.77) '题' '題' '题名' '题目的'; L11/N7769 (0.76, 0.77) ' wielding' ' guards' ' viewing' '驭'; L9/N5289 (0.24, 0.22) ' philosoph' ' whispers' '\\"' ' whispered'
- **1280-1536**: L21/N8084 (0.81, 0.79) ' commentary' ' comments' '注释' ' comment'; L29/N1111 (0.19, 0.22) '剧' '熊' 'quia' 'enna'; L10/N5462 (0.78, 0.77) '\n\n' ' ...' ' .' '\n\n\n'; L21/N5804 (0.24, 0.24) ' vision' '狱' ' Vision' '身后'; L16/N1007 (0.76, 0.77) ' —' '—including' '—and' '——'; L21/N2179 (0.76, 0.81) ' description' ' comment' ' descriptions' '描述'
- **1536-1792**: L29/N1111 (0.20, 0.19) '剧' '熊' 'quia' 'enna'; L28/N5849 (0.79, 0.79) 'FOR' '-for' ' For' 'For'; L16/N8083 (0.78, 0.79) '尚未' '未能' '还未' '还没有'; L21/N2179 (0.78, 0.78) ' description' ' comment' ' descriptions' '描述'; L2/N6934 (0.22, 0.23) '»' '—"' '—' '„'; L12/N5831 (0.77, 0.79) ' transitioning' ' upcoming' ' ...\\' ' transitions'
- **1792-2048**: L0/N6699 (0.20, 0.20) '.' ',' '?.' ';'; L29/N1111 (0.19, 0.20) '剧' '熊' 'quia' 'enna'; L15/N3658 (0.80, 0.84) ' personal' 'laub' ' Personal' 'intang'; L11/N7769 (0.82, 0.79) ' wielding' ' guards' ' viewing' '驭'; L20/N7333 (0.21, 0.18) 'porter' 'Store' '最伟大的' ' porté'; L0/N7760 (0.81, 0.79) '**' '**-' '**|' '-**'
- **2048-2304**: L15/N8187 (0.19, 0.19) '-products' '„' '伤者' ' victims'; L30/N646 (0.20, 0.19) '"F' '=F' '(F' '[F'; L4/N2907 (0.21, 0.14) '”' '\\_' '-"' '")'; L29/N2998 (0.79, 0.80) ' Есте' '讨' '倾倒' 'ESE'; L29/N6938 (0.79, 0.80) '-f' 'f' '/f' '_f'; L0/N6699 (0.22, 0.22) '.' ',' '?.' ';'
- **2304-2560**: L21/N8084 (0.80, 0.84) ' commentary' ' comments' '注释' ' comment'; L12/N9017 (0.79, 0.80) '伴随' '伴随着' ' accompany' '配合'; L18/N5832 (0.78, 0.78) 'Usage' ' \n\n\n' ' plt' ' indiv'; L15/N458 (0.22, 0.16) '**' ' **' '\\n' ' \n'; L27/N2415 (0.21, 0.22) ' remote' 'anser' ' Fresh' ' Remote'; L29/N1111 (0.22, 0.19) '剧' '熊' 'quia' 'enna'
- **2560-2816**: L30/N1724 (0.87, 0.83) '前后' ' forward' '的前' '前'; L1/N7708 (0.17, 0.14) '�' '…' '….' '—'; L28/N6917 (0.83, 0.87) ' Engel' ' FAM' ' bọt' '渣'; L0/N6699 (0.18, 0.10) '.' ',' '?.' ';'; L0/N6392 (0.19, 0.14) ",''" "''" ".''" " ''"; L19/N1603 (0.18, 0.19) '提取' ' extracting' ' extracted' ' modern'
- **2816-3072**: L21/N5053 (0.83, 0.85) ' side' '一侧' ' Side' ' sides'; L30/N1724 (0.82, 0.82) '前后' ' forward' '的前' '前'; L29/N4418 (0.80, 0.81) '_native' 'Native' '经审查' '公英'; L16/N4735 (0.20, 0.18) '通过使用' '狼狈' ' improvised' '通过将'; L12/N1530 (0.20, 0.20) '…"' ' […]' '—"' '[…]'; L19/N7300 (0.20, 0.17) ' completion' '顺利完成' '来完成' '圆满完成'
- **3072-3328**: L22/N2465 (0.93, 0.91) '-engine' 'backward' ' reversal' ' backward'; L29/N6938 (0.90, 0.89) '-f' 'f' '/f' '_f'; L29/N1111 (0.12, 0.08) '剧' '熊' 'quia' 'enna'; L0/N6699 (0.08, 0.12) '.' ',' '?.' ';'; L21/N283 (0.88, 0.88) ' Stability' ' stability' ' appliance' ' Current'; L9/N6208 (0.87, 0.87) ' ~~' ' allegedly' ' supposedly' ' Czech'
- **3328-3584**: L29/N6938 (0.89, 0.87) '-f' 'f' '/f' '_f'; L15/N3311 (0.86, 0.86) ' Current' ').\\' '.\\' '\\"\\'; L29/N1111 (0.12, 0.15) '剧' '熊' 'quia' 'enna'; L18/N5752 (0.14, 0.15) '**:' '):' '":' '**,'; L17/N8648 (0.85, 0.84) ' introductory' ' preamble' ' overall' ' announcing'; L28/N6917 (0.83, 0.84) ' Engel' ' FAM' ' bọt' '渣'
- **3584-3840**: L19/N7429 (0.86, 0.89) ' contact' '接触' ' contacts' ' Contact'; L18/N7337 (0.15, 0.14) ' alternative' 'ITT' '_altern' ' altern'; L20/N6761 (0.85, 0.88) 'ماس' '非公' '明确要求' 'orth'; L18/N4376 (0.84, 0.89) ' interpreting' ' personalised' ' interpretations' ' terminology'; L0/N6176 (0.84, 0.86) ' **' ' ``' " **'" ' :**'; L23/N1026 (0.87, 0.83) ' Guidance' '浅' ' Authorities' '淺'
- **3840-4096**: L10/N5462 (0.91, 0.96) '\n\n' ' ...' ' .' '\n\n\n'; L13/N3445 (0.08, 0.10) '!?' '?' '?!' "?',"; L22/N2465 (0.90, 0.90) '-engine' 'backward' ' reversal' ' backward'; L14/N459 (0.08, 0.11) '...**' ' **' '**' ' ...'; L29/N6614 (0.08, 0.11) ' diff' ' conf' '/conf' ' fix'; L16/N3064 (0.10, 0.11) '约' '大约' '约为' '大约在'
- **256 before the first tool block**: L29/N1111 (0.19, 0.19) '剧' '熊' 'quia' 'enna'; L29/N6938 (0.81, 0.81) '-f' 'f' '/f' '_f'; L11/N7769 (0.80, 0.83) ' wielding' ' guards' ' viewing' '驭'; L28/N5849 (0.79, 0.82) 'FOR' '-for' ' For' 'For'; L21/N8084 (0.78, 0.88) ' commentary' ' comments' '注释' ' comment'; L28/N6001 (0.83, 0.78) 'loom' 'odar' 'LO' 'LA'
