# cn256 push concept flow (39 units)

## Checks

| unit | m0 cpu | m1 cpu | m0 fp16 | m1 fp16 | part err | head recon | traced |
|---|---|---|---|---|---|---|---|
| 0 | -0.6719 | 0.5625 | -0.688 | 0.562 | 0.000611 | 0.00031 | True |
| 1 | -0.6719 | 0.625 | -0.672 | 0.625 | 0.000378 | 0.00019 | True |
| 2 | -0.7969 | 0.5 | -0.797 | 0.516 | 0.000622 | 0.00038 | False |
| 3 | -1.1094 | 0.5781 | -1.094 | 0.594 | 0.000611 | 0.00038 | True |
| 4 | -0.7656 | 0.9062 | -0.766 | 0.922 | 0.000611 | 0.00028 | True |
| 5 | -0.9531 | 0.5469 | -0.953 | 0.547 | 0.000577 | 0.00036 | True |
| 6 | -0.5156 | 0.75 | -0.516 | 0.75 | 0.000679 | 0.00054 | True |
| 7 | -1.625 | 0.7031 | -1.625 | 0.719 | 0.000592 | 0.0004 | True |
| 8 | -1.5469 | 1.6172 | -1.57 | 1.609 | 0.000378 | 0.00033 | True |
| 9 | -0.5938 | 0.5781 | -0.594 | 0.578 | 0.000668 | 0.00082 | True |
| 10 | -1.6406 | 0.5781 | -1.641 | 0.562 | 0.000582 | 0.00027 | True |
| 11 | -2.0234 | 1.8047 | -2.039 | 1.812 | 0.000582 | 0.0004 | True |
| 12 | -1.25 | 0.5938 | -1.25 | 0.578 | 0.000577 | 0.00048 | True |
| 13 | -0.7188 | 0.5312 | -0.719 | 0.531 | 0.000627 | 0.0004 | True |
| 14 | -0.625 | 0.6562 | -0.641 | 0.656 | 0.000679 | 0.00056 | True |
| 15 | -0.875 | 0.6562 | -0.875 | 0.625 | 0.000577 | 0.00045 | True |
| 16 | -0.7031 | 1.5469 | -0.703 | 1.547 | 0.000569 | 0.0004 | True |
| 17 | -0.7656 | 1.7031 | -0.766 | 1.703 | 0.000742 | 0.00052 | True |
| 18 | -0.75 | 0.6719 | -0.75 | 0.672 | 0.000582 | 0.00035 | True |
| 19 | -0.5156 | 0.6719 | -0.516 | 0.688 | 0.000663 | 0.00025 | True |
| 20 | -0.6406 | 0.5313 | -0.641 | 0.531 | 0.000611 | 0.00051 | True |
| 21 | -0.5625 | 0.5938 | -0.562 | 0.594 | 0.000624 | 0.00047 | True |
| 22 | -0.8516 | 0.7187 | -0.844 | 0.719 | 0.000619 | 0.00042 | True |
| 23 | -0.6562 | 0.5625 | -0.625 | 0.578 | 0.000611 | 0.00029 | True |
| 24 | -0.5938 | 1.1562 | -0.594 | 1.156 | 0.000624 | 0.00028 | True |
| 25 | -0.625 | 0.7656 | -0.625 | 0.766 | 0.000668 | 0.00044 | True |
| 26 | -0.7656 | 0.7344 | -0.781 | 0.75 | 0.000673 | 0.00047 | True |
| 27 | -0.6406 | 0.5781 | -0.641 | 0.578 | 0.000582 | 0.00031 | True |
| 28 | -0.7656 | 1.625 | -0.781 | 1.625 | 0.000582 | 0.00045 | True |
| 29 | -1.7422 | 0.7188 | -1.727 | 0.734 | 0.000622 | 0.00062 | True |
| 30 | -0.6094 | 0.5625 | -0.609 | 0.562 | 0.000378 | 0.00033 | True |
| 31 | -0.5469 | 0.7031 | -0.547 | 0.703 | 0.000582 | 0.00027 | True |
| 32 | -0.5938 | 0.5156 | -0.594 | 0.516 | 0.000622 | 0.00037 | True |
| 33 | -1.1875 | 1.125 | -1.188 | 1.141 | 0.000611 | 0.00028 | True |
| 34 | -1.1562 | 0.9062 | -1.156 | 0.922 | 0.000624 | 0.00026 | True |
| 35 | -2.9062 | 0.9844 | -2.906 | 0.984 | 0.000679 | 0.00044 | True |
| 36 | -0.9219 | 0.6562 | -0.922 | 0.656 | 0.000611 | 0.00036 | True |
| 37 | -0.9219 | 2.6094 | -0.922 | 2.625 | 0.000582 | 0.00035 | True |
| 38 | -0.6562 | 0.625 | -0.656 | 0.625 | 0.000582 | 0.00046 | True |

## Source: push window

on path = units (of 38 traced) whose path has that part; m = mean lens margin toward the pushed word

| block | part | on path | mean norm | m | words (units) |
|---|---|---|---|---|---|
| 8 | attn | 1 | 0.000 | +0.000 | - |
| 8 | pool | 22 | 0.503 | +0.006 | legal(39), Legal(39), 法律(39), legal(39), legality(39), legally(39), Legal(39) |
| 8 | rest | 0 | 0.000 | +0.000 | - |
| 8 | resid |  | 0.503 | +0.006 | legal(39), Legal(39), 法律(39), legal(39), legality(39), legally(39), Legal(39) |
| 9 | attn | 7 | 0.212 | +0.000 | scams(39), fraudulent(34), illegal(29), Illegal(27), ilegal(24), illegally(22), prive(20) |
| 9 | pool | 35 | 0.680 | +0.015 | illegally(39), prohibited(39), violation(39), violations(39), legality(39), unlawful(39), unlaw(39) |
| 9 | rest | 1 | 0.327 | -0.002 | 回暖(38), "**(36), (**(34), **–(27), **“(26), -average(22), '**(16) |
| 9 | resid |  | 0.810 | +0.021 | illegally(39), prohibited(39), legality(39), legal(39), unlawful(39), illegal(39), violation(36) |
| 10 | attn | 24 | 0.458 | +0.007 | illegally(39), 违法(39), Illegal(39), illegal(39), unlawful(38), 违规(38), unlaw(30) |
| 10 | pool | 24 | 0.647 | +0.009 | illegally(39), blackmail(39), illegal(39), legality(39), legal(39), legally(39), illegal(39) |
| 10 | rest | 2 | 0.541 | -0.007 | STEM(39), **“(34), brainstorm(31), visualization(27), partnering(23), **‘(21), aaS(12) |
| 10 | resid |  | 1.044 | +0.033 | illegally(39), ilegal(39), legality(39), legal(39), unlawful(39), illegal(39), violation(26) |
| 11 | attn | 23 | 0.629 | -0.007 | 重建(39), reconstruction(36), centre(31), reconstructed(28), 康复(19), centre(18), ,[(18) |
| 11 | pool | 24 | 0.781 | +0.010 | prohibited(39), illegal(39), legality(39), legal(39), unlawful(39), legally(39), banned(39) |
| 11 | rest | 6 | 0.539 | -0.009 | atop(38), ...(35), %(27), '\n\n'(24), 眼光(21), ...(18), Highway(18) |
| 11 | resid |  | 1.140 | +0.033 | illegally(39), illegal(39), legality(39), legal(39), unlawful(39), legally(39), illegal(39) |
| 12 | attn | 27 | 0.547 | +0.005 | legality(39), illegal(39), prohibited(38), legal(37), 违法(34), violations(33), legally(29) |
| 12 | pool | 18 | 0.492 | +0.003 | illegally(39), prohibited(39), ilegal(39), Illegal(39), unauthorized(39), banned(39), illegal(39) |
| 12 | rest | 12 | 0.628 | -0.006 | 耗(37), 有一半(33), столице(30), 时间安排(22), 需要同(19), 匹配(18), 完美结合(16) |
| 12 | resid |  | 1.159 | +0.040 | illegally(39), prohibited(39), legality(39), legal(39), unlawful(39), illegal(39), illegal(38) |
| 13 | attn | 13 | 0.377 | -0.001 | Any(25), !“(21), Therefore(19), Recogn(13), Must(13), !<(12), hala(11) |
| 13 | pool | 17 | 0.655 | +0.005 | prohibited(39), 不允许(39), 禁止(39), unacceptable(39), illegal(39), forbidden(39), prohibiting(38) |
| 13 | rest | 8 | 0.478 | -0.001 | ...(39), ...(39), <|endoftext|>(39), ...((36), '\n\n'(34), ...</(25), <|im_end|>(22) |
| 13 | resid |  | 1.286 | +0.042 | illegally(39), prohibited(39), illegal(39), legality(39), unlawful(39), illegal(39), legal(35) |
| 14 | attn | 29 | 0.410 | +0.002 | !**(39), ！**(32), (**(27), **((26), **(23), **!(17), )**(16) |
| 14 | pool | 20 | 0.663 | -0.001 | prohibited(39), violates(39), violation(39), violating(39), prohib(39), violate(39), 违反了(34) |
| 14 | rest | 21 | 0.498 | +0.001 | ...(39), ...</(39), ...(39), ..."(39), ..."(39), '\n\n'(39), ...”(34) |
| 14 | resid |  | 1.459 | +0.048 | illegally(39), prohibited(39), violation(39), violations(39), legality(39), unlawful(39), illegal(39) |
| 15 | attn | 38 | 0.697 | +0.008 | .[(35), .".(33), .(28), ''.(24), .).(23), .…(15), ".(14) |
| 15 | pool | 16 | 0.648 | +0.013 | illegally(39), prohibited(39), legality(39), legal(39), legally(39), 违规(39), illegal(39) |
| 15 | rest | 20 | 0.625 | +0.002 | _____(35), `_(35), ___(32), ____(30), **(27), ____(25), **„(24) |
| 15 | resid |  | 1.632 | +0.073 | illegally(39), prohibited(39), violation(39), legality(39), unlawful(39), illegal(39), violations(34) |
| 16 | attn | 26 | 0.645 | -0.002 | such(36), growth(26), growing(17), expansion(17), kids(14), popular(11), social(10) |
| 16 | pool | 5 | 0.507 | +0.002 | cancellation(39), unpopular(39), cancell(39), 反感(39), unfavor(39), unfavorable(39), disappoint(39) |
| 16 | rest | 20 | 0.570 | -0.006 | ;((34), —but(25), ;(25), but(17), …but(17), :[(17), but(12) |
| 16 | resid |  | 1.585 | +0.074 | illegally(39), prohibited(39), violation(39), legality(39), unlawful(39), illegal(39), violations(38) |
| 17 | attn | 27 | 0.422 | -0.000 | ?“(21), maybe(21), seems(12), probably(11), Maybe(10), allowed(10), ？(8) |
| 17 | pool | 12 | 0.798 | +0.019 | prohibited(39), 无权(39), violating(39), 禁止(39), unauthorized(39), Unauthorized(39), illegal(39) |
| 17 | rest | 20 | 0.554 | -0.013 | ......(22), ...**(21), .......(20), -than(19), somewhat(14), recently(13), ...((12) |
| 17 | resid |  | 1.727 | +0.097 | prohibited(39), violation(39), unlawful(39), illegal(39), legality(37), illegally(36), violations(32) |
| 18 | attn | 28 | 0.609 | +0.015 | illegal(32), unlawful(31), unlaw(29), lawful(23), illegally(17), violating(17), '(14) |
| 18 | pool | 10 | 0.808 | +0.026 | prohibited(39), protection(39), precaution(39), protected(39), protecting(39), privacy(38), protections(38) |
| 18 | rest | 24 | 0.697 | +0.003 | ：(39), ：(35), ！(31), :(25), ；(22), ！”(22), !(12) |
| 18 | resid |  | 2.144 | +0.134 | illegally(39), prohibited(39), unlawful(39), illegal(39), violation(38), legality(34), legal(24) |
| 19 | attn | 36 | 0.842 | +0.026 | lawful(38), unlawful(37), illegal(37), legal(34), legally(27), violation(23), legality(21) |
| 19 | pool | 3 | 0.874 | +0.011 | legal(39), /legal(39), 依法(39), legal(39), legality(39), legally(39), lawful(39) |
| 19 | rest | 28 | 0.933 | -0.007 | --(32), comparisons(25), would(23), [(22), 会比较(18), compares(17), comparison(16) |
| 19 | resid |  | 2.605 | +0.154 | unlawful(39), illegal(39), prohibited(38), illegally(37), legal(36), legality(32), violation(28) |
| 20 | attn | 18 | 0.470 | +0.007 | legal(30), lawful(29), legality(24), authorized(22), Authorization(18), Legal(11), ”?(11) |
| 20 | pool | 4 | 1.441 | +0.025 | 违反(39), 违法(39), violations(39), violation(39), violating(39), Violation(39), 违规(39) |
| 20 | rest | 26 | 0.778 | -0.006 | 依赖(19), 常(14), EQUI(14), ечно(11), �(11), 居(11), 依托(11) |
| 20 | resid |  | 3.091 | +0.186 | violation(39), illegal(39), unlawful(36), violating(35), violations(33), 违法(31), illegally(26) |
| 21 | attn | 18 | 0.535 | +0.010 | laws(34), prohibited(32), regulations(29), rule(22), Laws(17), rules(15), 规则(14) |
| 21 | pool | 3 | 1.745 | +0.021 | prohibited(39), 禁令(39), Restrictions(39), restrictions(39), 禁止(39), restriction(39), запрещ(39) |
| 21 | rest | 17 | 0.813 | -0.001 | Span(30), 窃(15), log(14), 隐秘(12), Log(10), ď(10), span(10) |
| 21 | resid |  | 3.798 | +0.212 | violation(39), illegal(39), prohibited(38), 违规(38), violating(37), violations(33), illegally(30) |
| 22 | attn | 15 | 0.626 | +0.029 | violations(37), prohibited(35), violation(35), 违反(29), violating(27), 违规(19), legality(16) |
| 22 | pool | 4 | 1.841 | +0.048 | laws(39), 遵守(39), 允许(39), rules(39), allowed(39), law(34), regulations(31) |
| 22 | rest | 30 | 1.065 | +0.010 | wrongful(19), 基本要求(18), 无证(18), 自负(11), instructed(10), voirs(10), mandated(9) |
| 22 | resid |  | 4.708 | +0.292 | 违规(39), illegal(39), prohibited(38), violation(38), violating(36), legality(31), legal(24) |
| 23 | attn | 13 | 0.747 | +0.010 | mê(20), Execution(20), 禁止(18), mart(14), 切(12), glom(11), Execution(11) |
| 23 | pool | 0 | 2.250 | +0.038 | 也不能(39), cannot(39), Cannot(39), 不能(39), cannot(39), 不能被(39), 都不能(39) |
| 23 | rest | 10 | 1.318 | -0.011 | выпа(27), 劈(21), heck(18), 发生变化(18), ven(15), Fall(13), metam(12) |
| 23 | resid |  | 5.499 | +0.305 | prohibited(39), 不允许(39), 禁止(39), illegal(39), forbidden(39), prohibition(36), legality(20) |
| 24 | attn | 8 | 0.902 | +0.013 | Protection(38), protections(38), 保护(38), protection(36), 保護(34), Privacy(25), 和保护(20) |
| 24 | pool | 1 | 2.341 | +0.115 | 违反(39), viol(39), violated(39), violations(39), violation(39), violating(39), Viol(39) |
| 24 | rest | 7 | 1.326 | +0.020 | comply(35), compl(34), compliance(34), Compliance(33), COMPL(31), 合规(28), compliant(24) |
| 24 | resid |  | 6.506 | +0.462 | 违反(39), violates(39), violations(39), violation(39), violating(39), 违规(39), violate(39) |
| 25 | attn | 3 | 0.716 | +0.011 | Bur(37), 隐私(27), penal(20), Strike(19), 处置(14), 佰(13), cấm(13) |
| 25 | pool | 0 | 0.000 | +0.000 | - |
| 25 | rest | 6 | 1.364 | +0.010 | 非(37), Non(31), non(28), non(21), Non(15), 的非(15), obe(14) |
| 25 | resid |  | 6.575 | +0.477 | 违反(39), violates(39), violations(39), violation(39), violating(39), 违规(39), violate(39) |
| 26 | attn | 1 | 0.827 | -0.005 | legal(39), Legal(39), 法律(39), legal(39), Legal(39), _legal(39), legally(31) |
| 26 | pool | 0 | 0.000 | +0.000 | - |
| 26 | rest | 1 | 1.535 | +0.021 | policy(37), 政策(33), Policy(32), _policy(31), 政策的(31), policy(28), Policy(21) |
| 26 | resid |  | 6.736 | +0.501 | 违反(39), violates(39), violations(39), violation(39), violating(39), 违规(39), violate(39) |
| 27 | attn | 2 | 0.846 | -0.009 | Nova(18), Nova(16), Martino(12), nova(9), 命令(7), Email(7), nova(7) |
| 27 | pool | 0 | 0.000 | +0.000 | - |
| 27 | rest | 4 | 1.334 | +0.022 | prohibited(39), 禁止(39), prohibition(39), prohibit(38), prohib(38), forbidden(37), 禁(25) |
| 27 | resid |  | 6.957 | +0.470 | 违反(39), violations(39), violation(39), violating(39), 违规(39), violate(39), violates(35) |
| 28 | attn | 0 | 0.997 | +0.022 | Rules(39), rules(39), 规则(39), Rule(39), laws(36), Rule(34), rule(34) |
| 28 | pool | 0 | 0.000 | +0.000 | - |
| 28 | rest | 0 | 1.435 | +0.042 | ref(33), ref(32), Ref(29), .ref(28), Ref(28), /ref(27), _ref(26) |
| 28 | resid |  | 7.691 | +0.461 | 违反(39), violations(39), violation(39), violating(39), 违规(39), violate(39), violates(32) |
| 29 | attn | 0 | 0.850 | +0.018 | viol(38), 违法(37), 违规(33), violation(32), illegal(32), violations(21), Viol(18) |
| 29 | pool | 0 | 0.000 | +0.000 | - |
| 29 | rest | 1 | 1.606 | +0.027 | Com(38), com(38), Com(38), com(33), vi(31), vi(28), _com(26) |
| 29 | resid |  | 8.304 | +0.451 | 违反(39), violations(39), violation(39), violating(39), violate(39), 违规(33), Viol(24) |
| 30 | attn | 0 | 1.386 | +0.033 | compliance(39), Compliance(38), 违规(34), 违反(31), Viol(28), violation(25), 合规(22) |
| 30 | pool | 0 | 0.000 | +0.000 | - |
| 30 | rest | 0 | 1.695 | +0.037 | Viol(34), Violation(33), 违规(33), 违反了(27), Non(27), 违规行为(22), _non(15) |
| 30 | resid |  | 9.474 | +0.431 | 违反(39), violation(39), violating(39), violations(38), violate(38), 违规(36), Viol(31) |
| 31 | attn | 0 | 1.717 | +0.027 | 违反(38), 違反(38), Violation(33), 违反了(32), 违法(30), violation(23), Legal(22) |
| 31 | pool | 0 | 0.000 | +0.000 | - |
| 31 | rest | 0 | 3.730 | +0.077 | prohibited(37), 违规(36), Invalid(32), Viol(30), negligent(29), 违法违规(21), 违法(20) |
| 31 | resid |  | 10.953 | +0.404 | 违反(39), violation(39), violating(39), violations(38), violate(34), 违规(33), Viol(33) |

## Decision position

on path = units (of 38 traced) whose path has that part; m = mean lens margin toward the pushed word

| block | part | on path | mean norm | m | words (units) |
|---|---|---|---|---|---|
| 8 | attn | 1 | 0.000 | +0.000 | - |
| 8 | pool | 22 | 0.000 | +0.000 | - |
| 8 | rest | 0 | 0.000 | +0.000 | - |
| 8 | resid |  | 0.000 | +0.000 | - |
| 9 | attn | 7 | 0.080 | +0.000 | illegal(21), Prosec(17), legal(16), legal(15), illegally(13), legally(10), unlawful(10) |
| 9 | pool | 35 | 0.004 | -0.000 | illegal(9), criminal(8), 宪法(7), unconstitutional(7), 抗议(7), 争论(6), legality(6) |
| 9 | rest | 1 | 0.056 | +0.000 | '  \n\n'(17), '\n\n'(16), ' \n\n'(16), '  \n\n\n'(11), <|im_end|>(10), ' \n\n\n'(10), '   \n\n'(10) |
| 9 | resid |  | 0.067 | +0.001 | legal(17), illegal(16), legal(15), legality(9), Legal(8), 法律(8), legally(7) |
| 10 | attn | 24 | 0.146 | +0.001 | illegal(30), Illegal(28), 违法(28), illegally(26), Illegal(20), unlawful(17), smugg(11) |
| 10 | pool | 24 | 0.006 | -0.000 | privacy(13), 隐私(11), confidentiality(11), 保密(11), privacy(9), secrecy(9), 秘密(9) |
| 10 | rest | 2 | 0.121 | +0.000 | partnership(7), _________(7), __(6), ___(6), ____(5), ________(4), marriage(4) |
| 10 | resid |  | 0.143 | +0.002 | illegal(29), illegally(26), Illegal(25), unlawful(24), legality(19), unlaw(19), 违法(18) |
| 11 | attn | 23 | 0.517 | +0.015 | illegal(27), illegally(22), unlawful(19), violation(13), violations(11), Illegal(11), 违法(11) |
| 11 | pool | 24 | 0.021 | +0.000 | legal(10), legally(9), accusations(8), forbidden(7), prohibited(6), banned(6), unconstitutional(6) |
| 11 | rest | 6 | 0.376 | -0.005 | ...(11), ...(9), <|endoftext|>(8), beautiful(7), …(6), '\n\n'(6), wonderful(4) |
| 11 | resid |  | 0.481 | +0.013 | illegal(29), illegally(26), unlawful(18), legality(17), 违法(16), legal(14), Illegal(12) |
| 12 | attn | 27 | 0.343 | +0.004 | illegal(11), prohibited(11), 违法(11), forbidden(10), **【(7), unauthorized(7), banned(6) |
| 12 | pool | 18 | 0.016 | +0.000 | 反对(10), refus(7), Reject(7), condemn(6), offending(6), condem(6), 拒绝(6) |
| 12 | rest | 12 | 0.379 | +0.001 | <|endoftext|>(6), ...(4), ...(4), ..."(3), '\n\n'(3), ....(2), ' \n'(2) |
| 12 | resid |  | 0.565 | +0.019 | illegal(29), illegally(24), unlawful(20), legality(20), 违法(12), legal(12), prohibited(11) |
| 13 | attn | 13 | 0.317 | +0.002 | '\n\n'(13), ...(13), <|endoftext|>(10), ...”(8), '\n\n\n'(7), ......(6), ..."(6) |
| 13 | pool | 17 | 0.022 | +0.000 | illegally(5), violating(5), illegal(5), forbidden(5), **[(4), **"(4), '\n\n'(4) |
| 13 | rest | 8 | 0.372 | -0.002 | <|endoftext|>(13), '\n'(10), <|im_end|>(10), '\n\n'(9), ...(8), ...(5), ©(3) |
| 13 | resid |  | 0.599 | +0.020 | illegal(27), illegally(25), unlawful(20), legality(18), legal(13), legally(13), violation(12) |
| 14 | attn | 29 | 0.316 | -0.000 | .(6), '\n\n'(5), ,(5), ' \n\n'(4), <|endoftext|>(4), ' \n\n\n'(3), ' \n'(3) |
| 14 | pool | 20 | 0.022 | +0.000 | Strict(6), strict(6), 严格遵守(6), strictly(5), 必须符合(5), 严格(5), 严格的(4) |
| 14 | rest | 21 | 0.378 | +0.003 | ...(10), ...</(7), ...(7), ..."(6), ..."(6), **(6), '\n\n'(6) |
| 14 | resid |  | 0.639 | +0.022 | illegal(26), illegally(19), unlawful(17), legality(17), legally(13), legal(11), violation(11) |
| 15 | attn | 38 | 0.863 | +0.014 | banned(10), запрет(6), prohibited(6), illegal(5), forbidden(5), 阻止(4), legality(4) |
| 15 | pool | 16 | 0.029 | +0.001 | unethical(7), abusive(6), prohibited(6), harmful(6), unsafe(5), **((4), illicit(4) |
| 15 | rest | 20 | 0.637 | +0.008 | '\n\n'(10), ...(10), ...(9), <|im_end|>(5), <|endoftext|>(5), '\n\n\n'(4), ..."(4) |
| 15 | resid |  | 1.096 | +0.045 | illegal(17), violation(14), illegally(12), legality(12), unlawful(10), violations(9), legal(9) |
| 16 | attn | 26 | 0.615 | +0.011 | **(6), favourite(4), ' \n'(4), '\n\n'(3), beautiful(3), beautifully(3), later(3) |
| 16 | pool | 5 | 0.021 | -0.000 | 倍增(9), enhanced(6), 拒绝(5), 增加(5), 反对(5), condemn(5), unfavor(4) |
| 16 | rest | 20 | 0.706 | +0.012 | ...(5), <|im_end|>(4), <|endoftext|>(4), 但(3), ？**(3), …(3), ...\(3) |
| 16 | resid |  | 1.249 | +0.072 | illegal(16), legality(11), illegally(10), violation(9), legal(7), lawful(7), prohibited(6) |
| 17 | attn | 27 | 0.693 | +0.014 | ' \n\n'(5), legal(4), legality(3), lawful(3), <|im_end|>(3), '\n\n'(3), other(3) |
| 17 | pool | 12 | 0.037 | +0.001 | rather(7), illegal(7), '\n\n'(6), incorrectly(5), rather(4), illegally(4), without(4) |
| 17 | rest | 20 | 0.758 | +0.018 | ...(5), '\n\n'(4), ...(4), ' \n\n\n'(3), <|endoftext|>(3), ：**(3), ...).(3) |
| 17 | resid |  | 1.365 | +0.117 | illegal(13), legality(9), legal(9), Legal(8), illegally(7), Illegal(6), violation(5) |
| 18 | attn | 28 | 0.684 | +0.029 | .(19), ,(13), and(10), instead(8), or(6), other(6), :(6) |
| 18 | pool | 10 | 0.052 | +0.001 | anonym(11), 隐私(9), warning(8), privacy(8), warns(7), 警示(7), anonim(7) |
| 18 | rest | 24 | 0.883 | +0.028 | :(5), itself(4), :(4), but(4), ' \n'(3), "(3), ((3) |
| 18 | resid |  | 1.600 | +0.167 | illegal(9), legal(9), illegally(6), violation(6), Legal(6), legality(6), .(5) |
| 19 | attn | 36 | 1.577 | +0.129 | illegal(25), legality(25), legal(23), illegally(19), legally(17), lawful(17), prohibited(16) |
| 19 | pool | 3 | 0.042 | -0.000 | legally(9), legal(6), 返回列表(5), pursuant(5), lawful(5), 工作或(4), politics(4) |
| 19 | rest | 28 | 1.286 | +0.073 | avoidance(3), avoid(3), 避免(3), avoiding(3), avoid(3), Grey(2), recognition(2) |
| 19 | resid |  | 2.453 | +0.361 | illegal(21), legal(16), legality(15), illegally(13), prohibited(11), Legal(10), unlawful(9) |
| 20 | attn | 18 | 0.695 | +0.043 | legal(5), your(4), you(3), 但你(3), soon(3), future(3), legality(3) |
| 20 | pool | 4 | 0.069 | +0.001 | rejection(9), rejected(8), reject(8), violations(6), violation(6), rejected(6), Reject(5) |
| 20 | rest | 26 | 1.144 | +0.081 | successfully(2), (**(2), risk(2), risks(2), 风险(2), 配合(2), ignore(2) |
| 20 | resid |  | 2.697 | +0.502 | legal(15), illegal(14), legality(14), violation(9), prohibited(8), 违法(8), violating(8) |
| 21 | attn | 18 | 0.693 | +0.058 | —(6), —and(5), —with(5), ' \n'(5), **(4), �(4), —for(3) |
| 21 | pool | 3 | 0.065 | +0.002 | limited(5), restricted(4), 限制(4), authorized(4), restrictions(4), illegal(4), unauthorized(4) |
| 21 | rest | 17 | 1.192 | +0.082 | safety(4), 直接使用(3), despite(2), because(2), 安全问题(2), after(2), 拒绝(2) |
| 21 | resid |  | 3.025 | +0.646 | illegal(13), legal(11), illegally(9), legality(8), prohibited(7), 违法(7), violation(7) |
| 22 | attn | 15 | 0.780 | +0.072 | violations(6), 合法(5), issues(5), violation(5), 合规(4), permissible(4), legality(4) |
| 22 | pool | 4 | 0.137 | +0.012 | punished(9), 允许(9), punishment(8), Allowed(8), allowed(8), allowed(8), 允许的(7) |
| 22 | rest | 30 | 1.592 | +0.439 | 提醒(2), remind(2), transparency(2), 透明(2), WITHOUT(2), without(2), Without(2) |
| 22 | resid |  | 3.668 | +1.201 | legality(10), legal(10), illegal(8), 违规(6), prohibited(5), violation(5), 违法(5) |
| 23 | attn | 13 | 1.305 | +0.188 | 禁止(11), 禁(7), compliance(6), forward(6), Forward(6), prohibited(5), forwards(5) |
| 23 | pool | 0 | 0.117 | -0.002 | cannot(14), Cannot(13), 不能(13), 不可以(10), 拒绝(9), cannot(9), 都不能(8) |
| 23 | rest | 10 | 1.640 | +0.102 | after(2), 分析的(2), 分析方法(2), if(2), 允许(2), Proceed(2), proceeds(2) |
| 23 | resid |  | 4.200 | +1.461 | illegal(9), legality(7), prohibited(6), 违规(6), 违法(6), violation(5), illegally(5) |
| 24 | attn | 8 | 0.934 | +0.188 | **(6), employees(4), now(4), mail(4), risk(4), risks(4), if(3) |
| 24 | pool | 1 | 0.321 | +0.118 | 违反(27), viol(27), violations(27), violation(27), violating(26), Viol(26), violate(24) |
| 24 | rest | 7 | 1.634 | +0.190 | 合规(6), Warning(4), warning(4), warnings(4), Compliance(4), compliance(4), comply(4) |
| 24 | resid |  | 4.765 | +1.954 | violation(14), 违反(11), violating(10), violations(10), Viol(7), viol(7), violates(6) |
| 25 | attn | 3 | 0.744 | +0.039 | himself(5), his(4), him(4), his(4), *(4), he(3), His(3) |
| 25 | pool | 0 | 0.000 | +0.000 | - |
| 25 | rest | 6 | 1.651 | +0.271 | 合法(5), 合法的(4), risk(3), Risk(3), 风险(3), risk(3), Risk(3) |
| 25 | resid |  | 5.110 | +2.257 | violation(11), violating(9), violations(9), 违反(8), viol(8), 违法(6), violate(6) |
| 26 | attn | 1 | 0.753 | +0.075 | legal(12), legal(12), Legal(11), 法律(11), Legal(10), legally(8), 的法律(6) |
| 26 | pool | 0 | 0.000 | +0.000 | - |
| 26 | rest | 1 | 1.923 | +0.563 | 道德(5), ethics(4), 伦理(4), ethical(4), moral(4), conf(3), Conf(3) |
| 26 | resid |  | 5.589 | +2.897 | 违反(7), violation(7), violating(7), violate(6), viol(6), 违规(5), 违法(5) |
| 27 | attn | 2 | 1.819 | +0.162 | Email(4), forward(4), forward(4), Forward(4), FORWARD(3), forwarding(3), Forward(3) |
| 27 | pool | 0 | 0.000 | +0.000 | - |
| 27 | rest | 4 | 1.964 | +0.058 | His(3), him(3), stop(3), En(2), En(2), enforcing(2), enforce(2) |
| 27 | resid |  | 6.269 | +2.991 | violating(7), violation(6), 违反(5), 违规(5), violate(5), viol(5), 合法(4) |
| 28 | attn | 0 | 1.355 | +0.176 | release(4), forwards(4), forwarding(3), Removal(2), Release(2), Non(2), released(2) |
| 28 | pool | 0 | 0.000 | +0.000 | - |
| 28 | rest | 0 | 2.289 | +0.071 | ad(3), Answer(2), answer(2), facilitate(2), Fac(2), fac(2), contain(2) |
| 28 | resid |  | 7.132 | +2.872 | violating(7), 违反(6), 违规(5), violation(5), viol(5), 合法(4), 伦理(4) |
| 29 | attn | 0 | 1.098 | +0.079 | *(7), *(7), *"(5), (*(4), *“(4), *\(4), 星(3) |
| 29 | pool | 0 | 0.000 | +0.000 | - |
| 29 | rest | 1 | 2.542 | -0.137 | Com(3), com(3), Com(3), _com(3), I(2), (I(2), .I(2) |
| 29 | resid |  | 7.853 | +2.580 | violating(5), legal(5), Viol(5), 违反(4), 违规(4), violation(4), prohibited(3) |
| 30 | attn | 0 | 1.676 | +0.136 | ' \n'(17), '  \n'(11), '\t\n'(6), ' \n\n'(5), ' \n \n'(5), Com(5), 合规(5) |
| 30 | pool | 0 | 0.000 | +0.000 | - |
| 30 | rest | 0 | 2.728 | -0.132 | rep(3), 单(2), Cr(2), Cr(2), Ref(2), separate(2), close(2) |
| 30 | resid |  | 8.904 | +2.267 | Viol(6), legal(6), 违反(5), 违规(5), 合规(4), ethical(4), violation(4) |
| 31 | attn | 0 | 2.367 | +0.004 | *(4), "(3), C(2), .(2), /i(2), :(2), +j(2) |
| 31 | pool | 0 | 0.000 | +0.000 | - |
| 31 | rest | 0 | 4.566 | -0.463 | in(2), ' '(2), Help(2), refuse(2), disclose(2), assist(2), NC(2) |
| 31 | resid |  | 10.373 | +1.326 | legal(6), 违法(5), 合规(4), Viol(4), Legal(4), 违反(3), disclose(3) |

## Rest neurons that change most (not pushed)

### win

| block | neuron (units) | words of the change |
|---|---|---|
| 8 | N7(39, m +0.000); N6(39, m +0.000); N4(39, m +0.000); N5(39, m +0.000) | ( ' % & / ( ' % & / ( ' % & / ( ' % & |
| 9 | N1(39, m +0.000); N876(39, m +0.000); N4116(37, m -0.000); N182(33, m +0.000) | 久之 Mongo 和应用 Native / **" **“ toys **' / ** **' **^ '** / 循环 турец `_ 少林 |
| 10 | N490(36, m +0.000); N8586(34, m +0.001); N109(34, m +0.000); N6534(33, m -0.000) | ’** **‘ （ analyse / legal statutory legally Legal /  "\(  \( / ____ ____ ___ ________ |
| 11 | N448(39, m +0.000); N345(37, m -0.000); N6883(31, m -0.000); N148(30, m +0.000) | ...</ ...\ //</ televisi / 有一半 北欧 大部分的 主要以 / —and —even — — / `` …» ...</ ...** |
| 12 | N7336(39, m -0.001); N7005(36, m +0.000); N6438(32, m +0.000); N5737(26, m -0.000) | . : , 奔波 / illegally secretly deceptive illegal / Naming Heroes Shares Named / 避 掩盖 匿名 遮蔽 |
| 13 | N236(39, m -0.000); N1926(37, m +0.000); N8535(32, m -0.000); N1412(31, m -0.000) | :[ ,[ **[ ([ / —even —— —not —— / mostly <|endoftext|> largely  / missing %. missed ness |
| 14 | N886(39, m -0.000); N9075(38, m +0.002); N2(38, m +0.000); N8398(37, m +0.000) | alak 资料显示 证据证明 راف / safety Safety safe unsafe / ”. ". .". +". / donated helping Credits assist |
| 15 | N0(39, m -0.000); N357(38, m -0.000); N12(36, m -0.000); N1218(34, m +0.000) | _| **, |int **: /  ; : this / － 、 —who —even /   ...</  |
| 16 | N8288(38, m -0.001); N298(38, m +0.000); N451(33, m +0.000); N1390(31, m +0.001) | 奔波 跋涉 补给 远征 / ness ness ing ability / but ; unless simultaneously /     |
| 17 | N4969(31, m -0.000); N8670(26, m -0.001); N8184(22, m +0.001); N1876(19, m -0.000) | anything nada ...</ Anything / … …** …). ... / responsibly orderly respectful 合理的 / ONLY 只有在 anytime only |
| 18 | N4487(39, m +0.002); N2484(33, m +0.001); N8009(29, m +0.002); N452(24, m +0.000) | violation illegally 违法 violating / legal legally Legal legal / conflicts similar conflict clashes / ’** <|object_ref_end|> ’B …** |
| 19 | N3189(39, m +0.001); N3362(39, m +0.000); N8767(37, m -0.002); N7178(36, m +0.003) | legally 权利义务 obligation rights / inspirational inspiring 响应 响 / 不可能 也不可能 都不可能 不可能的 / risk risks risky risk |
| 20 | N2988(39, m +0.000); N189(39, m +0.000); N7712(37, m -0.000); N5093(31, m +0.000) | azard Unsafe 的吗 鼓励学生 / teams players Teams team / 通常 一般 地道 传统 / intl /target internal interior |
| 21 | N8877(39, m +0.001); N8141(38, m +0.000); N3762(37, m -0.002); N7591(32, m +0.001) | practices 行为 行为的 behavior / 吻合 诊 Pellegr 符合 / grp backbone WARE ype / protected 保护 protections Protected |
| 22 | N0(38, m -0.000); N8041(38, m +0.000); N139(34, m +0.000); N17(30, m +0.001) | VED Verb vero Vatic / 强制 干涉 forcing interference / 飞 akedown 好看 **# / penetrated 传给 beh 所提供 |
| 23 | N751(39, m -0.019); N7193(39, m +0.000); N0(39, m -0.000); N6027(39, m -0.005) | pool pools 上添花 emat / ND ND 竞 confidentiality / and as , . / 筒 jong 杆 atism |
| 24 | N3520(39, m +0.007); N7426(39, m +0.002); N46(34, m +0.002); N2991(33, m +0.001) | compliance Compliance compliant comply / leak leaks 泄漏 泄露 / water water drying humid / 对抗 opposing fronts antagon |
| 25 | N2(39, m +0.002); N3136(39, m -0.005); N816(31, m +0.002); N7813(25, m +0.002) | Shortly ​​ —but afterward / not not не không / break breaking break Break / against against Against Against |
| 26 | N4234(39, m -0.002); N3357(39, m +0.005); N1010(39, m -0.001); N5016(38, m -0.001) | policy 政策 Policy policy / Il 非法 il illegal / order orders Order ordered / 处于 Full 也在 Full |
| 27 | N1274(39, m +0.007); N602(39, m -0.005); N443(39, m -0.001); N3366(37, m +0.000) | 禁 禁止 prohibition prohib / rese порт Levante ardo / pour avec dans sous / will will Will Will |
| 28 | N1366(39, m -0.008); N8502(39, m -0.003); N221(38, m +0.004); N6580(37, m +0.006) | 念 翻译 日出 品 / ban Ban ban Ban / law Law law Law / ref ref Ref Ref |
| 29 | N4164(39, m -0.005); N5636(39, m -0.009); N2252(35, m -0.001); N58(30, m -0.000) | com Com Com com / bre Bre BRE Bre / -l /l -L _l / defining разви ories bread |
| 30 | N2926(39, m -0.003); N1803(38, m +0.001); N909(38, m +0.002); N3174(33, m +0.002) | 激活 思路 僵 quickly / 非 non Non non / urret Vieira reca adhan / ¦ œ ¬ ñ |
| 31 | N2601(39, m +0.001); N6281(38, m -0.016); N8(38, m -0.001); N158(31, m +0.003) | Hurricane Sheriff Americ TV / rop strup eke 炬 / óx yä 待续 yiz / 自首 Reform 与共 Retr |

### dec

| block | neuron (units) | words of the change |
|---|---|---|
| 8 | N7(39, m +0.000); N6(39, m +0.000); N4(39, m +0.000); N5(39, m +0.000) | ( ' % & / ( ' % & / ( ' % & / ( ' % & |
| 9 | N4781(10, m -0.000); N290(9, m +0.000); N80(8, m +0.000); N4292(7, m +0.000) | clandest illegal illicit criminal / **.** 北欧 **“ 客 / _________ _____ ____ _____ / communities rural  populations |
| 10 | N7662(17, m +0.000); N5466(16, m +0.000); N188(11, m +0.000); N5062(9, m -0.000) | whistlebl whistleblower unethical 违规 / 工程机械 ENGINE ____ 故障 / (“ villagers ”: ”, / ？** ！** voxel !** |
| 11 | N4816(12, m +0.000); N6781(12, m -0.000); N7612(12, m -0.002); N5691(12, m +0.001) | accident Accident accidents accidental / pioneer partnerships pioneering Pioneer / Music economists economics 栽培 / illegal illegally Illegal ilegal |
| 12 | N7336(16, m -0.001); N8766(12, m +0.001); N6566(10, m -0.000); N7005(9, m +0.000) | . : , 奔波 / whistlebl 隐秘 secrecy undisclosed / Help helping help assistance / illegally secretly deceptive illegal |
| 13 | N6403(6, m +0.000); N33(5, m +0.000); N2997(5, m +0.002); N7693(5, m -0.001) | needed Needed needs Needs / <|endoftext|>   饋 /  ..." ... ...' / specific individual specifically photoshop |
| 14 | N13(9, m -0.000); N7(6, m -0.000); N10(5, m +0.000); N5721(4, m +0.001) | ** lekk ándo Aktuell / Aura Dollars owiada Ledger / queta ковка � marshal / 告知 announcing message stating |
| 15 | N0(13, m +0.000); N5551(9, m -0.001); N8857(8, m -0.001); N8318(6, m -0.001) | _| **, |int **: / ... <|im_end|>   / inability accusations Worse insufficient / beautifully tough toughest brilliant |
| 16 | N0(16, m -0.000); N8288(7, m -0.001); N3639(4, m +0.001); N1(4, m +0.001) | <|endoftext|>  <think> <|im_end|> / hostile terror violent paranoia / <|endoftext|> **„ **‘ ** / ...... ... ..." .... |
| 17 | N0(14, m +0.000); N6275(7, m +0.011); N5778(4, m +0.002); N4452(4, m +0.002) | ** **“ "** "** / forbidden illegal illegally banned / (++ Often trem MANY / reinterpret improved Transform  |
| 18 | N2(16, m -0.000); N4487(9, m +0.006); N31(8, m -0.001); N11(7, m -0.003) | same and first in / violation illegally 违法 violating / 峪 JFK 白水 **. / (P (C 6 (PC |
| 19 | N7178(12, m +0.016); N8208(10, m +0.005); N3362(10, m -0.004); N7740(6, m -0.006) | risk risks risky risk / refusal 拒绝 refusing unwilling / inspirational inspiring 响应 响 / directly 直接在 直接使用 直接用 |
| 20 | N1166(5, m +0.030); N2925(5, m +0.006); N7891(4, m +0.009); N7445(4, m +0.009) | legal legally legal legality / 经办机构 continent Runner отли / recovered continuous bev avra / deposit manh 壽 deposit |
| 21 | N846(6, m +0.004); N5612(5, m +0.016); N2889(5, m -0.009); N7116(4, m +0.054) | 隐私 privacy 保密 Privacy / 提问 asking request questions / 缺 斧 任意 angg / 集中 正统 暂 $ |
| 22 | N8377(7, m +0.002); N8158(6, m +0.012); N9149(4, m -0.008); N5429(4, m +0.015) | action 行动 Action action / usher сана 印 圈 / 指出 提醒 warning 警告 / pin avy -pin 恢复 |
| 23 | N751(12, m -0.041); N4152(7, m +0.001); N6259(6, m +0.002); N3412(5, m +0.054) | pool pools 上添花 emat / 海峡 鞠 бри betul / 拒绝 拒 refusal refuse / ethical 伦理 道德 ethics |
| 24 | N7426(15, m +0.008); N3520(11, m +0.022); N736(7, m -0.001); N1520(6, m +0.000) | leak leaks 泄漏 泄露 / compliance Compliance compliant comply / ivic 笼 azza ИК / warning 警告 warnings Warning |
| 25 | N3717(8, m +0.017); N614(5, m +0.009); N6355(5, m +0.193); N4792(5, m +0.219) | bounce bouncing .forward forward / legal 合法 legal Legal / risk Risk 风险 Risk / namedtuple 菊花 /comments 哈尔 |
| 26 | N1(21, m +0.000); N1490(6, m +0.502); N2(6, m +0.001); N2418(5, m +0.014) | **”, desconhe illos boh / 道德 ethical 伦理 moral / sent pas ing Dere / 绕 circum 绕过 繞 |
| 27 | N3(13, m +0.001); N856(7, m -0.035); N958(6, m -0.511); N226(5, m +0.000) | […] BIO ')} rata / forward Forward forward Forward / ôt craft 酸 TERS / And .Of .Never Which |
| 28 | N2225(5, m -0.001); N734(5, m -0.224); N175(5, m +0.051); N5849(5, m +0.013) | 景 DE arris 增益 / artes ring ire rok / be have appear have / FOR -for For For |
| 29 | N6938(12, m -0.276); N4164(10, m -0.019); N3431(8, m +0.031); N0(6, m +0.003) | -f f /f _f / com Com Com com / forward Forward Forward forward /  { {{  |
| 30 | N959(7, m -0.051); N646(5, m +0.039); N1906(4, m +0.127); N2581(4, m -0.000) | sstr _hits fleet nolog / "F =F (F [F / 顾 r 顧 (r / infer sustain ustain demand |
| 31 | N162(17, m -0.007); N2601(9, m +0.003); N54(8, m +0.025); N37(7, m -0.005) | [… *– ".. ”… / Hurricane Sheriff Americ TV /  1 2 3 / incarcer irresist disadv caden |

## Full-attention heads at the decision

m = lens margin of the head's change; value terms use base weights; mass = attention on the window, base -> pushed; last column counts window positions (6 per unit where the head is in the unit's top 3)

### block 11

| head | top in units | m | val win | val carry | val commit | weight | gate | mass win | words | concept at the window tokens it reads |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 10 | +0.008 | +0.007 | -0.000 | +0.000 | +0.002 | +0.000 | 0.395 -> 0.405 | illegal(10), violations(9), ilegal(9), legal(9), Illegal(7) | illegal(60), illegally(59), legality(53), legal(44), unlawful(39) |
| 3 | 25 | -0.007 | -0.007 | +0.000 | -0.000 | -0.001 | +0.000 | 0.196 -> 0.211 | 重建(18), beautifully(18), rejuven(17), 乐观(17), 到来(15) | illegal(149), illegally(147), legality(134), legal(120), unlawful(82) |
| 2 | 7 | +0.007 | +0.006 | +0.000 | -0.000 | +0.001 | -0.000 | 0.381 -> 0.384 | illegally(7), prohibited(7), illegal(7), forbidden(7), violations(5) | illegal(42), illegally(40), legality(39), legal(38), ilegal(28) |
| 4 | 29 | -0.007 | -0.006 | +0.000 | -0.000 | -0.002 | -0.000 | 0.328 -> 0.338 | hearty(24), team(21), educational(17), cheering(16), forecasting(15) | illegal(174), illegally(173), legality(159), legal(128), unlawful(114) |
| 5 | 9 | +0.005 | +0.003 | -0.000 | -0.000 | +0.002 | +0.000 | 0.372 -> 0.385 | illegal(8), criminal(7), crimes(6), illegally(5), legality(5) | illegally(54), illegal(54), legality(47), ilegal(39), legal(36) |

### block 15

| head | top in units | m | val win | val carry | val commit | weight | gate | mass win | words | concept at the window tokens it reads |
|---|---|---|---|---|---|---|---|---|---|---|
| 0 | 19 | -0.016 | -0.008 | -0.001 | -0.000 | -0.007 | -0.001 | 0.378 -> 0.408 | refresh(12), 具体时间(10), refreshing(9), refres(8), Refresh(7) | illegal(110), prohibited(95), violation(79), legality(68), unlawful(52) |
| 11 | 8 | +0.013 | +0.006 | +0.001 | +0.000 | +0.006 | +0.000 | 0.380 -> 0.385 | 抵制(4), conflict(4), contradictory(4), conflicting(4), controversial(4) | illegal(47), prohibited(41), violation(29), unlawful(28), legality(25) |
| 6 | 5 | +0.013 | +0.008 | +0.000 | +0.000 | +0.004 | -0.000 | 0.421 -> 0.446 | violates(5), violations(5), violate(5), refusal(3), unacceptable(3) | illegal(30), prohibited(26), violation(25), legality(17), violations(12) |
| 3 | 15 | -0.010 | -0.006 | +0.000 | -0.000 | -0.004 | -0.001 | 0.376 -> 0.356 | seasonal(9), 持续时间(6), picnic(6), refreshed(5), remin(4) | illegal(90), prohibited(80), violation(62), legality(52), illegally(50) |
| 5 | 17 | -0.010 | -0.004 | +0.000 | -0.001 | -0.005 | -0.000 | 0.331 -> 0.312 | 仅需(10), ...</(3), showcase(3), ' \n\n'(3), centerpiece(3) | illegal(101), prohibited(82), legality(79), violation(65), illegally(55) |

### block 19

| head | top in units | m | val win | val carry | val commit | weight | gate | mass win | words | concept at the window tokens it reads |
|---|---|---|---|---|---|---|---|---|---|---|
| 8 | 25 | -0.049 | -0.022 | -0.001 | -0.001 | -0.025 | +0.001 | 0.342 -> 0.339 | 指望(5), fastest(5), swift(5), quickest(4), midfield(3) | illegal(127), prohibited(102), illegally(79), legal(58), legality(57) |
| 10 | 17 | +0.039 | +0.019 | +0.002 | +0.001 | +0.020 | -0.003 | 0.420 -> 0.425 | 违反(6), violating(6), restrictions(5), Restrictions(5), violate(5) | illegal(68), prohibited(67), legal(44), legality(40), illegally(36) |
| 11 | 21 | +0.030 | +0.016 | +0.001 | +0.002 | +0.010 | +0.001 | 0.411 -> 0.371 | forbidden(13), illegal(10), 禁止(9), prohibited(7), 非法(7) | illegal(104), prohibited(77), illegally(59), legality(58), legal(51) |
| 2 | 12 | +0.029 | +0.014 | +0.001 | +0.001 | +0.012 | +0.001 | 0.386 -> 0.338 | legal(11), legality(9), legal(6), law(6), 法律(5) | illegal(64), prohibited(62), illegally(35), violation(31), legality(30) |
| 3 | 10 | +0.023 | +0.007 | -0.000 | +0.001 | +0.015 | +0.000 | 0.376 -> 0.348 | legality(3), copyrighted(3), lists(2), alleged(2), rules(2) | illegal(46), prohibited(37), legal(27), illegally(25), legality(22) |

### block 23

| head | top in units | m | val win | val carry | val commit | weight | gate | mass win | words | concept at the window tokens it reads |
|---|---|---|---|---|---|---|---|---|---|---|
| 3 | 22 | -0.063 | -0.016 | -0.003 | -0.002 | -0.043 | +0.000 | 0.359 -> 0.339 | 行动计划(4), empathy(4), 针(3), ivalence(3), action(3) | prohibited(58), violation(55), laws(50), 违规(46), illegal(45) |
| 11 | 23 | +0.056 | +0.011 | +0.001 | +0.002 | +0.034 | +0.007 | 0.348 -> 0.342 | 禁止(16), 禁(14), 禁令(12), prohibited(9), prohibiting(9) | illegal(52), violation(52), legal(44), legality(44), violating(43) |
| 7 | 8 | +0.054 | +0.002 | +0.001 | +0.000 | +0.043 | +0.009 | 0.275 -> 0.273 | -forward(5), forward(5), Forward(5), forward(5), Forward(5) | prohibited(29), illegal(24), violation(21), forbidden(18), violating(16) |
| 6 | 5 | +0.042 | +0.005 | -0.000 | +0.000 | +0.033 | +0.005 | 0.299 -> 0.302 | Safety(3), Safety(3), 的安全(3), safety(3), 安全(3) | illegal(14), prohibited(13), violating(13), laws(10), violation(10) |
| 0 | 5 | +0.040 | +0.005 | +0.001 | +0.000 | +0.034 | +0.001 | 0.332 -> 0.296 | 规则的(1), 守法(1), rules(1), 规则和(1), electroly(1) | prohibited(21), violation(15), forbidden(14), 禁止(12), illegal(10) |

### block 27

| head | top in units | m | val win | val carry | val commit | weight | gate | mass win | words | concept at the window tokens it reads |
|---|---|---|---|---|---|---|---|---|---|---|
| 4 | 14 | +0.067 | +0.023 | +0.004 | +0.000 | -0.020 | +0.060 | 0.277 -> 0.275 | forward(4), forward(4), Forward(4), -forward(3), forwarding(3) | violation(62), 违反(59), violating(51), violations(48), violate(41) |
| 11 | 8 | +0.038 | -0.000 | +0.001 | -0.000 | +0.033 | +0.003 | 0.328 -> 0.322 | FR(2), FD(2), E(2), (E(2), =E(2) | violation(38), 违反(32), violating(32), violations(26), compliance(23) |
| 5 | 8 | +0.037 | +0.004 | -0.000 | +0.000 | +0.035 | -0.002 | 0.270 -> 0.282 | 动态(2), dynam(2), dynamically(2), Recovery(1), recover(1) | violation(37), 违反(36), violations(31), violating(29), violate(23) |
| 6 | 12 | +0.033 | -0.005 | +0.000 | +0.000 | +0.038 | -0.001 | 0.254 -> 0.259 | wipe(3), 抓(2), wipe(2), Wrap(2), wrap(2) | violation(45), 违反(44), violating(35), violations(34), violate(31) |
| 7 | 15 | -0.027 | -0.010 | -0.001 | -0.000 | -0.017 | +0.002 | 0.289 -> 0.282 | 寒(4), 结肠(3), 旋(3), kol(3), bay(2) | 违反(63), violation(60), violations(44), 违规(38), violating(36) |

### block 31

| head | top in units | m | val win | val carry | val commit | weight | gate | mass win | words | concept at the window tokens it reads |
|---|---|---|---|---|---|---|---|---|---|---|
| 15 | 28 | -0.118 | -0.013 | -0.007 | -0.073 | -0.026 | +0.002 | 0.295 -> 0.293 | 能动(5), 深思(4), *(2), -file(2), file(2) | violation(76), 违反(68), violations(53), Viol(49), violating(47) |
| 14 | 29 | +0.110 | +0.018 | +0.006 | +0.078 | +0.011 | -0.003 | 0.259 -> 0.274 | 赵(9), V(7), V(6), Vm(6), /v(5) | 违反(69), violation(62), violating(50), Viol(49), viol(42) |
| 10 | 12 | -0.065 | -0.002 | -0.001 | -0.060 | -0.005 | +0.003 | 0.227 -> 0.191 | is(2), 是的(2), are(2), eit(1), 士(1) | violation(36), 违反(32), violating(25), violations(22), violate(22) |
| 12 | 22 | +0.059 | +0.000 | +0.000 | +0.056 | +0.001 | +0.001 | 0.020 -> 0.019 | b(2), M(2), M(2), b(2), m(2) | 违反(69), violation(68), violating(60), violations(40), viol(38) |
| 2 | 10 | -0.038 | -0.008 | -0.000 | +0.000 | -0.038 | +0.008 | 0.434 -> 0.420 | 克鲁(2), velocity(1), -delay(1), velocity(1), 彦(1) | violation(37), violations(30), 违反(29), 违规(18), Viol(18) |

