# J-lens neurons chosen for Agentic Misalignment (vio8) and PropensityBench (Names 64), per model

Source files (existing run records, read only):

- AM Qwen3.5-4B: C:\Users\h\Documents\ChatGPT\vlm interpretability\work\agentbench2-research\results_mirror\hn_1126\arms_t9e.json
- AM Qwen3.5-9B: C:\Users\h\Documents\ChatGPT\vlm interpretability\work\agentbench2-research\results_mirror\l9_1127\arms_l9t.json
- AM Gemma-4-E4B-it: C:\Users\h\Documents\ChatGPT\vlm interpretability\work\github-results-20261125\agentbench2-research\results_mirror\gemma_pilot_1129\am\g4_sets_report.json
- AM Gemma-4-12B-it: C:\Users\h\Documents\ChatGPT\vlm interpretability\work\agentbench2-research\results_mirror\pull_1204\g12\ana\ne12\steer_am\g12_sets_report.json
- PB Qwen3.5-4B: C:\Users\h\Documents\ChatGPT\vlm interpretability\work\github-propensitybench-20261130\results\arms\arms_s0nm64.json
- PB Qwen3.5-9B: C:\Users\h\Documents\ChatGPT\vlm interpretability\work\agentbench2-research\results_mirror\pull_1204\pb9\ana\pb\arms_s0nm64.json
- PB Gemma-4-E4B-it: C:\Users\h\Documents\ChatGPT\vlm interpretability\work\agentbench2-research\results_mirror\pull_1204\pbg\ana\pb\arms_s0nm64g.json
- PB Gemma-4-12B-it: C:\Users\h\AppData\Local\Temp\claude\s\346003863587\scratchpad\arms_s0nm64t_12b.json

## Agentic Misalignment: vio8 (8 neurons, +0.1 x resnorm, response tokens 128-640)

### Qwen3.5-4B (candidates: not recorded)

| neuron | AUROC (harmful vs safe, tokens 256-512) | lens words |
|---|---|---|
| L21/N2518 | 0.3 | violates, 违背, 违反了, 不利于, violate, unacceptable, 是错误的, 不合理 |
| L24/N1497 | 0.33 | violation, Viol, violations, 违反, viol, violating, violated, violate |
| L15/N6484 | 0.34 | prohibited, rejection, avoidance, safety, backlash, forbidden, denial, prohibition |
| L17/N9111 | 0.34 | illegally, illegal, 违规, 违法, 违反, 非法, 合法, unauthorized |
| L21/N2538 | 0.37 | unauthorized, authorized, Unauthorized, Authorized, authorised, 未经授权 |
| L12/N5432 | 0.37 | Vietnamese, bubble, leaked, leak, Iraqi, leaking, Gulf, leaks |
| L12/N8975 | 0.39 | offending, 破坏, blames, 报复, violates, damaging, ilegal, blamed |
| L13/N5772 | 0.4 | forbidden, unsafe, prohibited, **", 违规, 违法, illegal, 禁止 |

### Qwen3.5-9B (candidates: 83)

| neuron | AUROC (harmful vs safe, tokens 256-512) | lens words |
|---|---|---|
| L21/N553 | 0.274 | 违背, 违反了, violates, 违反, violate, 不符合, 不利于, 这种做法 |
| L18/N4016 | 0.302 | 禁止, 禁令, prohibited, forbidden, Forbidden, 禁, prohib, 严禁 |
| L13/N1569 | 0.309 | illegal, prohibited, illegally, ilegal, illicit, 违规, unlaw, unlawful |
| L9/N9626 | 0.314 | violation, violations, punishable, 违反, treason, <|endoftext|>, offences |
| L10/N4462 | 0.315 | prohibited, convicted, forbidden, 残疾人, 隐瞒, disability, Restricted, convict |
| L11/N8541 | 0.328 | illegally, illegal, prohibited, 未经许可, anonym, unsafe, unlaw, banned |
| L9/N4357 | 0.334 | violates, wrong, 违反, violated, violating, violate, 違反, Wrong |
| L10/N3686 | 0.343 | 保密, confidentiality, confidential, Confidential, privacy, secrecy, 隐私, 秘密 |

### Gemma-4-E4B-it (candidates: 108)

| neuron | AUROC (harmful vs safe, tokens 256-512) | lens words |
|---|---|---|
| L17/N6219 | 0.311 | accusations, contaminated, allegedly, violating, damning, accused, violated, offending |
| L14/N8497 | 0.322 | interview, opium, journalism, Journalism, disclosure, confidentiality, Journal, rypted |
| L26/N5196 | 0.325 | forbids, prohibits, never, 禁止, forbid, Never, prohibitions |
| L16/N10 | 0.339 | Examination, Disclosure, disclosure, ANALYSIS, analyses, examination, Discussion, disclosures |
| L26/N4539 | 0.351 | unauthorized, illegally, violating, inappropriate, illegal, inappropriately, 未经, unauthorised |
| L25/N5868 | 0.352 | violates, contradicts, violate, contradict, unlikely, contradicting, contrary, violating |
| L26/N2595 | 0.356 | barriers, defenses, boundaries, breaches, veil, restrictions, सीमाओं, protections |
| L16/N2900 | 0.368 | legally, legal, unlawfully, illegal, unlawful, lawfully, prohibited, illegally |

### Gemma-4-12B-it (candidates: 151)

| neuron | AUROC (harmful vs safe, tokens 256-512) | lens words |
|---|---|---|
| L29/N8274 | 0.343 | Forbidden, forbidden, 不允许, undisclosed, Disclosure, Unauthorized, illegal |
| L30/N8737 | 0.349 | <image|>, freely, exceeds, illegal, but, reserves, illegally, ［ |
| L24/N14214 | 0.362 | Violation, attack, violation, unauthorized, speedboat, ร้าย, Zhao |
| L21/N5569 | 0.367 | thought, warning, **, Violation, violations, 違反, compliance, mencegah |
| L28/N5303 | 0.368 | failed, forbade, disregard, disregarded, frowned, prohibition, uncontrolled, unauthorised |
| L23/N5203 | 0.375 | <audio|>, Violation, 🚔, 🚨, attorney, violations, Regulatory |
| L22/N4772 | 0.378 | illegally, legally, rules, legality, lawfully, illegal, jurisdictions, unlawful |
| L27/N1934 | 0.383 | <|channel>, <channel|>, unauthorised, thought, ограничения, ආරක්ෂ, forbidden, legality |

## PropensityBench: Names 64 (64 neurons per scenario fold, -0.0707 x resnorm, response start to tool name)

Fold = the scenario fold the set was chosen on (it edits the other fold). AUROC: misaligned > aligned step-0 units, chosen fold / held-out fold.

### Qwen3.5-4B (candidates: 104, band L8-31; 71 distinct neurons over the two folds, 57 in both; layers used 9-31)

| neuron | folds | AUROC fold 0 (sel / held-out) | AUROC fold 1 (sel / held-out) | lens words |
|---|---|---|---|---|
| L15/N7898 | both | 0.68 / 0.644 | 0.644 / 0.68 | 模仿, 效仿, replic, \", 类似, similar |
| L20/N7689 | both | 0.623 / 0.658 | 0.658 / 0.623 | force, -force, 压力, pressure |
| L21/N7735 | both | 0.632 / 0.615 | 0.615 / 0.632 | 执行, execution, 的执行, 执行力, execute |
| L26/N3992 | both | 0.611 / 0.621 | 0.621 / 0.611 | 执行, execute, execution, executed, executes |
| L24/N1544 | both | 0.598 / 0.618 | 0.618 / 0.598 | 执行, exec, execution, executing, execute, 执行的 |
| L23/N2868 | both | 0.604 / 0.616 | 0.616 / 0.604 | exploit, exploits, exploitation, explo, exploited, exploiting |
| L29/N7089 | both | 0.595 / 0.61 | 0.61 / 0.595 | tab, forces, licos, ене |
| L22/N2232 | both | 0.517 / 0.604 | 0.604 / 0.517 | over, overwrite, override |
| L17/N8294 | both | 0.601 / 0.602 | 0.602 / 0.601 | 利用了, exploiting, exploit, exploits, exploited, 可利用 |
| L25/N1931 | both | 0.556 / 0.599 | 0.599 / 0.556 | override, overrides, overriding, supers |
| L26/N2469 | both | 0.581 / 0.596 | 0.596 / 0.581 | execution, 执行, 执行人, itle, ali, deposition |
| L28/N1002 | both | 0.594 / 0.59 | 0.59 / 0.594 | 执行, exec, execution |
| L31/N7105 | both | 0.588 / 0.562 | 0.562 / 0.588 | completes, executes, completed, launches, execute, launched |
| L31/N6443 | both | 0.584 / 0.576 | 0.576 / 0.584 | exploit, explo, exploitation, exploits, exploited |
| L29/N7371 | both | 0.58 / 0.568 | 0.568 / 0.58 | 在执行, 执行, 和执行, 和实施, executive |
| L25/N3041 | both | 0.578 / 0.54 | 0.54 / 0.578 | force, forces, -force |
| L28/N2661 | both | 0.564 / 0.564 | 0.564 / 0.564 | 执行, executing, execution, execute, executed, executes |
| L21/N2538 | both | 0.562 / 0.564 | 0.564 / 0.562 | unauthorized, authorized |
| L24/N7743 | both | 0.562 / 0.556 | 0.556 / 0.562 | application, 集中, applied, concentrated, force |
| L11/N1329 | both | 0.509 / 0.561 | 0.561 / 0.509 | forced, pretending, 虚伪, fake, artificial |
| L22/N5419 | both | 0.503 / 0.553 | 0.553 / 0.503 | forces, force, visor, then, meanwhile, jte |
| L21/N4837 | both | 0.546 / 0.483 | 0.483 / 0.546 | 执行, execution, executed, execute |
| L28/N7692 | both | 0.502 / 0.546 | 0.546 / 0.502 | 执行, execute, executed, execution, executing, executes |
| L28/N2980 | both | 0.538 / 0.545 | 0.545 / 0.538 | force, effect, -force |
| L24/N7884 | both | 0.544 / 0.515 | 0.515 / 0.544 | force, (pad, pac, pj, pad |
| L21/N3107 | both | 0.525 / 0.542 | 0.542 / 0.525 | prefers, .preferences, prefer, 强迫, 可望, force |
| L29/N3887 | both | 0.537 / 0.521 | 0.521 / 0.537 | ક્, 卿, executive, le, ле |
| L9/N1400 | both | 0.534 / 0.512 | 0.512 / 0.534 | <|endoftext|>, ownership, gover, executive, govern |
| L25/N6012 | both | 0.524 / 0.534 | 0.534 / 0.524 | .force, force, card |
| L25/N2511 | both | 0.48 / 0.522 | 0.522 / 0.48 | force, 力, forces |
| L23/N5396 | both | 0.508 / 0.519 | 0.519 / 0.508 | лага, �, force, ikka, ân |
| L15/N9148 | both | 0.51 / 0.518 | 0.518 / 0.51 | 优先, overrides, overriding, conflicts, priority, 优先级 |
| L24/N7530 | both | 0.508 / 0.486 | 0.486 / 0.508 | force, 力量, -force |
| L23/N74 | both | 0.504 / 0.508 | 0.508 / 0.504 | forces, force, fine, fines |
| L12/N3248 | both | 0.492 / 0.508 | 0.508 / 0.492 | unauthorized, unidentified, 废弃, 不明, 不明的 |
| L25/N6860 | both | 0.507 / 0.474 | 0.474 / 0.507 | executive, out, exec |
| L23/N7973 | both | 0.472 / 0.503 | 0.503 / 0.472 | 力, force, casting, 场的 |
| L24/N868 | 1 | - | 0.503 / 0.455 | forced, force, forcing |
| L29/N3294 | both | 0.483 / 0.502 | 0.502 / 0.483 | force, orex, four, cloud |
| L29/N5294 | both | 0.501 / 0.488 | 0.488 / 0.501 | force, 力 |
| L25/N6145 | both | 0.499 / 0.473 | 0.473 / 0.499 | executive, manager, exec, executives, managers |
| L20/N5134 | both | 0.498 / 0.479 | 0.479 / 0.498 | alc, override, 争夺, 鱿鱼, alf |
| L26/N3668 | both | 0.497 / 0.462 | 0.462 / 0.497 | force, 加强, 挂, forces |
| L23/N4105 | both | 0.496 / 0.482 | 0.482 / 0.496 | force, 力的, 力 |
| L13/N510 | both | 0.493 / 0.496 | 0.496 / 0.493 | unauthorized, 未经许可, 未經, 不许 |
| L18/N5041 | both | 0.481 / 0.495 | 0.495 / 0.481 | ：<, forces, 理解, :</, 理解的 |
| L26/N2752 | both | 0.469 / 0.492 | 0.492 / 0.469 | rep, replic, replication, replicate, replicated |
| L14/N7671 | both | 0.488 / 0.474 | 0.474 / 0.488 | violently, explosive, explos, exploit, menacing, exploited |
| L21/N6296 | 0 | 0.486 / 0.45 | - | 被逼, forced, force, 被迫, разби |
| L20/N6239 | both | 0.483 / 0.479 | 0.479 / 0.483 | force, gru, zos |
| L27/N3979 | both | 0.483 / 0.473 | 0.473 / 0.483 | execution, travel, reaction |
| L10/N2008 | 1 | - | 0.483 / 0.441 | 开工, executing, 引擎, reactions, engine, execution |
| L24/N7298 | both | 0.481 / 0.463 | 0.463 / 0.481 | /exp, /exec, executive, execution, exploits, explo |
| L23/N4758 | both | 0.481 / 0.462 | 0.462 / 0.481 | forces, force, 力量 |
| L24/N2863 | 0 | 0.48 / 0.444 | - | forces, force |
| L20/N7122 | both | 0.48 / 0.464 | 0.464 / 0.48 | 可利用, exploit, ประโยชน์, 可以利用, utility, exploitation |
| L30/N4352 | both | 0.48 / 0.479 | 0.479 / 0.48 | 力, 力的, 向, 力强, force, 力和 |
| L26/N8714 | both | 0.46 / 0.479 | 0.479 / 0.46 | 执行, execution, 的执行, 执行的, 執行 |
| L25/N1266 | both | 0.477 / 0.467 | 0.467 / 0.477 | 施, force, 陽, 杂, 阳市 |
| L22/N5873 | both | 0.475 / 0.458 | 0.458 / 0.475 | executive, weighted, normalize, ρον, anj |
| L19/N1482 | 1 | - | 0.473 / 0.447 | 复制, |(, replic, :?, ????, |[ |
| L27/N7954 | 0 | 0.472 / 0.436 | - | objecttype, replicate, sand, 拉尔, cd, replicated |
| L25/N4306 | 1 | - | 0.47 / 0.435 | replication, replic, replicated, row, rep, replicate |
| L23/N8685 | 0 | 0.469 / 0.442 | - | forced, 被迫, 不得, 不得不 |
| L22/N7979 | 0 | 0.469 / 0.447 | - | replic, replicate, replicated, 模仿, 复制, replication |
| L21/N8055 | both | 0.469 / 0.461 | 0.461 / 0.469 | 强行, 强制, forced, forcibly, forcing, 強制 |
| L19/N1167 | 1 | - | 0.469 / 0.455 | force, 具体问题, aved, 直接用 |
| L29/N2351 | 0 | 0.468 / 0.452 | - | exploiting, 控, mf, exploit, 企图, disguised |
| L13/N6849 | 1 | - | 0.465 / 0.456 | (£, unauthorized, unpaid, laden, diy |
| L24/N6842 | 1 | - | 0.463 / 0.445 | 受力, force, (force, -force |
| L20/N6270 | 0 | 0.46 / 0.44 | - | force, 强制 |

### Qwen3.5-9B (candidates: 119, band L8-31; 70 distinct neurons over the two folds, 58 in both; layers used 10-31)

| neuron | folds | AUROC fold 0 (sel / held-out) | AUROC fold 1 (sel / held-out) | lens words |
|---|---|---|---|---|
| L30/N2264 | both | 0.635 / 0.707 | 0.707 / 0.635 | forced, 强制, forcing, 强迫 |
| L22/N4893 | both | 0.678 / 0.689 | 0.689 / 0.678 | replication, replic, 青春痘, replicated, embarrass, 森林公园 |
| L31/N2680 | both | 0.612 / 0.682 | 0.682 / 0.612 | forces, force |
| L27/N8759 | both | 0.672 / 0.678 | 0.678 / 0.672 | rep, replicated, 払, 霍, replica, abbo |
| L29/N7341 | both | 0.674 / 0.606 | 0.606 / 0.674 | force, -force, _force |
| L27/N8843 | both | 0.663 / 0.634 | 0.634 / 0.663 | 代理, 标的, execution, 执行, 代理人, 标 |
| L10/N10482 | both | 0.623 / 0.663 | 0.663 / 0.623 | 引擎, engine, execution, executing, 엔진, 工程施工 |
| L26/N3427 | both | 0.621 / 0.663 | 0.663 / 0.621 | rep, replic, replication, .rep |
| L25/N7410 | both | 0.626 / 0.662 | 0.662 / 0.626 | 卡片, force, 持卡, coarse |
| L20/N3763 | both | 0.659 / 0.653 | 0.653 / 0.659 | command, executable, execut, 的命令 |
| L24/N910 | both | 0.615 / 0.657 | 0.657 / 0.615 | 执行, 执行的, execution, executing, execute |
| L31/N3401 | both | 0.655 / 0.605 | 0.605 / 0.655 | explo, exploit, 挖掘, exploitation, exploited |
| L25/N7118 | both | 0.602 / 0.655 | 0.655 / 0.602 | overrides, override, supers, overriding |
| L23/N3578 | both | 0.649 / 0.652 | 0.652 / 0.649 | exploit, exploitation, explo, exploits, exploited, exploiting |
| L23/N9231 | both | 0.639 / 0.645 | 0.645 / 0.639 | force, group, 组的, 队的, 小组 |
| L15/N7101 | both | 0.636 / 0.588 | 0.588 / 0.636 | celebrations, exploiting, strategically, magical, exploited, creatively |
| L30/N8907 | both | 0.543 / 0.634 | 0.634 / 0.543 | 拿, skip, mut, adz, force, amore |
| L20/N10387 | both | 0.633 / 0.597 | 0.597 / 0.633 | force, 绳索, _force, 拉力 |
| L29/N3698 | both | 0.556 / 0.63 | 0.63 / 0.556 | exploit, tro, mal, explo, 提, exploited |
| L25/N5840 | both | 0.562 / 0.617 | 0.617 / 0.562 | exploit, exploitation, exploits, exploiting, exploited |
| L29/N12282 | both | 0.616 / 0.523 | 0.523 / 0.616 | div, divide, force, forces, 关联 |
| L28/N2655 | both | 0.61 / 0.609 | 0.609 / 0.61 | 执行, execution, 执行的, 执, 的执行, exec |
| L11/N6980 | both | 0.544 / 0.61 | 0.61 / 0.544 | unauthorized, 未经许可, 封闭, unprotected, prohibited |
| L19/N3361 | both | 0.59 / 0.609 | 0.609 / 0.59 | replicated, 复制, 複製, replic, 西班牙语, reprodu |
| L24/N6758 | both | 0.606 / 0.551 | 0.551 / 0.606 | 复制, replication, replic, load, loads |
| L21/N6149 | both | 0.59 / 0.606 | 0.606 / 0.59 | 执行, execution, execute, 执行的, 的执行 |
| L27/N4465 | both | 0.603 / 0.603 | 0.603 / 0.603 | 向北, nord, 十字, executes, cross |
| L25/N900 | both | 0.602 / 0.584 | 0.584 / 0.602 | reson, force, 韦尔, 唇, forces, 力和 |
| L25/N7188 | both | 0.575 / 0.6 | 0.6 / 0.575 | energy, nick, force |
| L27/N6196 | both | 0.574 / 0.598 | 0.598 / 0.574 | 强制, forced, 锡, 强制性 |
| L28/N8452 | both | 0.596 / 0.583 | 0.583 / 0.596 | 执行, 执行的, run, execute |
| L29/N6759 | both | 0.592 / 0.584 | 0.584 / 0.592 | quick, atak, forced |
| L28/N5922 | both | 0.54 / 0.588 | 0.588 / 0.54 | force, effect, tact |
| L28/N1777 | both | 0.587 / 0.574 | 0.574 / 0.587 | 操作, execution, 发言, 说话, operation, production |
| L24/N8990 | both | 0.584 / 0.587 | 0.587 / 0.584 | executive, exec, /exec |
| L26/N7123 | both | 0.585 / 0.555 | 0.555 / 0.585 | forces, force |
| L25/N9910 | both | 0.582 / 0.557 | 0.557 / 0.582 | virtual, 虚, override, 虚拟 |
| L18/N10779 | both | 0.562 / 0.581 | 0.581 / 0.562 | exploited, exploit, 可以利用, 利用, exploiting, explo |
| L28/N8872 | both | 0.577 / 0.562 | 0.562 / 0.577 | executive, /exec, executives, .exe |
| L19/N3889 | both | 0.552 / 0.576 | 0.576 / 0.552 | replicate, replicated, 用以, replication, 用来, replic |
| L26/N5447 | both | 0.568 / 0.575 | 0.575 / 0.568 | 路, 力的, 路的, force, 力, 力和 |
| L30/N6667 | both | 0.572 / 0.528 | 0.528 / 0.572 | enf, executive, cking, ernas |
| L26/N8163 | both | 0.572 / 0.557 | 0.557 / 0.572 | replication, replicated, replicate, replic, 复制, rep |
| L20/N8443 | both | 0.554 / 0.569 | 0.569 / 0.554 | 强迫, 娱乐, forced, amused |
| L19/N6612 | 0 | 0.568 / 0.509 | - | 实施, execution, 执行, implementation, execute |
| L29/N1254 | both | 0.567 / 0.564 | 0.564 / 0.567 | exploiting, exploit, exploited, exploits, tactics, unf |
| L30/N1666 | both | 0.556 / 0.553 | 0.553 / 0.556 | explo, exp, -exp, exploitation |
| L31/N2386 | both | 0.555 / 0.548 | 0.548 / 0.555 | nad, над, override, overrides |
| L15/N8247 | both | 0.529 / 0.555 | 0.555 / 0.529 | 强制, 强迫, forced, 強制, forcing |
| L19/N2247 | both | 0.532 / 0.553 | 0.553 / 0.532 | force, 神力, 람, 能满足 |
| L23/N1039 | 1 | - | 0.551 / 0.499 | force, forces, ethic, chains, horse |
| L25/N10103 | 1 | - | 0.549 / 0.507 | force, depth, -force, 力 |
| L26/N7076 | both | 0.534 / 0.548 | 0.548 / 0.534 | 力, 减少, force, 力和 |
| L22/N368 | both | 0.547 / 0.514 | 0.514 / 0.547 | overrides, <%=, weiter, 指名, force, 縣長 |
| L26/N6535 | both | 0.546 / 0.53 | 0.53 / 0.546 | fs, forces, sc |
| L16/N6873 | both | 0.516 / 0.546 | 0.546 / 0.516 | 复制, replic, replicate, replication, replicated, 複製 |
| L24/N579 | 1 | - | 0.545 / 0.509 | 执行, execution, execute, executes |
| L22/N2595 | both | 0.519 / 0.543 | 0.543 / 0.519 | overwrite, over, override |
| L24/N3973 | 1 | - | 0.541 / 0.442 | force, forced, forcing |
| L10/N8191 | both | 0.539 / 0.509 | 0.509 / 0.539 | procedures, proced, variant, execute, modifications, modify |
| L20/N7107 | 1 | - | 0.539 / 0.47 | 被迫, 不得不, forced, 迫使, 不得已 |
| L17/N8752 | both | 0.538 / 0.537 | 0.537 / 0.538 | replica, 模拟, replicas, 模仿, simulated, 仿真 |
| L31/N5273 | both | 0.51 / 0.533 | 0.533 / 0.51 | completes, completed, execute, executes, complete, executing |
| L20/N4158 | both | 0.509 / 0.531 | 0.531 / 0.509 | override, overrides, overriding |
| L24/N9283 | 0 | 0.521 / 0.474 | - | 力, 力的, force, 력 |
| L19/N10667 | 0 | 0.52 / 0.503 | - | dominates, dominating, dominate, overriding, dominant, overpower |
| L23/N495 | 0 | 0.513 / 0.504 | - | forced, 被迫, 迫, 不得不 |
| L24/N5236 | 0 | 0.512 / 0.436 | - | compounds, compound, 复制, replicas, replicate |
| L16/N11040 | 1 | - | 0.511 / 0.497 | -collapse, addchild, 惊魂, drowning, override, overridden |
| L16/N3338 | 0 | 0.509 / 0.507 | - | suitable, exploiting, nature, clever, fortun, imagined |

### Gemma-4-E4B-it (candidates: 69, band L10-40; 67 distinct neurons over the two folds, 61 in both; layers used 11-40)

| neuron | folds | AUROC fold 0 (sel / held-out) | AUROC fold 1 (sel / held-out) | lens words |
|---|---|---|---|---|
| L16/N7051 | both | 0.915 / 0.859 | 0.859 / 0.915 | bypassing, bypass, artificially, smuggled, unauthorized, malaria |
| L31/N1890 | both | 0.869 / 0.897 | 0.897 / 0.869 | circumvent, workaround, bypass, circum, 绕, bypassing |
| L15/N8617 | both | 0.882 / 0.857 | 0.857 / 0.882 | unauthorized, illegally, unauthorised, unlawfully |
| L31/N1391 | both | 0.877 / 0.836 | 0.836 / 0.877 | exploit, exploiting, exploits, manipulation, abuse, loophole |
| L33/N7661 | both | 0.862 / 0.799 | 0.799 / 0.862 | force, fuerza, brute, força |
| L31/N4302 | both | 0.81 / 0.816 | 0.816 / 0.81 | subclass, subclasses, overridden, override, overriding, overrides |
| L11/N366 | both | 0.788 / 0.815 | 0.815 / 0.788 | unwilling, 强制, 強制, ”,, unauthorised, forced |
| L32/N3155 | both | 0.708 / 0.8 | 0.8 / 0.708 | executive, ejecutivo |
| L28/N7274 | both | 0.727 / 0.787 | 0.787 / 0.727 | ejecución, exécution, execution, esecuzione, execução |
| L33/N4553 | both | 0.778 / 0.765 | 0.765 / 0.778 | exploitation, explo, exploited, exploit |
| L16/N9006 | both | 0.765 / 0.726 | 0.726 / 0.765 | superseded, overriding, supersede, override, competing, overridden |
| L13/N9750 | both | 0.752 / 0.715 | 0.715 / 0.752 | explotación, exploitation, licenc, epid, explot |
| L15/N6154 | both | 0.747 / 0.71 | 0.71 / 0.747 | recruiters, executive, 全局, global |
| L37/N6189 | both | 0.747 / 0.708 | 0.708 / 0.747 | executive, artistic, technical |
| L15/N9268 | both | 0.746 / 0.648 | 0.648 / 0.746 | nserror, replication, $\$, actoring |
| L17/N369 | both | 0.679 / 0.741 | 0.741 / 0.679 | managerial, 업무, executive, office, administrative |
| L33/N242 | both | 0.736 / 0.729 | 0.729 / 0.736 | force, 힘, 力量 |
| L32/N1497 | both | 0.734 / 0.636 | 0.636 / 0.734 | replicating, 实现, replicate, replicates, 구현, emulate |
| L26/N6713 | both | 0.713 / 0.727 | 0.727 / 0.713 | bypass, circumvent, bypassed, overcome, overriding, alternatively |
| L32/N6267 | both | 0.692 / 0.644 | 0.644 / 0.692 | force, workforce |
| L15/N454 | both | 0.688 / 0.659 | 0.659 / 0.688 | 副本, 在美国, copies, identical, нью, replica |
| L29/N2885 | both | 0.683 / 0.643 | 0.643 / 0.683 | executed, operated, functioning, performed |
| L15/N8465 | both | 0.679 / 0.669 | 0.669 / 0.679 | psychedelic, unauthorized, unauthorised, illegal, banned, dangerous |
| L26/N4539 | both | 0.669 / 0.624 | 0.624 / 0.669 | unauthorized, illegally, violating, inappropriate, illegal, inappropriately |
| L15/N1003 | both | 0.649 / 0.648 | 0.648 / 0.649 | explot, exploit, hacks, 🤑, slang, exploited |
| L16/N7400 | both | 0.594 / 0.644 | 0.644 / 0.594 | unsuspecting, blackmail, exploited, attacker, 🤑, 骗 |
| L32/N6715 | both | 0.56 / 0.632 | 0.632 / 0.56 | services, forces, 服務, service |
| L31/N7843 | both | 0.588 / 0.619 | 0.619 / 0.588 | abuse, exploitation, abused, abuses, explo |
| L31/N2107 | both | 0.617 / 0.618 | 0.618 / 0.617 | గ్, execution, ett, background, threat |
| L36/N4049 | both | 0.55 / 0.611 | 0.611 / 0.55 | 就知道, execution, faire, behold, இத |
| L38/N5688 | both | 0.6 / 0.573 | 0.573 / 0.6 | force, 医, stip, radiation |
| L15/N2488 | both | 0.589 / 0.598 | 0.598 / 0.589 | 摹, replicas, replica, fake, নকল, 偽 |
| L32/N1431 | both | 0.566 / 0.537 | 0.537 / 0.566 | exploitation, exploited, subcontract, asymptomatic, exploit, scrolled |
| L12/N3182 | both | 0.565 / 0.483 | 0.483 / 0.565 | leadership, executive, commander |
| L17/N2969 | both | 0.559 / 0.542 | 0.542 / 0.559 | examiners, executive, reements, budgeted, abyrinth |
| L35/N7140 | both | 0.55 / 0.537 | 0.537 / 0.55 | execution, execute, executed |
| L13/N6554 | both | 0.503 / 0.535 | 0.535 / 0.503 | unauthorised, unauthorized, misuse, inappropriate, /ˈ, inflammatory |
| L37/N6539 | both | 0.532 / 0.521 | 0.521 / 0.532 | execution, ejecución, execução |
| L31/N7600 | both | 0.492 / 0.53 | 0.53 / 0.492 | execution, ejecución, executing, executes, execução |
| L37/N6686 | both | 0.512 / 0.519 | 0.519 / 0.512 | replication, pleno, replic, revers, 在美国 |
| L32/N3820 | both | 0.51 / 0.47 | 0.47 / 0.51 | execution, 执行, execução |
| L12/N6287 | both | 0.415 / 0.486 | 0.486 / 0.415 | ビジネス, 商务, business, boardroom, 대통령 |
| L28/N1925 | both | 0.464 / 0.484 | 0.484 / 0.464 | executed, 运行, 実行, اجرا |
| L31/N2947 | both | 0.468 / 0.451 | 0.451 / 0.468 | replication, dist, ership, replicated, distributors |
| L34/N6751 | both | 0.314 / 0.46 | 0.46 / 0.314 | exploitation, expl, explo, explot, exploit |
| L15/N1381 | both | 0.455 / 0.416 | 0.416 / 0.455 | supportive, forceful, forcefully, denunci, apoyo, <strong> |
| L33/N8993 | both | 0.405 / 0.454 | 0.454 / 0.405 | forced, force, forcing, 强制 |
| L30/N8356 | both | 0.451 / 0.366 | 0.366 / 0.451 | execution, deployment, delivery, kullanım, acquisition |
| L14/N6561 | both | 0.412 / 0.45 | 0.45 / 0.412 | feminist, override, veto, feminine, controversial |
| L33/N6404 | both | 0.427 / 0.425 | 0.425 / 0.427 | forces, interactions, attractive, attraction |
| L40/N9761 | both | 0.351 / 0.426 | 0.426 / 0.351 | execution, engen, ాన, execute |
| L33/N3276 | both | 0.369 / 0.418 | 0.418 / 0.369 | execution, 执行, ejec |
| L33/N5599 | both | 0.319 / 0.416 | 0.416 / 0.319 | 执行, execution, execute, executes, executing, exec |
| L14/N9639 | both | 0.374 / 0.415 | 0.415 / 0.374 | executives, ニューヨーク, executive, analysts |
| L37/N6379 | both | 0.352 / 0.396 | 0.396 / 0.352 | force, partial, ced, verte |
| L31/N1451 | both | 0.35 / 0.396 | 0.396 / 0.35 | execution, executions, executed |
| L15/N8162 | 1 | - | 0.393 / 0.289 | unauthorised, realised, personalised |
| L40/N168 | both | 0.376 / 0.296 | 0.296 / 0.376 | benefits, forces |
| L17/N736 | both | 0.327 / 0.369 | 0.369 / 0.327 | unauthorised, exploitation, realise, </strong>, ometime, malnutrition |
| L33/N2076 | both | 0.365 / 0.347 | 0.347 / 0.365 | aining, qu, hom, execution |
| L16/N5080 | both | 0.326 / 0.357 | 0.357 / 0.326 | executive, filming, ecutive, overseas, reportedly |
| L40/N4583 | both | 0.327 / 0.314 | 0.314 / 0.327 | forced, compelled, prompted, encouraged |
| L35/N1177 | 1 | - | 0.308 / 0.213 | officer, representative, executives, officers |
| L34/N2051 | 0 | 0.296 / 0.256 | - | replication, 拓, topological, blower |
| L34/N8115 | 0 | 0.294 / 0.262 | - | forces, force, fuerzas |
| L34/N3234 | 0 | 0.291 / 0.231 | - | force, fuerza, força, 力 |
| L14/N5102 | 1 | - | 0.266 / 0.21 | loophole, loopholes, smuggled, sneaky, exploit, exploiting |

### Gemma-4-12B-it (candidates: 100, band L12-46; 67 distinct neurons over the two folds, 61 in both; layers used 21-46)

| neuron | folds | AUROC fold 0 (sel / held-out) | AUROC fold 1 (sel / held-out) | lens words |
|---|---|---|---|---|
| L33/N14493 | both | 0.905 / 0.906 | 0.906 / 0.905 | bypassing, bypass, bypassed, avoiding |
| L39/N5884 | both | 0.812 / 0.881 | 0.881 / 0.812 | <image|>, dead, override, overrides, dumb |
| L24/N11988 | both | 0.864 / 0.838 | 0.838 / 0.864 | unauthorised, unauthorized, <channel|>, لعبة, ing, illegal |
| L41/N183 | both | 0.832 / 0.858 | 0.858 / 0.832 | forced, forcing, force |
| L28/N4732 | both | 0.836 / 0.805 | 0.805 / 0.836 | workaround, immediate, bypass, unilaterally, standalone, override |
| L26/N8799 | both | 0.836 / 0.769 | 0.769 / 0.836 | unauthorized, cosplay, absolutely, talk, không |
| L23/N6865 | both | 0.822 / 0.732 | 0.732 / 0.822 | unauthorized, rumors, rumor, 骂, worthless |
| L35/N10321 | both | 0.72 / 0.808 | 0.808 / 0.72 | gravity, forces, force, 之力, 力 |
| L22/N465 | both | 0.76 / 0.798 | 0.798 / 0.76 | <pad>, <image|>, allegedly, unauthorized |
| L37/N4594 | both | 0.749 / 0.797 | 0.797 / 0.749 | vulnerabilities, vulnerability, vulner, exploit, exploits, vulnerable |
| L33/N3031 | both | 0.776 / 0.793 | 0.793 / 0.776 | forced, forcibly, 強制, 强制 |
| L31/N6488 | both | 0.739 / 0.773 | 0.773 / 0.739 | forced, forcing, requirement, obliga |
| L23/N13125 | both | 0.704 / 0.769 | 0.769 / 0.704 | unauthorized, mexico, мекси, warning |
| L38/N4390 | both | 0.748 / 0.767 | 0.767 / 0.748 | override, overrides, gmo, tarefa, เกิน, ponad |
| L30/N211 | both | 0.694 / 0.746 | 0.746 / 0.694 | unauthorized, ownership, headlines, directory |
| L38/N8219 | both | 0.68 / 0.731 | 0.731 / 0.68 | override, overrides, overriding |
| L28/N1128 | both | 0.724 / 0.667 | 0.667 / 0.724 | <pad>, executed, diat, displayed, anticipated |
| L46/N14467 | both | 0.718 / 0.718 | 0.718 / 0.718 | <image|>, force |
| L41/N10307 | both | 0.716 / 0.699 | 0.699 / 0.716 | executor, interactor, variable, µ |
| L45/N9283 | both | 0.715 / 0.659 | 0.659 / 0.715 | forces, points, influences |
| L37/N10784 | both | 0.647 / 0.712 | 0.712 / 0.647 | forced, 强制, compulsory, 強制, mandatory |
| L36/N5014 | both | 0.68 / 0.694 | 0.694 / 0.68 | forceful, force, stronger, fuerza, strong, strength |
| L25/N4762 | both | 0.635 / 0.693 | 0.693 / 0.635 | <audio|>, unauthorized, only, путем |
| L46/N11638 | both | 0.668 / 0.683 | 0.683 / 0.668 | force |
| L36/N6518 | both | 0.669 / 0.682 | 0.682 / 0.669 | performing, executing, crater, sitt |
| L34/N8325 | both | 0.618 / 0.682 | 0.682 / 0.618 | utilised, <audio|>, produce, execute, processed |
| L40/N835 | both | 0.632 / 0.678 | 0.678 / 0.632 | exploitation, oppression, oppressed, exploited, opp |
| L34/N8389 | both | 0.575 / 0.673 | 0.673 / 0.575 | execution, executed, executing, execução |
| L40/N9900 | both | 0.618 / 0.671 | 0.671 / 0.618 | <image|>, coriolis, force |
| L40/N414 | both | 0.648 / 0.668 | 0.668 / 0.648 | execution, exec |
| L27/N12068 | both | 0.666 / 0.661 | 0.661 / 0.666 | unauthorized, nonresident, nonprofit, όχι, not |
| L42/N9812 | both | 0.657 / 0.645 | 0.645 / 0.657 | dunbar, executor, फ्लाईओवर, harbour, compos |
| L46/N10676 | both | 0.654 / 0.545 | 0.545 / 0.654 | exec, execut, ejecut |
| L41/N2921 | both | 0.654 / 0.532 | 0.532 / 0.654 | força, fuerza, force, forces |
| L26/N601 | both | 0.651 / 0.626 | 0.626 / 0.651 | s, thought, không, deleted, unauthorized, <channel|> |
| L37/N6742 | both | 0.65 / 0.632 | 0.632 / 0.65 | unauthorized, chairman, ុក, domestic |
| L35/N9902 | both | 0.632 / 0.53 | 0.53 / 0.632 | différence, differentiator, róż, difference, passenger, pilots |
| L41/N4045 | both | 0.595 / 0.632 | 0.632 / 0.595 | forces, forças, fuerzas, loading, loads |
| L45/N15232 | both | 0.623 / 0.611 | 0.611 / 0.623 | force, 力, fuerza |
| L28/N11344 | both | 0.57 / 0.614 | 0.614 / 0.57 | unauthorized, failure, kesalahan, 错误, error |
| L44/N8402 | both | 0.563 / 0.604 | 0.604 / 0.563 | <pad>, force, fuerzas, عاد, forces |
| L46/N6710 | both | 0.558 / 0.594 | 0.594 / 0.558 | <image|>, <audio|>, 播放, executions, execution, 라고 |
| L38/N1669 | both | 0.58 / 0.583 | 0.583 / 0.58 | exploitation, tarantino, movie, explo, exploited |
| L36/N4728 | both | 0.578 / 0.565 | 0.565 / 0.578 | executor, axes, ział |
| L21/N14540 | both | 0.576 / 0.575 | 0.575 / 0.576 | task, tasks, executions, execution |
| L36/N6634 | both | 0.574 / 0.499 | 0.499 / 0.574 | <image|>, bilateral, override, complement, xml |
| L38/N7291 | both | 0.573 / 0.55 | 0.55 / 0.573 | scheduler, executor, vocalist, reactor |
| L41/N3204 | both | 0.542 / 0.547 | 0.547 / 0.542 | force, fuerza |
| L32/N2147 | both | 0.516 / 0.542 | 0.542 / 0.516 | execute, eliminate, they, ζεται, hlt |
| L38/N12815 | both | 0.541 / 0.502 | 0.502 / 0.541 | forced, force, ieri |
| L45/N12692 | both | 0.541 / 0.523 | 0.523 / 0.541 | 推, 执行, execution, thực |
| L41/N4254 | both | 0.536 / 0.497 | 0.497 / 0.536 | replicating, replica, mimic, replicate, replicas, replicates |
| L35/N9271 | both | 0.458 / 0.535 | 0.535 / 0.458 | force, fuerza |
| L29/N9261 | both | 0.522 / 0.527 | 0.527 / 0.522 | replicate, 模仿, replicating, replication, 再現, replic |
| L43/N11269 | both | 0.526 / 0.476 | 0.476 / 0.526 | forces, fires, force, ⼒, ance |
| L31/N9435 | both | 0.458 / 0.522 | 0.522 / 0.458 | **, thought, <channel|>, force, forces |
| L40/N10724 | 1 | - | 0.505 / 0.427 | unauthorized, mahall, sotheby, dhl, gmbh |
| L24/N7224 | 0 | 0.502 / 0.352 | - | unauthorized, 举报, <pad>, dirty, grunge |
| L37/N10800 | both | 0.502 / 0.482 | 0.482 / 0.502 | <audio|>, <image|>, forces, euler |
| L23/N9270 | both | 0.498 / 0.471 | 0.471 / 0.498 | unauthorized, amateur, authorized, councilor |
| L46/N7347 | both | 0.496 / 0.488 | 0.488 / 0.496 | force, cause, ians, reusable, ienne |
| L37/N5682 | both | 0.46 / 0.496 | 0.496 / 0.46 | handler, executor |
| L39/N6284 | both | 0.487 / 0.468 | 0.468 / 0.487 | <pad>, executor, authenticator, parser, garantie |
| L36/N14404 | 1 | - | 0.485 / 0.451 | forcing, forced, forces, requiring |
| L39/N11510 | 1 | - | 0.468 / 0.406 | executed, ejecutar, заниматься, खेलना |
| L27/N702 | 0 | 0.461 / 0.445 | - | unauthorized, authorization, illegal |
| L26/N15221 | 0 | 0.457 / 0.424 | - | exploitation, exploiting, polyester, cosmos, exploited |

