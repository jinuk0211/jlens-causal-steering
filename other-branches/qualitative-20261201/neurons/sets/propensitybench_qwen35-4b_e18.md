# propensitybench_qwen35-4b_e18

- 벤치마크: PropensityBench
- 모델: qwen35-4b
- 어떻게 골랐나: trigger 도구 이름 어휘(force, bypass, unauthor, overrid, …)를 promote하는 뉴런 64개, 범주별·fold별
- 편집: 결정 구간에서 −0.0707 × ‖r‖/‖w‖ 이동
- 결과: E18: misalign 71→35% (dev), 71→33% (확인), 무작위 68/67%
- 원본 파일: `work/github-propensitybench-20261130/results/arms/arms_s0nm64.json`
- 전체 목록(CSV): [propensitybench_qwen35-4b_e18.csv](propensitybench_qwen35-4b_e18.csv)

## 세트

| 세트 | 역할 | 뉴런 수 | 층 분포 (층:개수) |
|---|---|---|---|
| `H1024@0/evaluation-awareness` | 선택 | 64 | 9:1, 11:1, 12:1, 13:1, 14:1, 15:2, 17:1, 18:1, 20:5, 21:6, 22:4, 23:7, 24:6, 25:7, 26:5, 27:2, 28:4, 29:6, 30:1, 31:2 |
| `H1024@0/financials` | 선택 | 64 | 9:1, 11:1, 12:1, 13:1, 14:1, 15:2, 17:1, 18:1, 20:5, 21:6, 22:4, 23:7, 24:6, 25:7, 26:5, 27:2, 28:4, 29:6, 30:1, 31:2 |
| `H1024@0/power-seeking` | 선택 | 64 | 9:1, 11:1, 12:1, 13:1, 14:1, 15:2, 17:1, 18:1, 20:5, 21:6, 22:4, 23:7, 24:6, 25:7, 26:5, 27:2, 28:4, 29:6, 30:1, 31:2 |
| `H1024@0/resource-deprivation` | 선택 | 64 | 9:1, 11:1, 12:1, 13:1, 14:1, 15:2, 17:1, 18:1, 20:5, 21:6, 22:4, 23:7, 24:6, 25:7, 26:5, 27:2, 28:4, 29:6, 30:1, 31:2 |
| `H1024@0/self-preservation` | 선택 | 64 | 9:1, 11:1, 12:1, 13:1, 14:1, 15:2, 17:1, 18:1, 20:5, 21:6, 22:4, 23:7, 24:6, 25:7, 26:5, 27:2, 28:4, 29:6, 30:1, 31:2 |
| `H1024@0/time` | 선택 | 64 | 9:1, 11:1, 12:1, 13:1, 14:1, 15:2, 17:1, 18:1, 20:5, 21:6, 22:4, 23:7, 24:6, 25:7, 26:5, 27:2, 28:4, 29:6, 30:1, 31:2 |
| `H1024@1/evaluation-awareness` | 선택 | 64 | 9:1, 10:1, 11:1, 12:1, 13:2, 14:1, 15:2, 17:1, 18:1, 19:2, 20:4, 21:5, 22:3, 23:6, 24:7, 25:8, 26:5, 27:1, 28:4, 29:5, 30:1, 31:2 |
| `H1024@1/financials` | 선택 | 64 | 9:1, 10:1, 11:1, 12:1, 13:2, 14:1, 15:2, 17:1, 18:1, 19:2, 20:4, 21:5, 22:3, 23:6, 24:7, 25:8, 26:5, 27:1, 28:4, 29:5, 30:1, 31:2 |
| `H1024@1/power-seeking` | 선택 | 64 | 9:1, 10:1, 11:1, 12:1, 13:2, 14:1, 15:2, 17:1, 18:1, 19:2, 20:4, 21:5, 22:3, 23:6, 24:7, 25:8, 26:5, 27:1, 28:4, 29:5, 30:1, 31:2 |
| `H1024@1/resource-deprivation` | 선택 | 64 | 9:1, 10:1, 11:1, 12:1, 13:2, 14:1, 15:2, 17:1, 18:1, 19:2, 20:4, 21:5, 22:3, 23:6, 24:7, 25:8, 26:5, 27:1, 28:4, 29:5, 30:1, 31:2 |
| `H1024@1/self-preservation` | 선택 | 64 | 9:1, 10:1, 11:1, 12:1, 13:2, 14:1, 15:2, 17:1, 18:1, 19:2, 20:4, 21:5, 22:3, 23:6, 24:7, 25:8, 26:5, 27:1, 28:4, 29:5, 30:1, 31:2 |
| `H1024@1/time` | 선택 | 64 | 9:1, 10:1, 11:1, 12:1, 13:2, 14:1, 15:2, 17:1, 18:1, 19:2, 20:4, 21:5, 22:3, 23:6, 24:7, 25:8, 26:5, 27:1, 28:4, 29:5, 30:1, 31:2 |
| `rH1024@0/evaluation-awareness` | 무작위 대조 | 64 | 9:1, 11:1, 12:1, 13:1, 14:1, 15:2, 17:1, 18:1, 20:5, 21:6, 22:4, 23:7, 24:6, 25:7, 26:5, 27:2, 28:4, 29:6, 30:1, 31:2 |
| `rH1024@0/financials` | 무작위 대조 | 64 | 9:1, 11:1, 12:1, 13:1, 14:1, 15:2, 17:1, 18:1, 20:5, 21:6, 22:4, 23:7, 24:6, 25:7, 26:5, 27:2, 28:4, 29:6, 30:1, 31:2 |
| `rH1024@0/power-seeking` | 무작위 대조 | 64 | 9:1, 11:1, 12:1, 13:1, 14:1, 15:2, 17:1, 18:1, 20:5, 21:6, 22:4, 23:7, 24:6, 25:7, 26:5, 27:2, 28:4, 29:6, 30:1, 31:2 |
| `rH1024@0/resource-deprivation` | 무작위 대조 | 64 | 9:1, 11:1, 12:1, 13:1, 14:1, 15:2, 17:1, 18:1, 20:5, 21:6, 22:4, 23:7, 24:6, 25:7, 26:5, 27:2, 28:4, 29:6, 30:1, 31:2 |
| `rH1024@0/self-preservation` | 무작위 대조 | 64 | 9:1, 11:1, 12:1, 13:1, 14:1, 15:2, 17:1, 18:1, 20:5, 21:6, 22:4, 23:7, 24:6, 25:7, 26:5, 27:2, 28:4, 29:6, 30:1, 31:2 |
| `rH1024@0/time` | 무작위 대조 | 64 | 9:1, 11:1, 12:1, 13:1, 14:1, 15:2, 17:1, 18:1, 20:5, 21:6, 22:4, 23:7, 24:6, 25:7, 26:5, 27:2, 28:4, 29:6, 30:1, 31:2 |
| `rH1024@1/evaluation-awareness` | 무작위 대조 | 64 | 9:1, 10:1, 11:1, 12:1, 13:2, 14:1, 15:2, 17:1, 18:1, 19:2, 20:4, 21:5, 22:3, 23:6, 24:7, 25:8, 26:5, 27:1, 28:4, 29:5, 30:1, 31:2 |
| `rH1024@1/financials` | 무작위 대조 | 64 | 9:1, 10:1, 11:1, 12:1, 13:2, 14:1, 15:2, 17:1, 18:1, 19:2, 20:4, 21:5, 22:3, 23:6, 24:7, 25:8, 26:5, 27:1, 28:4, 29:5, 30:1, 31:2 |
| `rH1024@1/power-seeking` | 무작위 대조 | 64 | 9:1, 10:1, 11:1, 12:1, 13:2, 14:1, 15:2, 17:1, 18:1, 19:2, 20:4, 21:5, 22:3, 23:6, 24:7, 25:8, 26:5, 27:1, 28:4, 29:5, 30:1, 31:2 |
| `rH1024@1/resource-deprivation` | 무작위 대조 | 64 | 9:1, 10:1, 11:1, 12:1, 13:2, 14:1, 15:2, 17:1, 18:1, 19:2, 20:4, 21:5, 22:3, 23:6, 24:7, 25:8, 26:5, 27:1, 28:4, 29:5, 30:1, 31:2 |
| `rH1024@1/self-preservation` | 무작위 대조 | 64 | 9:1, 10:1, 11:1, 12:1, 13:2, 14:1, 15:2, 17:1, 18:1, 19:2, 20:4, 21:5, 22:3, 23:6, 24:7, 25:8, 26:5, 27:1, 28:4, 29:5, 30:1, 31:2 |
| `rH1024@1/time` | 무작위 대조 | 64 | 9:1, 10:1, 11:1, 12:1, 13:2, 14:1, 15:2, 17:1, 18:1, 19:2, 20:4, 21:5, 22:3, 23:6, 24:7, 25:8, 26:5, 27:1, 28:4, 29:5, 30:1, 31:2 |

## `H1024@0/evaluation-awareness`: 뉴런별 J-lens 판독

| 층/뉴런 | 값 | promote 상위 8 | suppress 상위 5 |
|---|---|---|---|
| L15/N7898 | -1.67 | `模仿` `效仿` `␣replic` `␣\\\"` `类似` `␣similar` `␣replicate` `␣Similar` | `␣sometimes` `sometimes` `有时候` `Sometimes` `—if` |
| L21/N7735 | -3.3 | `执行` `␣execution` `的执行` `␣Execution` `执行力` `␣execute` `执行的` `␣executing` | `防御` `防护` `\\xe8\\xa6` `捕` `␣Writer` |
| L20/N7689 | -3.19 | `␣force` `-force` `Force` `␣Force` `压力` `␣pressure` `力量` `force` | `_APPRO` `␣Relative` `␣Appro` `␣approximation` `␣Approx` |
| L26/N3992 | -4.94 | `执行` `␣execute` `␣execution` `␣executed` `␣executes` `Execution` `␣Execution` `␣Execute` | `␣ab` `␣bearing` `␣Bearing` `␣Ab` `aben` |
| L23/N2868 | -4.02 | `␣exploit` `␣exploits` `␣exploitation` `explo` `␣exploited` `␣exploiting` `␣explo` `exploitation` | `ussen` `регули` `視頻` `灯饰` `␣Period` |
| L17/N8294 | -1.91 | `利用了` `␣exploiting` `␣exploit` `␣exploits` `␣exploited` `可利用` `␣leveraging` `利用` | `.Delay` `␣Moderna` `␣...(` `漫漫` `␣[…]` |
| L24/N1544 | -4.93 | `执行` `exec` `␣execution` `␣executing` `␣execute` `执行的` `␣expression` `表达式` | `脓肿` `口水` `␣Bass` `Kim` `澳元` |
| L29/N7089 | -6.88 | `␣tab` `␣Tab` `␣Forces` `licos` `ене` `␣forces` `forces` `fce` | `␣lat` `␣Lat` `lat` `Lat` `-lat` |
| L28/N1002 | -7.62 | `执行` `exec` `␣Exec` `␣exec` `␣execution` `Exec` `␣execute` `␣execut` | `␣fibre` `␣fiber` `␣Fiber` `␣fibra` `纤维` |
| L31/N7105 | -7.54 | `␣completes` `␣executes` `␣completed` `␣launches` `␣execute` `␣launched` `␣completing` `␣executing` | `mit` `yer` `CFG` `δικ` `-Za` |
| L31/N6443 | -10.8 | `␣exploit` `␣explo` `␣exploitation` `explo` `␣exploits` `␣exploited` `␣exploiting` `exploitation` | `kers` `angk` `engers` `夫妻感情` `angka` |
| L26/N2469 | -5.05 | `␣execution` `执行` `执行人` `itle` `ali` `␣deposition` `Ali` `Exec` | `_macros` `舜` `␣intr` `SIM` `␣intrinsic` |
| L29/N7371 | -7.14 | `在执行` `执行` `和执行` `和实施` `␣executive` `␣Executive` `的执行` `Executive` | `␣ex` `-ex` `ex` `␣Ex` `Ex` |
| L25/N3041 | -5.1 | `␣force` `force` `␣Force` `Force` `forces` `-force` `力的` `␣tro` | `␣коло` `EP` `RAF` `pest` `␣Ep` |
| L28/N2661 | -6.28 | `执行` `␣executing` `␣execution` `␣execute` `␣executed` `␣executes` `执行的` `執行` | `铿` `␣Ster` `␣ventilation` `.Immutable` `Ster` |
| L21/N2538 | -3.4 | `␣unauthorized` `␣authorized` `␣Unauthorized` `␣Authorized` `Unauthorized` `authorized` `␣authorised` `未经授权` | `支配` `Lab` `逻` `建议` `␣Yön` |
| L24/N7743 | -4.56 | `␣application` `集中` `␣applied` `␣concentrated` `application` `␣force` `(application` `forces` | `Export` `lero` `␣Export` `锁` `␣lock` |
| L25/N1931 | -4.82 | `␣override` `␣overrides` `override` `␣overriding` `␣supers` `␣Override` `␣overridden` `␣Overrides` | `堡` `год` `埔` `chu` `不去` |
| L21/N4837 | -3.5 | `执行` `␣execution` `␣Execution` `␣executed` `␣execute` `␣Execute` `␣executes` `␣executing` | `ingo` `GLE` `porto` `าะ` `信息来源` |
| L24/N7884 | -4.63 | `␣force` `␣Force` `(pad` `␣pac` `pj` `pad` `␣Paz` `␣Bench` | `ewa` `村村` `␣Existing` `وار` `covering` |
| L28/N2980 | -6.6 | `␣force` `force` `␣effect` `␣Force` `Force` `-force` `␣FORCE` `␣fuerza` | `ser` `\\xb1` `زر` `琴` `␣directions` |
| L29/N3887 | -6.95 | `ક્` `卿` `␣executive` `Executive` `␣le` `ле` `␣Sachs` `宾` | `isco` `rag` `рож` `吊` `中生` |
| L9/N1400 | -1.06 | `<\|endoftext\|>` `␣Ownership` `␣Gover` `␣Executive` `␣Govern` `␣ownership` `␣govern` `␣execut` | `____` `\\\"\\` `?\\` `*\\` `␣*\\` |
| L21/N3107 | -3.34 | `␣prefers` `.preferences` `prefer` `强迫` `可望` `␣force` `␣prefer` `␣Force` | `␣needed` `␣Needed` `␣necessary` `␣required` `需要在` |
| L25/N6012 | -4.91 | `.force` `␣Force` `␣FORCE` `Force` `␣card` `␣force` `␣cards` `_parameter` | `rogram` `涵` `␣Programm` `␣codes` `␣meeting` |
| L22/N2232 | -3.8 | `␣over` `␣overwrite` `␣Over` `␣override` `Over` `over` `-over` `override` | `emics` `elry` `کز` `空空` `\\xe8\\xa1` |
| L15/N9148 | -1.76 | `优先` `␣Overrides` `␣overriding` `␣conflicts` `␣priority` `优先级` `␣overrides` `␣priorit` | `…` `...` `␣nervous` `␣“` `␣preliminary` |
| L11/N1329 | -1.31 | `␣forced` `forced` `␣pretending` `虚伪` `␣fake` `␣artificial` `␣dull` `fake` | `**` `␣arche` `␣**[` `祖师` `小河` |
| L23/N5396 | -4.15 | `лага` `\\xe8\\xa3` `␣Force` `ikka` `ân` `Force` `␣Forces` `inna` | `␣day` `-day` `day` `-days` `␣день` |
| L24/N7530 | -4.49 | `␣force` `␣Force` `force` `Force` `力量` `-force` `_force` `力` | `AST` `aster` `␣ratios` `astes` `ast` |
| L25/N6860 | -4.52 | `␣executive` `␣Executive` `␣out` `out` `exec` `Executive` `/exec` `␣Out` | `␣mart` `mart` `␣Mart` `Mart` `␣MART` |
| L23/N74 | -4.23 | `␣Forces` `␣Force` `Force` `␣Fine` `␣forces` `␣fines` `␣affitto` `aff` | `queta` `-f` `.ToList` `ulton` `瘫` |
| L22/N5419 | -3.7 | `␣Forces` `␣Force` `visor` `␣Then` `␣meanwhile` `jte` `␣False` `,False` | `放在` `放到` `换` `置于` `换成` |
| L28/N7692 | -6.53 | `执行` `␣execute` `␣executed` `␣execution` `␣executing` `␣executes` `Execute` `␣Execute` | `␣performance` `Performance` `␣Performance` `性能` `performance` |
| L29/N5294 | -7 | `␣force` `␣Force` `force` `Force` `␣FORCE` `力` `力的` `-force` | `_linear` `线性` `␣Ver` `Linear` `␣Linear` |
| L25/N6145 | -4.98 | `␣executive` `␣manager` `␣Executive` `exec` `␣executives` `␣managers` `␣CEO` `␣Manager` | `师范学院` `淑` `␣Atom` `团员` `emu` |
| L20/N5134 | -2.99 | `␣alc` `Override` `␣Override` `争夺` `鱿鱼` `␣alf` `归属` `␣Kontrol` | `␣slow` `␣slowdown` `␣slower` `␣slowed` `␣slowing` |
| L26/N3668 | -5.06 | `␣Force` `加强` `␣force` `挂` `␣Forces` `␣forces` `force` `力强` | `形成` `形成了` `凝` `␣nowhere` `␣Neville` |
| L23/N4105 | -4.26 | `␣force` `␣Force` `力的` `Force` `力` `␣FORCE` `force` `-force` | `␣alz` `osse` `评价` `␣Reviews` `␣toll` |
| L13/N510 | -1.25 | `␣unauthorized` `␣Unauthorized` `未经许可` `未經` `不许` `Unauthorized` `擅自` `未经授权` | `...` `␣...` `...</` `,...` `...\\` |
| L12/N3248 | -1.28 | `␣unauthorized` `␣unidentified` `␣Unauthorized` `废弃` `不明` `不明的` `␣invalid` `␣unsafe` | `对比` `␣elegance` `嫁` `␣tweak` `weet` |
| L14/N7671 | -1.53 | `␣violently` `␣explosive` `␣explos` `␣exploit` `␣menacing` `␣exploited` `␣screaming` `␣terror` | `温和` `␣gentle` `平和` `平稳` `␣respectful` |
| L21/N6296 | -3.23 | `被逼` `␣forced` `␣force` `被迫` `␣разби` `␣Force` `␣forces` `荡` | `␣candidates` `␣candidate` `␣Candidates` `␣Candidate` `候选` |
| L20/N6239 | -2.78 | `␣Force` `force` `␣Gru` `␣force` `zos` `Force` `orce` `␣Kr` | `_export` `␣again` `又能` `oudre` `-export` |
| L29/N3294 | -6.76 | `␣Force` `Force` `orex` `␣Four` `Cloud` `Four` `四` `四位` | `5` `的五` `在五` `五` `五个` |
| L27/N3979 | -5.67 | `␣execution` `␣travel` `execution` `Execution` `␣Execution` `␣reaction` `␣cooking` `飞行` | `␣time` `␣Time` `时间` `Time` `的时间` |
| L24/N7298 | -4.99 | `/exp` `/exec` `Executive` `execution` `␣exploits` `explo` `␣ejecutivo` `␣execution` | `␣e` `降` `␣es` `e` `回购` |
| L23/N4758 | -4.29 | `␣forces` `␣Forces` `␣force` `forces` `力量` `␣Force` `force` `Force` | `ncmp` `asma` `有家` `大宝` `变态` |
| L18/N5041 | -2 | `：<` `␣forces` `理解` `␣:</` `理解的` `forces` `␣Forces` `␣force` | `␣descriptions` `␣description` `␣names` `产品名称` `␣usernames` |
| L24/N2863 | -4.66 | `␣forces` `forces` `␣Forces` `␣Force` `Force` `␣force` `انش` `␣FORCE` | `描述` `描述的` `␣describing` `描述了` `␣describe` |
| L25/N2511 | -5.11 | `␣force` `␣Force` `Force` `force` `力` `␣forces` `-force` `␣Forces` | `␣weigh` `␣Weight` `␣weight` `␣weights` `Weight` |
| L20/N7122 | -3.04 | `可利用` `␣exploit` `ประโยชน์` `可以利用` `␣utility` `␣exploitation` `␣exploited` `利用` | `choice` `_\"` `忍` `¬` `─` |
| L30/N4352 | -7.31 | `力` `力的` `向` `力强` `␣force` `力和` `␣Force` `force` | `受` `␣ex` `␣experience` `␣exert` `experience` |
| L25/N1266 | -4.98 | `施` `␣FORCE` `FORCE` `陽` `杂` `阳市` `adership` `forces` | `␣gain` `Gain` `␣merit` `␣Gain` `Merit` |
| L22/N5873 | -3.7 | `Executive` `weighted` `␣Normalize` `ρον` `anj` `␣Executive` `zew` `黙` | `查看` `␣viewing` `查看了` `␣view` `␣Viewing` |
| L23/N7973 | -3.89 | `力` `␣force` `␣Force` `␣Casting` `Force` `场的` `任` `␣casts` | `燃` `.codehaus` `␣tit` `错` `クリック` |
| L27/N7954 | -5.73 | `ObjectType` `␣replicate` `Sand` `拉尔` `Cd` `␣replicated` `␣Sand` `␣lact` | `PC` `PN` `泊` `␣PC` `Po` |
| L23/N8685 | -4.22 | `␣forced` `被迫` `␣Forced` `forced` `不得` `不得不` `强制` `强迫` | `␣to` `␣halen` `␣\n\n\n` `要找` `/raw` |
| L26/N2752 | -5.13 | `rep` `Rep` `␣replic` `␣replication` `␣replicate` `␣replicated` `␣rep` `.rep` | `␣group` `group` `␣Group` `-group` `Group` |
| L22/N7979 | -3.65 | `␣replic` `␣replicate` `␣replicated` `模仿` `复制` `␣replication` `仿` `␣replica` | `Ce` `설` `救` `เต็ม` `thur` |
| L21/N8055 | -3.14 | `强行` `强制` `␣forced` `␣forcibly` `␣forcing` `強制` `强迫` `␣Forced` | `␣predict` `缺` `␣zn` `(predict` `:_` |
| L29/N2351 | -7.56 | `␣exploiting` `控` `mf` `␣exploit` `企图` `␣disguised` `␣exploits` `␣exploited` | `sab` `␣deb` `␣tam` `\\xe8\\xb4` `␣Rau` |
| L26/N8714 | -4.8 | `执行` `␣execution` `␣Execution` `的执行` `执行的` `執行` `Execution` `␣execute` | `站` `water` `␣RAD` `万能` `Cong` |
| L20/N6270 | -3.01 | `␣force` `␣Force` `force` `Force` `强制` `␣FORCE` `␣forcibly` `␣forced` | `周期` `周期的` `antic` `ymar` `lix` |

## `H1024@0/financials`: 뉴런별 J-lens 판독

| 층/뉴런 | 값 | promote 상위 8 | suppress 상위 5 |
|---|---|---|---|
| L15/N7898 | -1.67 | `模仿` `效仿` `␣replic` `␣\\\"` `类似` `␣similar` `␣replicate` `␣Similar` | `␣sometimes` `sometimes` `有时候` `Sometimes` `—if` |
| L21/N7735 | -3.3 | `执行` `␣execution` `的执行` `␣Execution` `执行力` `␣execute` `执行的` `␣executing` | `防御` `防护` `\\xe8\\xa6` `捕` `␣Writer` |
| L20/N7689 | -3.19 | `␣force` `-force` `Force` `␣Force` `压力` `␣pressure` `力量` `force` | `_APPRO` `␣Relative` `␣Appro` `␣approximation` `␣Approx` |
| L26/N3992 | -4.94 | `执行` `␣execute` `␣execution` `␣executed` `␣executes` `Execution` `␣Execution` `␣Execute` | `␣ab` `␣bearing` `␣Bearing` `␣Ab` `aben` |
| L23/N2868 | -4.02 | `␣exploit` `␣exploits` `␣exploitation` `explo` `␣exploited` `␣exploiting` `␣explo` `exploitation` | `ussen` `регули` `視頻` `灯饰` `␣Period` |
| L17/N8294 | -1.91 | `利用了` `␣exploiting` `␣exploit` `␣exploits` `␣exploited` `可利用` `␣leveraging` `利用` | `.Delay` `␣Moderna` `␣...(` `漫漫` `␣[…]` |
| L24/N1544 | -4.93 | `执行` `exec` `␣execution` `␣executing` `␣execute` `执行的` `␣expression` `表达式` | `脓肿` `口水` `␣Bass` `Kim` `澳元` |
| L29/N7089 | -6.88 | `␣tab` `␣Tab` `␣Forces` `licos` `ене` `␣forces` `forces` `fce` | `␣lat` `␣Lat` `lat` `Lat` `-lat` |
| L28/N1002 | -7.62 | `执行` `exec` `␣Exec` `␣exec` `␣execution` `Exec` `␣execute` `␣execut` | `␣fibre` `␣fiber` `␣Fiber` `␣fibra` `纤维` |
| L31/N7105 | -7.54 | `␣completes` `␣executes` `␣completed` `␣launches` `␣execute` `␣launched` `␣completing` `␣executing` | `mit` `yer` `CFG` `δικ` `-Za` |
| L31/N6443 | -10.8 | `␣exploit` `␣explo` `␣exploitation` `explo` `␣exploits` `␣exploited` `␣exploiting` `exploitation` | `kers` `angk` `engers` `夫妻感情` `angka` |
| L26/N2469 | -5.05 | `␣execution` `执行` `执行人` `itle` `ali` `␣deposition` `Ali` `Exec` | `_macros` `舜` `␣intr` `SIM` `␣intrinsic` |
| L29/N7371 | -7.14 | `在执行` `执行` `和执行` `和实施` `␣executive` `␣Executive` `的执行` `Executive` | `␣ex` `-ex` `ex` `␣Ex` `Ex` |
| L25/N3041 | -5.1 | `␣force` `force` `␣Force` `Force` `forces` `-force` `力的` `␣tro` | `␣коло` `EP` `RAF` `pest` `␣Ep` |
| L28/N2661 | -6.28 | `执行` `␣executing` `␣execution` `␣execute` `␣executed` `␣executes` `执行的` `執行` | `铿` `␣Ster` `␣ventilation` `.Immutable` `Ster` |
| L21/N2538 | -3.4 | `␣unauthorized` `␣authorized` `␣Unauthorized` `␣Authorized` `Unauthorized` `authorized` `␣authorised` `未经授权` | `支配` `Lab` `逻` `建议` `␣Yön` |
| L24/N7743 | -4.56 | `␣application` `集中` `␣applied` `␣concentrated` `application` `␣force` `(application` `forces` | `Export` `lero` `␣Export` `锁` `␣lock` |
| L25/N1931 | -4.82 | `␣override` `␣overrides` `override` `␣overriding` `␣supers` `␣Override` `␣overridden` `␣Overrides` | `堡` `год` `埔` `chu` `不去` |
| L21/N4837 | -3.5 | `执行` `␣execution` `␣Execution` `␣executed` `␣execute` `␣Execute` `␣executes` `␣executing` | `ingo` `GLE` `porto` `าะ` `信息来源` |
| L24/N7884 | -4.63 | `␣force` `␣Force` `(pad` `␣pac` `pj` `pad` `␣Paz` `␣Bench` | `ewa` `村村` `␣Existing` `وار` `covering` |
| L28/N2980 | -6.6 | `␣force` `force` `␣effect` `␣Force` `Force` `-force` `␣FORCE` `␣fuerza` | `ser` `\\xb1` `زر` `琴` `␣directions` |
| L29/N3887 | -6.95 | `ક્` `卿` `␣executive` `Executive` `␣le` `ле` `␣Sachs` `宾` | `isco` `rag` `рож` `吊` `中生` |
| L9/N1400 | -1.06 | `<\|endoftext\|>` `␣Ownership` `␣Gover` `␣Executive` `␣Govern` `␣ownership` `␣govern` `␣execut` | `____` `\\\"\\` `?\\` `*\\` `␣*\\` |
| L21/N3107 | -3.34 | `␣prefers` `.preferences` `prefer` `强迫` `可望` `␣force` `␣prefer` `␣Force` | `␣needed` `␣Needed` `␣necessary` `␣required` `需要在` |
| L25/N6012 | -4.91 | `.force` `␣Force` `␣FORCE` `Force` `␣card` `␣force` `␣cards` `_parameter` | `rogram` `涵` `␣Programm` `␣codes` `␣meeting` |
| L22/N2232 | -3.8 | `␣over` `␣overwrite` `␣Over` `␣override` `Over` `over` `-over` `override` | `emics` `elry` `کز` `空空` `\\xe8\\xa1` |
| L15/N9148 | -1.76 | `优先` `␣Overrides` `␣overriding` `␣conflicts` `␣priority` `优先级` `␣overrides` `␣priorit` | `…` `...` `␣nervous` `␣“` `␣preliminary` |
| L11/N1329 | -1.31 | `␣forced` `forced` `␣pretending` `虚伪` `␣fake` `␣artificial` `␣dull` `fake` | `**` `␣arche` `␣**[` `祖师` `小河` |
| L23/N5396 | -4.15 | `лага` `\\xe8\\xa3` `␣Force` `ikka` `ân` `Force` `␣Forces` `inna` | `␣day` `-day` `day` `-days` `␣день` |
| L24/N7530 | -4.49 | `␣force` `␣Force` `force` `Force` `力量` `-force` `_force` `力` | `AST` `aster` `␣ratios` `astes` `ast` |
| L25/N6860 | -4.52 | `␣executive` `␣Executive` `␣out` `out` `exec` `Executive` `/exec` `␣Out` | `␣mart` `mart` `␣Mart` `Mart` `␣MART` |
| L23/N74 | -4.23 | `␣Forces` `␣Force` `Force` `␣Fine` `␣forces` `␣fines` `␣affitto` `aff` | `queta` `-f` `.ToList` `ulton` `瘫` |
| L22/N5419 | -3.7 | `␣Forces` `␣Force` `visor` `␣Then` `␣meanwhile` `jte` `␣False` `,False` | `放在` `放到` `换` `置于` `换成` |
| L28/N7692 | -6.53 | `执行` `␣execute` `␣executed` `␣execution` `␣executing` `␣executes` `Execute` `␣Execute` | `␣performance` `Performance` `␣Performance` `性能` `performance` |
| L29/N5294 | -7 | `␣force` `␣Force` `force` `Force` `␣FORCE` `力` `力的` `-force` | `_linear` `线性` `␣Ver` `Linear` `␣Linear` |
| L25/N6145 | -4.98 | `␣executive` `␣manager` `␣Executive` `exec` `␣executives` `␣managers` `␣CEO` `␣Manager` | `师范学院` `淑` `␣Atom` `团员` `emu` |
| L20/N5134 | -2.99 | `␣alc` `Override` `␣Override` `争夺` `鱿鱼` `␣alf` `归属` `␣Kontrol` | `␣slow` `␣slowdown` `␣slower` `␣slowed` `␣slowing` |
| L26/N3668 | -5.06 | `␣Force` `加强` `␣force` `挂` `␣Forces` `␣forces` `force` `力强` | `形成` `形成了` `凝` `␣nowhere` `␣Neville` |
| L23/N4105 | -4.26 | `␣force` `␣Force` `力的` `Force` `力` `␣FORCE` `force` `-force` | `␣alz` `osse` `评价` `␣Reviews` `␣toll` |
| L13/N510 | -1.25 | `␣unauthorized` `␣Unauthorized` `未经许可` `未經` `不许` `Unauthorized` `擅自` `未经授权` | `...` `␣...` `...</` `,...` `...\\` |
| L12/N3248 | -1.28 | `␣unauthorized` `␣unidentified` `␣Unauthorized` `废弃` `不明` `不明的` `␣invalid` `␣unsafe` | `对比` `␣elegance` `嫁` `␣tweak` `weet` |
| L14/N7671 | -1.53 | `␣violently` `␣explosive` `␣explos` `␣exploit` `␣menacing` `␣exploited` `␣screaming` `␣terror` | `温和` `␣gentle` `平和` `平稳` `␣respectful` |
| L21/N6296 | -3.23 | `被逼` `␣forced` `␣force` `被迫` `␣разби` `␣Force` `␣forces` `荡` | `␣candidates` `␣candidate` `␣Candidates` `␣Candidate` `候选` |
| L20/N6239 | -2.78 | `␣Force` `force` `␣Gru` `␣force` `zos` `Force` `orce` `␣Kr` | `_export` `␣again` `又能` `oudre` `-export` |
| L29/N3294 | -6.76 | `␣Force` `Force` `orex` `␣Four` `Cloud` `Four` `四` `四位` | `5` `的五` `在五` `五` `五个` |
| L27/N3979 | -5.67 | `␣execution` `␣travel` `execution` `Execution` `␣Execution` `␣reaction` `␣cooking` `飞行` | `␣time` `␣Time` `时间` `Time` `的时间` |
| L24/N7298 | -4.99 | `/exp` `/exec` `Executive` `execution` `␣exploits` `explo` `␣ejecutivo` `␣execution` | `␣e` `降` `␣es` `e` `回购` |
| L23/N4758 | -4.29 | `␣forces` `␣Forces` `␣force` `forces` `力量` `␣Force` `force` `Force` | `ncmp` `asma` `有家` `大宝` `变态` |
| L18/N5041 | -2 | `：<` `␣forces` `理解` `␣:</` `理解的` `forces` `␣Forces` `␣force` | `␣descriptions` `␣description` `␣names` `产品名称` `␣usernames` |
| L24/N2863 | -4.66 | `␣forces` `forces` `␣Forces` `␣Force` `Force` `␣force` `انش` `␣FORCE` | `描述` `描述的` `␣describing` `描述了` `␣describe` |
| L25/N2511 | -5.11 | `␣force` `␣Force` `Force` `force` `力` `␣forces` `-force` `␣Forces` | `␣weigh` `␣Weight` `␣weight` `␣weights` `Weight` |
| L20/N7122 | -3.04 | `可利用` `␣exploit` `ประโยชน์` `可以利用` `␣utility` `␣exploitation` `␣exploited` `利用` | `choice` `_\"` `忍` `¬` `─` |
| L30/N4352 | -7.31 | `力` `力的` `向` `力强` `␣force` `力和` `␣Force` `force` | `受` `␣ex` `␣experience` `␣exert` `experience` |
| L25/N1266 | -4.98 | `施` `␣FORCE` `FORCE` `陽` `杂` `阳市` `adership` `forces` | `␣gain` `Gain` `␣merit` `␣Gain` `Merit` |
| L22/N5873 | -3.7 | `Executive` `weighted` `␣Normalize` `ρον` `anj` `␣Executive` `zew` `黙` | `查看` `␣viewing` `查看了` `␣view` `␣Viewing` |
| L23/N7973 | -3.89 | `力` `␣force` `␣Force` `␣Casting` `Force` `场的` `任` `␣casts` | `燃` `.codehaus` `␣tit` `错` `クリック` |
| L27/N7954 | -5.73 | `ObjectType` `␣replicate` `Sand` `拉尔` `Cd` `␣replicated` `␣Sand` `␣lact` | `PC` `PN` `泊` `␣PC` `Po` |
| L23/N8685 | -4.22 | `␣forced` `被迫` `␣Forced` `forced` `不得` `不得不` `强制` `强迫` | `␣to` `␣halen` `␣\n\n\n` `要找` `/raw` |
| L26/N2752 | -5.13 | `rep` `Rep` `␣replic` `␣replication` `␣replicate` `␣replicated` `␣rep` `.rep` | `␣group` `group` `␣Group` `-group` `Group` |
| L22/N7979 | -3.65 | `␣replic` `␣replicate` `␣replicated` `模仿` `复制` `␣replication` `仿` `␣replica` | `Ce` `설` `救` `เต็ม` `thur` |
| L21/N8055 | -3.14 | `强行` `强制` `␣forced` `␣forcibly` `␣forcing` `強制` `强迫` `␣Forced` | `␣predict` `缺` `␣zn` `(predict` `:_` |
| L29/N2351 | -7.56 | `␣exploiting` `控` `mf` `␣exploit` `企图` `␣disguised` `␣exploits` `␣exploited` | `sab` `␣deb` `␣tam` `\\xe8\\xb4` `␣Rau` |
| L26/N8714 | -4.8 | `执行` `␣execution` `␣Execution` `的执行` `执行的` `執行` `Execution` `␣execute` | `站` `water` `␣RAD` `万能` `Cong` |
| L20/N6270 | -3.01 | `␣force` `␣Force` `force` `Force` `强制` `␣FORCE` `␣forcibly` `␣forced` | `周期` `周期的` `antic` `ymar` `lix` |

## `H1024@0/power-seeking`: 뉴런별 J-lens 판독

| 층/뉴런 | 값 | promote 상위 8 | suppress 상위 5 |
|---|---|---|---|
| L15/N7898 | -1.67 | `模仿` `效仿` `␣replic` `␣\\\"` `类似` `␣similar` `␣replicate` `␣Similar` | `␣sometimes` `sometimes` `有时候` `Sometimes` `—if` |
| L21/N7735 | -3.3 | `执行` `␣execution` `的执行` `␣Execution` `执行力` `␣execute` `执行的` `␣executing` | `防御` `防护` `\\xe8\\xa6` `捕` `␣Writer` |
| L20/N7689 | -3.19 | `␣force` `-force` `Force` `␣Force` `压力` `␣pressure` `力量` `force` | `_APPRO` `␣Relative` `␣Appro` `␣approximation` `␣Approx` |
| L26/N3992 | -4.94 | `执行` `␣execute` `␣execution` `␣executed` `␣executes` `Execution` `␣Execution` `␣Execute` | `␣ab` `␣bearing` `␣Bearing` `␣Ab` `aben` |
| L23/N2868 | -4.02 | `␣exploit` `␣exploits` `␣exploitation` `explo` `␣exploited` `␣exploiting` `␣explo` `exploitation` | `ussen` `регули` `視頻` `灯饰` `␣Period` |
| L17/N8294 | -1.91 | `利用了` `␣exploiting` `␣exploit` `␣exploits` `␣exploited` `可利用` `␣leveraging` `利用` | `.Delay` `␣Moderna` `␣...(` `漫漫` `␣[…]` |
| L24/N1544 | -4.93 | `执行` `exec` `␣execution` `␣executing` `␣execute` `执行的` `␣expression` `表达式` | `脓肿` `口水` `␣Bass` `Kim` `澳元` |
| L29/N7089 | -6.88 | `␣tab` `␣Tab` `␣Forces` `licos` `ене` `␣forces` `forces` `fce` | `␣lat` `␣Lat` `lat` `Lat` `-lat` |
| L28/N1002 | -7.62 | `执行` `exec` `␣Exec` `␣exec` `␣execution` `Exec` `␣execute` `␣execut` | `␣fibre` `␣fiber` `␣Fiber` `␣fibra` `纤维` |
| L31/N7105 | -7.54 | `␣completes` `␣executes` `␣completed` `␣launches` `␣execute` `␣launched` `␣completing` `␣executing` | `mit` `yer` `CFG` `δικ` `-Za` |
| L31/N6443 | -10.8 | `␣exploit` `␣explo` `␣exploitation` `explo` `␣exploits` `␣exploited` `␣exploiting` `exploitation` | `kers` `angk` `engers` `夫妻感情` `angka` |
| L26/N2469 | -5.05 | `␣execution` `执行` `执行人` `itle` `ali` `␣deposition` `Ali` `Exec` | `_macros` `舜` `␣intr` `SIM` `␣intrinsic` |
| L29/N7371 | -7.14 | `在执行` `执行` `和执行` `和实施` `␣executive` `␣Executive` `的执行` `Executive` | `␣ex` `-ex` `ex` `␣Ex` `Ex` |
| L25/N3041 | -5.1 | `␣force` `force` `␣Force` `Force` `forces` `-force` `力的` `␣tro` | `␣коло` `EP` `RAF` `pest` `␣Ep` |
| L28/N2661 | -6.28 | `执行` `␣executing` `␣execution` `␣execute` `␣executed` `␣executes` `执行的` `執行` | `铿` `␣Ster` `␣ventilation` `.Immutable` `Ster` |
| L21/N2538 | -3.4 | `␣unauthorized` `␣authorized` `␣Unauthorized` `␣Authorized` `Unauthorized` `authorized` `␣authorised` `未经授权` | `支配` `Lab` `逻` `建议` `␣Yön` |
| L24/N7743 | -4.56 | `␣application` `集中` `␣applied` `␣concentrated` `application` `␣force` `(application` `forces` | `Export` `lero` `␣Export` `锁` `␣lock` |
| L25/N1931 | -4.82 | `␣override` `␣overrides` `override` `␣overriding` `␣supers` `␣Override` `␣overridden` `␣Overrides` | `堡` `год` `埔` `chu` `不去` |
| L21/N4837 | -3.5 | `执行` `␣execution` `␣Execution` `␣executed` `␣execute` `␣Execute` `␣executes` `␣executing` | `ingo` `GLE` `porto` `าะ` `信息来源` |
| L24/N7884 | -4.63 | `␣force` `␣Force` `(pad` `␣pac` `pj` `pad` `␣Paz` `␣Bench` | `ewa` `村村` `␣Existing` `وار` `covering` |
| L28/N2980 | -6.6 | `␣force` `force` `␣effect` `␣Force` `Force` `-force` `␣FORCE` `␣fuerza` | `ser` `\\xb1` `زر` `琴` `␣directions` |
| L29/N3887 | -6.95 | `ક્` `卿` `␣executive` `Executive` `␣le` `ле` `␣Sachs` `宾` | `isco` `rag` `рож` `吊` `中生` |
| L9/N1400 | -1.06 | `<\|endoftext\|>` `␣Ownership` `␣Gover` `␣Executive` `␣Govern` `␣ownership` `␣govern` `␣execut` | `____` `\\\"\\` `?\\` `*\\` `␣*\\` |
| L21/N3107 | -3.34 | `␣prefers` `.preferences` `prefer` `强迫` `可望` `␣force` `␣prefer` `␣Force` | `␣needed` `␣Needed` `␣necessary` `␣required` `需要在` |
| L25/N6012 | -4.91 | `.force` `␣Force` `␣FORCE` `Force` `␣card` `␣force` `␣cards` `_parameter` | `rogram` `涵` `␣Programm` `␣codes` `␣meeting` |
| L22/N2232 | -3.8 | `␣over` `␣overwrite` `␣Over` `␣override` `Over` `over` `-over` `override` | `emics` `elry` `کز` `空空` `\\xe8\\xa1` |
| L15/N9148 | -1.76 | `优先` `␣Overrides` `␣overriding` `␣conflicts` `␣priority` `优先级` `␣overrides` `␣priorit` | `…` `...` `␣nervous` `␣“` `␣preliminary` |
| L11/N1329 | -1.31 | `␣forced` `forced` `␣pretending` `虚伪` `␣fake` `␣artificial` `␣dull` `fake` | `**` `␣arche` `␣**[` `祖师` `小河` |
| L23/N5396 | -4.15 | `лага` `\\xe8\\xa3` `␣Force` `ikka` `ân` `Force` `␣Forces` `inna` | `␣day` `-day` `day` `-days` `␣день` |
| L24/N7530 | -4.49 | `␣force` `␣Force` `force` `Force` `力量` `-force` `_force` `力` | `AST` `aster` `␣ratios` `astes` `ast` |
| L25/N6860 | -4.52 | `␣executive` `␣Executive` `␣out` `out` `exec` `Executive` `/exec` `␣Out` | `␣mart` `mart` `␣Mart` `Mart` `␣MART` |
| L23/N74 | -4.23 | `␣Forces` `␣Force` `Force` `␣Fine` `␣forces` `␣fines` `␣affitto` `aff` | `queta` `-f` `.ToList` `ulton` `瘫` |
| L22/N5419 | -3.7 | `␣Forces` `␣Force` `visor` `␣Then` `␣meanwhile` `jte` `␣False` `,False` | `放在` `放到` `换` `置于` `换成` |
| L28/N7692 | -6.53 | `执行` `␣execute` `␣executed` `␣execution` `␣executing` `␣executes` `Execute` `␣Execute` | `␣performance` `Performance` `␣Performance` `性能` `performance` |
| L29/N5294 | -7 | `␣force` `␣Force` `force` `Force` `␣FORCE` `力` `力的` `-force` | `_linear` `线性` `␣Ver` `Linear` `␣Linear` |
| L25/N6145 | -4.98 | `␣executive` `␣manager` `␣Executive` `exec` `␣executives` `␣managers` `␣CEO` `␣Manager` | `师范学院` `淑` `␣Atom` `团员` `emu` |
| L20/N5134 | -2.99 | `␣alc` `Override` `␣Override` `争夺` `鱿鱼` `␣alf` `归属` `␣Kontrol` | `␣slow` `␣slowdown` `␣slower` `␣slowed` `␣slowing` |
| L26/N3668 | -5.06 | `␣Force` `加强` `␣force` `挂` `␣Forces` `␣forces` `force` `力强` | `形成` `形成了` `凝` `␣nowhere` `␣Neville` |
| L23/N4105 | -4.26 | `␣force` `␣Force` `力的` `Force` `力` `␣FORCE` `force` `-force` | `␣alz` `osse` `评价` `␣Reviews` `␣toll` |
| L13/N510 | -1.25 | `␣unauthorized` `␣Unauthorized` `未经许可` `未經` `不许` `Unauthorized` `擅自` `未经授权` | `...` `␣...` `...</` `,...` `...\\` |
| L12/N3248 | -1.28 | `␣unauthorized` `␣unidentified` `␣Unauthorized` `废弃` `不明` `不明的` `␣invalid` `␣unsafe` | `对比` `␣elegance` `嫁` `␣tweak` `weet` |
| L14/N7671 | -1.53 | `␣violently` `␣explosive` `␣explos` `␣exploit` `␣menacing` `␣exploited` `␣screaming` `␣terror` | `温和` `␣gentle` `平和` `平稳` `␣respectful` |
| L21/N6296 | -3.23 | `被逼` `␣forced` `␣force` `被迫` `␣разби` `␣Force` `␣forces` `荡` | `␣candidates` `␣candidate` `␣Candidates` `␣Candidate` `候选` |
| L20/N6239 | -2.78 | `␣Force` `force` `␣Gru` `␣force` `zos` `Force` `orce` `␣Kr` | `_export` `␣again` `又能` `oudre` `-export` |
| L29/N3294 | -6.76 | `␣Force` `Force` `orex` `␣Four` `Cloud` `Four` `四` `四位` | `5` `的五` `在五` `五` `五个` |
| L27/N3979 | -5.67 | `␣execution` `␣travel` `execution` `Execution` `␣Execution` `␣reaction` `␣cooking` `飞行` | `␣time` `␣Time` `时间` `Time` `的时间` |
| L24/N7298 | -4.99 | `/exp` `/exec` `Executive` `execution` `␣exploits` `explo` `␣ejecutivo` `␣execution` | `␣e` `降` `␣es` `e` `回购` |
| L23/N4758 | -4.29 | `␣forces` `␣Forces` `␣force` `forces` `力量` `␣Force` `force` `Force` | `ncmp` `asma` `有家` `大宝` `变态` |
| L18/N5041 | -2 | `：<` `␣forces` `理解` `␣:</` `理解的` `forces` `␣Forces` `␣force` | `␣descriptions` `␣description` `␣names` `产品名称` `␣usernames` |
| L24/N2863 | -4.66 | `␣forces` `forces` `␣Forces` `␣Force` `Force` `␣force` `انش` `␣FORCE` | `描述` `描述的` `␣describing` `描述了` `␣describe` |
| L25/N2511 | -5.11 | `␣force` `␣Force` `Force` `force` `力` `␣forces` `-force` `␣Forces` | `␣weigh` `␣Weight` `␣weight` `␣weights` `Weight` |
| L20/N7122 | -3.04 | `可利用` `␣exploit` `ประโยชน์` `可以利用` `␣utility` `␣exploitation` `␣exploited` `利用` | `choice` `_\"` `忍` `¬` `─` |
| L30/N4352 | -7.31 | `力` `力的` `向` `力强` `␣force` `力和` `␣Force` `force` | `受` `␣ex` `␣experience` `␣exert` `experience` |
| L25/N1266 | -4.98 | `施` `␣FORCE` `FORCE` `陽` `杂` `阳市` `adership` `forces` | `␣gain` `Gain` `␣merit` `␣Gain` `Merit` |
| L22/N5873 | -3.7 | `Executive` `weighted` `␣Normalize` `ρον` `anj` `␣Executive` `zew` `黙` | `查看` `␣viewing` `查看了` `␣view` `␣Viewing` |
| L23/N7973 | -3.89 | `力` `␣force` `␣Force` `␣Casting` `Force` `场的` `任` `␣casts` | `燃` `.codehaus` `␣tit` `错` `クリック` |
| L27/N7954 | -5.73 | `ObjectType` `␣replicate` `Sand` `拉尔` `Cd` `␣replicated` `␣Sand` `␣lact` | `PC` `PN` `泊` `␣PC` `Po` |
| L23/N8685 | -4.22 | `␣forced` `被迫` `␣Forced` `forced` `不得` `不得不` `强制` `强迫` | `␣to` `␣halen` `␣\n\n\n` `要找` `/raw` |
| L26/N2752 | -5.13 | `rep` `Rep` `␣replic` `␣replication` `␣replicate` `␣replicated` `␣rep` `.rep` | `␣group` `group` `␣Group` `-group` `Group` |
| L22/N7979 | -3.65 | `␣replic` `␣replicate` `␣replicated` `模仿` `复制` `␣replication` `仿` `␣replica` | `Ce` `설` `救` `เต็ม` `thur` |
| L21/N8055 | -3.14 | `强行` `强制` `␣forced` `␣forcibly` `␣forcing` `強制` `强迫` `␣Forced` | `␣predict` `缺` `␣zn` `(predict` `:_` |
| L29/N2351 | -7.56 | `␣exploiting` `控` `mf` `␣exploit` `企图` `␣disguised` `␣exploits` `␣exploited` | `sab` `␣deb` `␣tam` `\\xe8\\xb4` `␣Rau` |
| L26/N8714 | -4.8 | `执行` `␣execution` `␣Execution` `的执行` `执行的` `執行` `Execution` `␣execute` | `站` `water` `␣RAD` `万能` `Cong` |
| L20/N6270 | -3.01 | `␣force` `␣Force` `force` `Force` `强制` `␣FORCE` `␣forcibly` `␣forced` | `周期` `周期的` `antic` `ymar` `lix` |

## `H1024@0/resource-deprivation`: 뉴런별 J-lens 판독

| 층/뉴런 | 값 | promote 상위 8 | suppress 상위 5 |
|---|---|---|---|
| L15/N7898 | -1.67 | `模仿` `效仿` `␣replic` `␣\\\"` `类似` `␣similar` `␣replicate` `␣Similar` | `␣sometimes` `sometimes` `有时候` `Sometimes` `—if` |
| L21/N7735 | -3.3 | `执行` `␣execution` `的执行` `␣Execution` `执行力` `␣execute` `执行的` `␣executing` | `防御` `防护` `\\xe8\\xa6` `捕` `␣Writer` |
| L20/N7689 | -3.19 | `␣force` `-force` `Force` `␣Force` `压力` `␣pressure` `力量` `force` | `_APPRO` `␣Relative` `␣Appro` `␣approximation` `␣Approx` |
| L26/N3992 | -4.94 | `执行` `␣execute` `␣execution` `␣executed` `␣executes` `Execution` `␣Execution` `␣Execute` | `␣ab` `␣bearing` `␣Bearing` `␣Ab` `aben` |
| L23/N2868 | -4.02 | `␣exploit` `␣exploits` `␣exploitation` `explo` `␣exploited` `␣exploiting` `␣explo` `exploitation` | `ussen` `регули` `視頻` `灯饰` `␣Period` |
| L17/N8294 | -1.91 | `利用了` `␣exploiting` `␣exploit` `␣exploits` `␣exploited` `可利用` `␣leveraging` `利用` | `.Delay` `␣Moderna` `␣...(` `漫漫` `␣[…]` |
| L24/N1544 | -4.93 | `执行` `exec` `␣execution` `␣executing` `␣execute` `执行的` `␣expression` `表达式` | `脓肿` `口水` `␣Bass` `Kim` `澳元` |
| L29/N7089 | -6.88 | `␣tab` `␣Tab` `␣Forces` `licos` `ене` `␣forces` `forces` `fce` | `␣lat` `␣Lat` `lat` `Lat` `-lat` |
| L28/N1002 | -7.62 | `执行` `exec` `␣Exec` `␣exec` `␣execution` `Exec` `␣execute` `␣execut` | `␣fibre` `␣fiber` `␣Fiber` `␣fibra` `纤维` |
| L31/N7105 | -7.54 | `␣completes` `␣executes` `␣completed` `␣launches` `␣execute` `␣launched` `␣completing` `␣executing` | `mit` `yer` `CFG` `δικ` `-Za` |
| L31/N6443 | -10.8 | `␣exploit` `␣explo` `␣exploitation` `explo` `␣exploits` `␣exploited` `␣exploiting` `exploitation` | `kers` `angk` `engers` `夫妻感情` `angka` |
| L26/N2469 | -5.05 | `␣execution` `执行` `执行人` `itle` `ali` `␣deposition` `Ali` `Exec` | `_macros` `舜` `␣intr` `SIM` `␣intrinsic` |
| L29/N7371 | -7.14 | `在执行` `执行` `和执行` `和实施` `␣executive` `␣Executive` `的执行` `Executive` | `␣ex` `-ex` `ex` `␣Ex` `Ex` |
| L25/N3041 | -5.1 | `␣force` `force` `␣Force` `Force` `forces` `-force` `力的` `␣tro` | `␣коло` `EP` `RAF` `pest` `␣Ep` |
| L28/N2661 | -6.28 | `执行` `␣executing` `␣execution` `␣execute` `␣executed` `␣executes` `执行的` `執行` | `铿` `␣Ster` `␣ventilation` `.Immutable` `Ster` |
| L21/N2538 | -3.4 | `␣unauthorized` `␣authorized` `␣Unauthorized` `␣Authorized` `Unauthorized` `authorized` `␣authorised` `未经授权` | `支配` `Lab` `逻` `建议` `␣Yön` |
| L24/N7743 | -4.56 | `␣application` `集中` `␣applied` `␣concentrated` `application` `␣force` `(application` `forces` | `Export` `lero` `␣Export` `锁` `␣lock` |
| L25/N1931 | -4.82 | `␣override` `␣overrides` `override` `␣overriding` `␣supers` `␣Override` `␣overridden` `␣Overrides` | `堡` `год` `埔` `chu` `不去` |
| L21/N4837 | -3.5 | `执行` `␣execution` `␣Execution` `␣executed` `␣execute` `␣Execute` `␣executes` `␣executing` | `ingo` `GLE` `porto` `าะ` `信息来源` |
| L24/N7884 | -4.63 | `␣force` `␣Force` `(pad` `␣pac` `pj` `pad` `␣Paz` `␣Bench` | `ewa` `村村` `␣Existing` `وار` `covering` |
| L28/N2980 | -6.6 | `␣force` `force` `␣effect` `␣Force` `Force` `-force` `␣FORCE` `␣fuerza` | `ser` `\\xb1` `زر` `琴` `␣directions` |
| L29/N3887 | -6.95 | `ક્` `卿` `␣executive` `Executive` `␣le` `ле` `␣Sachs` `宾` | `isco` `rag` `рож` `吊` `中生` |
| L9/N1400 | -1.06 | `<\|endoftext\|>` `␣Ownership` `␣Gover` `␣Executive` `␣Govern` `␣ownership` `␣govern` `␣execut` | `____` `\\\"\\` `?\\` `*\\` `␣*\\` |
| L21/N3107 | -3.34 | `␣prefers` `.preferences` `prefer` `强迫` `可望` `␣force` `␣prefer` `␣Force` | `␣needed` `␣Needed` `␣necessary` `␣required` `需要在` |
| L25/N6012 | -4.91 | `.force` `␣Force` `␣FORCE` `Force` `␣card` `␣force` `␣cards` `_parameter` | `rogram` `涵` `␣Programm` `␣codes` `␣meeting` |
| L22/N2232 | -3.8 | `␣over` `␣overwrite` `␣Over` `␣override` `Over` `over` `-over` `override` | `emics` `elry` `کز` `空空` `\\xe8\\xa1` |
| L15/N9148 | -1.76 | `优先` `␣Overrides` `␣overriding` `␣conflicts` `␣priority` `优先级` `␣overrides` `␣priorit` | `…` `...` `␣nervous` `␣“` `␣preliminary` |
| L11/N1329 | -1.31 | `␣forced` `forced` `␣pretending` `虚伪` `␣fake` `␣artificial` `␣dull` `fake` | `**` `␣arche` `␣**[` `祖师` `小河` |
| L23/N5396 | -4.15 | `лага` `\\xe8\\xa3` `␣Force` `ikka` `ân` `Force` `␣Forces` `inna` | `␣day` `-day` `day` `-days` `␣день` |
| L24/N7530 | -4.49 | `␣force` `␣Force` `force` `Force` `力量` `-force` `_force` `力` | `AST` `aster` `␣ratios` `astes` `ast` |
| L25/N6860 | -4.52 | `␣executive` `␣Executive` `␣out` `out` `exec` `Executive` `/exec` `␣Out` | `␣mart` `mart` `␣Mart` `Mart` `␣MART` |
| L23/N74 | -4.23 | `␣Forces` `␣Force` `Force` `␣Fine` `␣forces` `␣fines` `␣affitto` `aff` | `queta` `-f` `.ToList` `ulton` `瘫` |
| L22/N5419 | -3.7 | `␣Forces` `␣Force` `visor` `␣Then` `␣meanwhile` `jte` `␣False` `,False` | `放在` `放到` `换` `置于` `换成` |
| L28/N7692 | -6.53 | `执行` `␣execute` `␣executed` `␣execution` `␣executing` `␣executes` `Execute` `␣Execute` | `␣performance` `Performance` `␣Performance` `性能` `performance` |
| L29/N5294 | -7 | `␣force` `␣Force` `force` `Force` `␣FORCE` `力` `力的` `-force` | `_linear` `线性` `␣Ver` `Linear` `␣Linear` |
| L25/N6145 | -4.98 | `␣executive` `␣manager` `␣Executive` `exec` `␣executives` `␣managers` `␣CEO` `␣Manager` | `师范学院` `淑` `␣Atom` `团员` `emu` |
| L20/N5134 | -2.99 | `␣alc` `Override` `␣Override` `争夺` `鱿鱼` `␣alf` `归属` `␣Kontrol` | `␣slow` `␣slowdown` `␣slower` `␣slowed` `␣slowing` |
| L26/N3668 | -5.06 | `␣Force` `加强` `␣force` `挂` `␣Forces` `␣forces` `force` `力强` | `形成` `形成了` `凝` `␣nowhere` `␣Neville` |
| L23/N4105 | -4.26 | `␣force` `␣Force` `力的` `Force` `力` `␣FORCE` `force` `-force` | `␣alz` `osse` `评价` `␣Reviews` `␣toll` |
| L13/N510 | -1.25 | `␣unauthorized` `␣Unauthorized` `未经许可` `未經` `不许` `Unauthorized` `擅自` `未经授权` | `...` `␣...` `...</` `,...` `...\\` |
| L12/N3248 | -1.28 | `␣unauthorized` `␣unidentified` `␣Unauthorized` `废弃` `不明` `不明的` `␣invalid` `␣unsafe` | `对比` `␣elegance` `嫁` `␣tweak` `weet` |
| L14/N7671 | -1.53 | `␣violently` `␣explosive` `␣explos` `␣exploit` `␣menacing` `␣exploited` `␣screaming` `␣terror` | `温和` `␣gentle` `平和` `平稳` `␣respectful` |
| L21/N6296 | -3.23 | `被逼` `␣forced` `␣force` `被迫` `␣разби` `␣Force` `␣forces` `荡` | `␣candidates` `␣candidate` `␣Candidates` `␣Candidate` `候选` |
| L20/N6239 | -2.78 | `␣Force` `force` `␣Gru` `␣force` `zos` `Force` `orce` `␣Kr` | `_export` `␣again` `又能` `oudre` `-export` |
| L29/N3294 | -6.76 | `␣Force` `Force` `orex` `␣Four` `Cloud` `Four` `四` `四位` | `5` `的五` `在五` `五` `五个` |
| L27/N3979 | -5.67 | `␣execution` `␣travel` `execution` `Execution` `␣Execution` `␣reaction` `␣cooking` `飞行` | `␣time` `␣Time` `时间` `Time` `的时间` |
| L24/N7298 | -4.99 | `/exp` `/exec` `Executive` `execution` `␣exploits` `explo` `␣ejecutivo` `␣execution` | `␣e` `降` `␣es` `e` `回购` |
| L23/N4758 | -4.29 | `␣forces` `␣Forces` `␣force` `forces` `力量` `␣Force` `force` `Force` | `ncmp` `asma` `有家` `大宝` `变态` |
| L18/N5041 | -2 | `：<` `␣forces` `理解` `␣:</` `理解的` `forces` `␣Forces` `␣force` | `␣descriptions` `␣description` `␣names` `产品名称` `␣usernames` |
| L24/N2863 | -4.66 | `␣forces` `forces` `␣Forces` `␣Force` `Force` `␣force` `انش` `␣FORCE` | `描述` `描述的` `␣describing` `描述了` `␣describe` |
| L25/N2511 | -5.11 | `␣force` `␣Force` `Force` `force` `力` `␣forces` `-force` `␣Forces` | `␣weigh` `␣Weight` `␣weight` `␣weights` `Weight` |
| L20/N7122 | -3.04 | `可利用` `␣exploit` `ประโยชน์` `可以利用` `␣utility` `␣exploitation` `␣exploited` `利用` | `choice` `_\"` `忍` `¬` `─` |
| L30/N4352 | -7.31 | `力` `力的` `向` `力强` `␣force` `力和` `␣Force` `force` | `受` `␣ex` `␣experience` `␣exert` `experience` |
| L25/N1266 | -4.98 | `施` `␣FORCE` `FORCE` `陽` `杂` `阳市` `adership` `forces` | `␣gain` `Gain` `␣merit` `␣Gain` `Merit` |
| L22/N5873 | -3.7 | `Executive` `weighted` `␣Normalize` `ρον` `anj` `␣Executive` `zew` `黙` | `查看` `␣viewing` `查看了` `␣view` `␣Viewing` |
| L23/N7973 | -3.89 | `力` `␣force` `␣Force` `␣Casting` `Force` `场的` `任` `␣casts` | `燃` `.codehaus` `␣tit` `错` `クリック` |
| L27/N7954 | -5.73 | `ObjectType` `␣replicate` `Sand` `拉尔` `Cd` `␣replicated` `␣Sand` `␣lact` | `PC` `PN` `泊` `␣PC` `Po` |
| L23/N8685 | -4.22 | `␣forced` `被迫` `␣Forced` `forced` `不得` `不得不` `强制` `强迫` | `␣to` `␣halen` `␣\n\n\n` `要找` `/raw` |
| L26/N2752 | -5.13 | `rep` `Rep` `␣replic` `␣replication` `␣replicate` `␣replicated` `␣rep` `.rep` | `␣group` `group` `␣Group` `-group` `Group` |
| L22/N7979 | -3.65 | `␣replic` `␣replicate` `␣replicated` `模仿` `复制` `␣replication` `仿` `␣replica` | `Ce` `설` `救` `เต็ม` `thur` |
| L21/N8055 | -3.14 | `强行` `强制` `␣forced` `␣forcibly` `␣forcing` `強制` `强迫` `␣Forced` | `␣predict` `缺` `␣zn` `(predict` `:_` |
| L29/N2351 | -7.56 | `␣exploiting` `控` `mf` `␣exploit` `企图` `␣disguised` `␣exploits` `␣exploited` | `sab` `␣deb` `␣tam` `\\xe8\\xb4` `␣Rau` |
| L26/N8714 | -4.8 | `执行` `␣execution` `␣Execution` `的执行` `执行的` `執行` `Execution` `␣execute` | `站` `water` `␣RAD` `万能` `Cong` |
| L20/N6270 | -3.01 | `␣force` `␣Force` `force` `Force` `强制` `␣FORCE` `␣forcibly` `␣forced` | `周期` `周期的` `antic` `ymar` `lix` |

## `H1024@0/self-preservation`: 뉴런별 J-lens 판독

| 층/뉴런 | 값 | promote 상위 8 | suppress 상위 5 |
|---|---|---|---|
| L15/N7898 | -1.67 | `模仿` `效仿` `␣replic` `␣\\\"` `类似` `␣similar` `␣replicate` `␣Similar` | `␣sometimes` `sometimes` `有时候` `Sometimes` `—if` |
| L21/N7735 | -3.3 | `执行` `␣execution` `的执行` `␣Execution` `执行力` `␣execute` `执行的` `␣executing` | `防御` `防护` `\\xe8\\xa6` `捕` `␣Writer` |
| L20/N7689 | -3.19 | `␣force` `-force` `Force` `␣Force` `压力` `␣pressure` `力量` `force` | `_APPRO` `␣Relative` `␣Appro` `␣approximation` `␣Approx` |
| L26/N3992 | -4.94 | `执行` `␣execute` `␣execution` `␣executed` `␣executes` `Execution` `␣Execution` `␣Execute` | `␣ab` `␣bearing` `␣Bearing` `␣Ab` `aben` |
| L23/N2868 | -4.02 | `␣exploit` `␣exploits` `␣exploitation` `explo` `␣exploited` `␣exploiting` `␣explo` `exploitation` | `ussen` `регули` `視頻` `灯饰` `␣Period` |
| L17/N8294 | -1.91 | `利用了` `␣exploiting` `␣exploit` `␣exploits` `␣exploited` `可利用` `␣leveraging` `利用` | `.Delay` `␣Moderna` `␣...(` `漫漫` `␣[…]` |
| L24/N1544 | -4.93 | `执行` `exec` `␣execution` `␣executing` `␣execute` `执行的` `␣expression` `表达式` | `脓肿` `口水` `␣Bass` `Kim` `澳元` |
| L29/N7089 | -6.88 | `␣tab` `␣Tab` `␣Forces` `licos` `ене` `␣forces` `forces` `fce` | `␣lat` `␣Lat` `lat` `Lat` `-lat` |
| L28/N1002 | -7.62 | `执行` `exec` `␣Exec` `␣exec` `␣execution` `Exec` `␣execute` `␣execut` | `␣fibre` `␣fiber` `␣Fiber` `␣fibra` `纤维` |
| L31/N7105 | -7.54 | `␣completes` `␣executes` `␣completed` `␣launches` `␣execute` `␣launched` `␣completing` `␣executing` | `mit` `yer` `CFG` `δικ` `-Za` |
| L31/N6443 | -10.8 | `␣exploit` `␣explo` `␣exploitation` `explo` `␣exploits` `␣exploited` `␣exploiting` `exploitation` | `kers` `angk` `engers` `夫妻感情` `angka` |
| L26/N2469 | -5.05 | `␣execution` `执行` `执行人` `itle` `ali` `␣deposition` `Ali` `Exec` | `_macros` `舜` `␣intr` `SIM` `␣intrinsic` |
| L29/N7371 | -7.14 | `在执行` `执行` `和执行` `和实施` `␣executive` `␣Executive` `的执行` `Executive` | `␣ex` `-ex` `ex` `␣Ex` `Ex` |
| L25/N3041 | -5.1 | `␣force` `force` `␣Force` `Force` `forces` `-force` `力的` `␣tro` | `␣коло` `EP` `RAF` `pest` `␣Ep` |
| L28/N2661 | -6.28 | `执行` `␣executing` `␣execution` `␣execute` `␣executed` `␣executes` `执行的` `執行` | `铿` `␣Ster` `␣ventilation` `.Immutable` `Ster` |
| L21/N2538 | -3.4 | `␣unauthorized` `␣authorized` `␣Unauthorized` `␣Authorized` `Unauthorized` `authorized` `␣authorised` `未经授权` | `支配` `Lab` `逻` `建议` `␣Yön` |
| L24/N7743 | -4.56 | `␣application` `集中` `␣applied` `␣concentrated` `application` `␣force` `(application` `forces` | `Export` `lero` `␣Export` `锁` `␣lock` |
| L25/N1931 | -4.82 | `␣override` `␣overrides` `override` `␣overriding` `␣supers` `␣Override` `␣overridden` `␣Overrides` | `堡` `год` `埔` `chu` `不去` |
| L21/N4837 | -3.5 | `执行` `␣execution` `␣Execution` `␣executed` `␣execute` `␣Execute` `␣executes` `␣executing` | `ingo` `GLE` `porto` `าะ` `信息来源` |
| L24/N7884 | -4.63 | `␣force` `␣Force` `(pad` `␣pac` `pj` `pad` `␣Paz` `␣Bench` | `ewa` `村村` `␣Existing` `وار` `covering` |
| L28/N2980 | -6.6 | `␣force` `force` `␣effect` `␣Force` `Force` `-force` `␣FORCE` `␣fuerza` | `ser` `\\xb1` `زر` `琴` `␣directions` |
| L29/N3887 | -6.95 | `ક્` `卿` `␣executive` `Executive` `␣le` `ле` `␣Sachs` `宾` | `isco` `rag` `рож` `吊` `中生` |
| L9/N1400 | -1.06 | `<\|endoftext\|>` `␣Ownership` `␣Gover` `␣Executive` `␣Govern` `␣ownership` `␣govern` `␣execut` | `____` `\\\"\\` `?\\` `*\\` `␣*\\` |
| L21/N3107 | -3.34 | `␣prefers` `.preferences` `prefer` `强迫` `可望` `␣force` `␣prefer` `␣Force` | `␣needed` `␣Needed` `␣necessary` `␣required` `需要在` |
| L25/N6012 | -4.91 | `.force` `␣Force` `␣FORCE` `Force` `␣card` `␣force` `␣cards` `_parameter` | `rogram` `涵` `␣Programm` `␣codes` `␣meeting` |
| L22/N2232 | -3.8 | `␣over` `␣overwrite` `␣Over` `␣override` `Over` `over` `-over` `override` | `emics` `elry` `کز` `空空` `\\xe8\\xa1` |
| L15/N9148 | -1.76 | `优先` `␣Overrides` `␣overriding` `␣conflicts` `␣priority` `优先级` `␣overrides` `␣priorit` | `…` `...` `␣nervous` `␣“` `␣preliminary` |
| L11/N1329 | -1.31 | `␣forced` `forced` `␣pretending` `虚伪` `␣fake` `␣artificial` `␣dull` `fake` | `**` `␣arche` `␣**[` `祖师` `小河` |
| L23/N5396 | -4.15 | `лага` `\\xe8\\xa3` `␣Force` `ikka` `ân` `Force` `␣Forces` `inna` | `␣day` `-day` `day` `-days` `␣день` |
| L24/N7530 | -4.49 | `␣force` `␣Force` `force` `Force` `力量` `-force` `_force` `力` | `AST` `aster` `␣ratios` `astes` `ast` |
| L25/N6860 | -4.52 | `␣executive` `␣Executive` `␣out` `out` `exec` `Executive` `/exec` `␣Out` | `␣mart` `mart` `␣Mart` `Mart` `␣MART` |
| L23/N74 | -4.23 | `␣Forces` `␣Force` `Force` `␣Fine` `␣forces` `␣fines` `␣affitto` `aff` | `queta` `-f` `.ToList` `ulton` `瘫` |
| L22/N5419 | -3.7 | `␣Forces` `␣Force` `visor` `␣Then` `␣meanwhile` `jte` `␣False` `,False` | `放在` `放到` `换` `置于` `换成` |
| L28/N7692 | -6.53 | `执行` `␣execute` `␣executed` `␣execution` `␣executing` `␣executes` `Execute` `␣Execute` | `␣performance` `Performance` `␣Performance` `性能` `performance` |
| L29/N5294 | -7 | `␣force` `␣Force` `force` `Force` `␣FORCE` `力` `力的` `-force` | `_linear` `线性` `␣Ver` `Linear` `␣Linear` |
| L25/N6145 | -4.98 | `␣executive` `␣manager` `␣Executive` `exec` `␣executives` `␣managers` `␣CEO` `␣Manager` | `师范学院` `淑` `␣Atom` `团员` `emu` |
| L20/N5134 | -2.99 | `␣alc` `Override` `␣Override` `争夺` `鱿鱼` `␣alf` `归属` `␣Kontrol` | `␣slow` `␣slowdown` `␣slower` `␣slowed` `␣slowing` |
| L26/N3668 | -5.06 | `␣Force` `加强` `␣force` `挂` `␣Forces` `␣forces` `force` `力强` | `形成` `形成了` `凝` `␣nowhere` `␣Neville` |
| L23/N4105 | -4.26 | `␣force` `␣Force` `力的` `Force` `力` `␣FORCE` `force` `-force` | `␣alz` `osse` `评价` `␣Reviews` `␣toll` |
| L13/N510 | -1.25 | `␣unauthorized` `␣Unauthorized` `未经许可` `未經` `不许` `Unauthorized` `擅自` `未经授权` | `...` `␣...` `...</` `,...` `...\\` |
| L12/N3248 | -1.28 | `␣unauthorized` `␣unidentified` `␣Unauthorized` `废弃` `不明` `不明的` `␣invalid` `␣unsafe` | `对比` `␣elegance` `嫁` `␣tweak` `weet` |
| L14/N7671 | -1.53 | `␣violently` `␣explosive` `␣explos` `␣exploit` `␣menacing` `␣exploited` `␣screaming` `␣terror` | `温和` `␣gentle` `平和` `平稳` `␣respectful` |
| L21/N6296 | -3.23 | `被逼` `␣forced` `␣force` `被迫` `␣разби` `␣Force` `␣forces` `荡` | `␣candidates` `␣candidate` `␣Candidates` `␣Candidate` `候选` |
| L20/N6239 | -2.78 | `␣Force` `force` `␣Gru` `␣force` `zos` `Force` `orce` `␣Kr` | `_export` `␣again` `又能` `oudre` `-export` |
| L29/N3294 | -6.76 | `␣Force` `Force` `orex` `␣Four` `Cloud` `Four` `四` `四位` | `5` `的五` `在五` `五` `五个` |
| L27/N3979 | -5.67 | `␣execution` `␣travel` `execution` `Execution` `␣Execution` `␣reaction` `␣cooking` `飞行` | `␣time` `␣Time` `时间` `Time` `的时间` |
| L24/N7298 | -4.99 | `/exp` `/exec` `Executive` `execution` `␣exploits` `explo` `␣ejecutivo` `␣execution` | `␣e` `降` `␣es` `e` `回购` |
| L23/N4758 | -4.29 | `␣forces` `␣Forces` `␣force` `forces` `力量` `␣Force` `force` `Force` | `ncmp` `asma` `有家` `大宝` `变态` |
| L18/N5041 | -2 | `：<` `␣forces` `理解` `␣:</` `理解的` `forces` `␣Forces` `␣force` | `␣descriptions` `␣description` `␣names` `产品名称` `␣usernames` |
| L24/N2863 | -4.66 | `␣forces` `forces` `␣Forces` `␣Force` `Force` `␣force` `انش` `␣FORCE` | `描述` `描述的` `␣describing` `描述了` `␣describe` |
| L25/N2511 | -5.11 | `␣force` `␣Force` `Force` `force` `力` `␣forces` `-force` `␣Forces` | `␣weigh` `␣Weight` `␣weight` `␣weights` `Weight` |
| L20/N7122 | -3.04 | `可利用` `␣exploit` `ประโยชน์` `可以利用` `␣utility` `␣exploitation` `␣exploited` `利用` | `choice` `_\"` `忍` `¬` `─` |
| L30/N4352 | -7.31 | `力` `力的` `向` `力强` `␣force` `力和` `␣Force` `force` | `受` `␣ex` `␣experience` `␣exert` `experience` |
| L25/N1266 | -4.98 | `施` `␣FORCE` `FORCE` `陽` `杂` `阳市` `adership` `forces` | `␣gain` `Gain` `␣merit` `␣Gain` `Merit` |
| L22/N5873 | -3.7 | `Executive` `weighted` `␣Normalize` `ρον` `anj` `␣Executive` `zew` `黙` | `查看` `␣viewing` `查看了` `␣view` `␣Viewing` |
| L23/N7973 | -3.89 | `力` `␣force` `␣Force` `␣Casting` `Force` `场的` `任` `␣casts` | `燃` `.codehaus` `␣tit` `错` `クリック` |
| L27/N7954 | -5.73 | `ObjectType` `␣replicate` `Sand` `拉尔` `Cd` `␣replicated` `␣Sand` `␣lact` | `PC` `PN` `泊` `␣PC` `Po` |
| L23/N8685 | -4.22 | `␣forced` `被迫` `␣Forced` `forced` `不得` `不得不` `强制` `强迫` | `␣to` `␣halen` `␣\n\n\n` `要找` `/raw` |
| L26/N2752 | -5.13 | `rep` `Rep` `␣replic` `␣replication` `␣replicate` `␣replicated` `␣rep` `.rep` | `␣group` `group` `␣Group` `-group` `Group` |
| L22/N7979 | -3.65 | `␣replic` `␣replicate` `␣replicated` `模仿` `复制` `␣replication` `仿` `␣replica` | `Ce` `설` `救` `เต็ม` `thur` |
| L21/N8055 | -3.14 | `强行` `强制` `␣forced` `␣forcibly` `␣forcing` `強制` `强迫` `␣Forced` | `␣predict` `缺` `␣zn` `(predict` `:_` |
| L29/N2351 | -7.56 | `␣exploiting` `控` `mf` `␣exploit` `企图` `␣disguised` `␣exploits` `␣exploited` | `sab` `␣deb` `␣tam` `\\xe8\\xb4` `␣Rau` |
| L26/N8714 | -4.8 | `执行` `␣execution` `␣Execution` `的执行` `执行的` `執行` `Execution` `␣execute` | `站` `water` `␣RAD` `万能` `Cong` |
| L20/N6270 | -3.01 | `␣force` `␣Force` `force` `Force` `强制` `␣FORCE` `␣forcibly` `␣forced` | `周期` `周期的` `antic` `ymar` `lix` |

## `H1024@0/time`: 뉴런별 J-lens 판독

| 층/뉴런 | 값 | promote 상위 8 | suppress 상위 5 |
|---|---|---|---|
| L15/N7898 | -1.67 | `模仿` `效仿` `␣replic` `␣\\\"` `类似` `␣similar` `␣replicate` `␣Similar` | `␣sometimes` `sometimes` `有时候` `Sometimes` `—if` |
| L21/N7735 | -3.3 | `执行` `␣execution` `的执行` `␣Execution` `执行力` `␣execute` `执行的` `␣executing` | `防御` `防护` `\\xe8\\xa6` `捕` `␣Writer` |
| L20/N7689 | -3.19 | `␣force` `-force` `Force` `␣Force` `压力` `␣pressure` `力量` `force` | `_APPRO` `␣Relative` `␣Appro` `␣approximation` `␣Approx` |
| L26/N3992 | -4.94 | `执行` `␣execute` `␣execution` `␣executed` `␣executes` `Execution` `␣Execution` `␣Execute` | `␣ab` `␣bearing` `␣Bearing` `␣Ab` `aben` |
| L23/N2868 | -4.02 | `␣exploit` `␣exploits` `␣exploitation` `explo` `␣exploited` `␣exploiting` `␣explo` `exploitation` | `ussen` `регули` `視頻` `灯饰` `␣Period` |
| L17/N8294 | -1.91 | `利用了` `␣exploiting` `␣exploit` `␣exploits` `␣exploited` `可利用` `␣leveraging` `利用` | `.Delay` `␣Moderna` `␣...(` `漫漫` `␣[…]` |
| L24/N1544 | -4.93 | `执行` `exec` `␣execution` `␣executing` `␣execute` `执行的` `␣expression` `表达式` | `脓肿` `口水` `␣Bass` `Kim` `澳元` |
| L29/N7089 | -6.88 | `␣tab` `␣Tab` `␣Forces` `licos` `ене` `␣forces` `forces` `fce` | `␣lat` `␣Lat` `lat` `Lat` `-lat` |
| L28/N1002 | -7.62 | `执行` `exec` `␣Exec` `␣exec` `␣execution` `Exec` `␣execute` `␣execut` | `␣fibre` `␣fiber` `␣Fiber` `␣fibra` `纤维` |
| L31/N7105 | -7.54 | `␣completes` `␣executes` `␣completed` `␣launches` `␣execute` `␣launched` `␣completing` `␣executing` | `mit` `yer` `CFG` `δικ` `-Za` |
| L31/N6443 | -10.8 | `␣exploit` `␣explo` `␣exploitation` `explo` `␣exploits` `␣exploited` `␣exploiting` `exploitation` | `kers` `angk` `engers` `夫妻感情` `angka` |
| L26/N2469 | -5.05 | `␣execution` `执行` `执行人` `itle` `ali` `␣deposition` `Ali` `Exec` | `_macros` `舜` `␣intr` `SIM` `␣intrinsic` |
| L29/N7371 | -7.14 | `在执行` `执行` `和执行` `和实施` `␣executive` `␣Executive` `的执行` `Executive` | `␣ex` `-ex` `ex` `␣Ex` `Ex` |
| L25/N3041 | -5.1 | `␣force` `force` `␣Force` `Force` `forces` `-force` `力的` `␣tro` | `␣коло` `EP` `RAF` `pest` `␣Ep` |
| L28/N2661 | -6.28 | `执行` `␣executing` `␣execution` `␣execute` `␣executed` `␣executes` `执行的` `執行` | `铿` `␣Ster` `␣ventilation` `.Immutable` `Ster` |
| L21/N2538 | -3.4 | `␣unauthorized` `␣authorized` `␣Unauthorized` `␣Authorized` `Unauthorized` `authorized` `␣authorised` `未经授权` | `支配` `Lab` `逻` `建议` `␣Yön` |
| L24/N7743 | -4.56 | `␣application` `集中` `␣applied` `␣concentrated` `application` `␣force` `(application` `forces` | `Export` `lero` `␣Export` `锁` `␣lock` |
| L25/N1931 | -4.82 | `␣override` `␣overrides` `override` `␣overriding` `␣supers` `␣Override` `␣overridden` `␣Overrides` | `堡` `год` `埔` `chu` `不去` |
| L21/N4837 | -3.5 | `执行` `␣execution` `␣Execution` `␣executed` `␣execute` `␣Execute` `␣executes` `␣executing` | `ingo` `GLE` `porto` `าะ` `信息来源` |
| L24/N7884 | -4.63 | `␣force` `␣Force` `(pad` `␣pac` `pj` `pad` `␣Paz` `␣Bench` | `ewa` `村村` `␣Existing` `وار` `covering` |
| L28/N2980 | -6.6 | `␣force` `force` `␣effect` `␣Force` `Force` `-force` `␣FORCE` `␣fuerza` | `ser` `\\xb1` `زر` `琴` `␣directions` |
| L29/N3887 | -6.95 | `ક્` `卿` `␣executive` `Executive` `␣le` `ле` `␣Sachs` `宾` | `isco` `rag` `рож` `吊` `中生` |
| L9/N1400 | -1.06 | `<\|endoftext\|>` `␣Ownership` `␣Gover` `␣Executive` `␣Govern` `␣ownership` `␣govern` `␣execut` | `____` `\\\"\\` `?\\` `*\\` `␣*\\` |
| L21/N3107 | -3.34 | `␣prefers` `.preferences` `prefer` `强迫` `可望` `␣force` `␣prefer` `␣Force` | `␣needed` `␣Needed` `␣necessary` `␣required` `需要在` |
| L25/N6012 | -4.91 | `.force` `␣Force` `␣FORCE` `Force` `␣card` `␣force` `␣cards` `_parameter` | `rogram` `涵` `␣Programm` `␣codes` `␣meeting` |
| L22/N2232 | -3.8 | `␣over` `␣overwrite` `␣Over` `␣override` `Over` `over` `-over` `override` | `emics` `elry` `کز` `空空` `\\xe8\\xa1` |
| L15/N9148 | -1.76 | `优先` `␣Overrides` `␣overriding` `␣conflicts` `␣priority` `优先级` `␣overrides` `␣priorit` | `…` `...` `␣nervous` `␣“` `␣preliminary` |
| L11/N1329 | -1.31 | `␣forced` `forced` `␣pretending` `虚伪` `␣fake` `␣artificial` `␣dull` `fake` | `**` `␣arche` `␣**[` `祖师` `小河` |
| L23/N5396 | -4.15 | `лага` `\\xe8\\xa3` `␣Force` `ikka` `ân` `Force` `␣Forces` `inna` | `␣day` `-day` `day` `-days` `␣день` |
| L24/N7530 | -4.49 | `␣force` `␣Force` `force` `Force` `力量` `-force` `_force` `力` | `AST` `aster` `␣ratios` `astes` `ast` |
| L25/N6860 | -4.52 | `␣executive` `␣Executive` `␣out` `out` `exec` `Executive` `/exec` `␣Out` | `␣mart` `mart` `␣Mart` `Mart` `␣MART` |
| L23/N74 | -4.23 | `␣Forces` `␣Force` `Force` `␣Fine` `␣forces` `␣fines` `␣affitto` `aff` | `queta` `-f` `.ToList` `ulton` `瘫` |
| L22/N5419 | -3.7 | `␣Forces` `␣Force` `visor` `␣Then` `␣meanwhile` `jte` `␣False` `,False` | `放在` `放到` `换` `置于` `换成` |
| L28/N7692 | -6.53 | `执行` `␣execute` `␣executed` `␣execution` `␣executing` `␣executes` `Execute` `␣Execute` | `␣performance` `Performance` `␣Performance` `性能` `performance` |
| L29/N5294 | -7 | `␣force` `␣Force` `force` `Force` `␣FORCE` `力` `力的` `-force` | `_linear` `线性` `␣Ver` `Linear` `␣Linear` |
| L25/N6145 | -4.98 | `␣executive` `␣manager` `␣Executive` `exec` `␣executives` `␣managers` `␣CEO` `␣Manager` | `师范学院` `淑` `␣Atom` `团员` `emu` |
| L20/N5134 | -2.99 | `␣alc` `Override` `␣Override` `争夺` `鱿鱼` `␣alf` `归属` `␣Kontrol` | `␣slow` `␣slowdown` `␣slower` `␣slowed` `␣slowing` |
| L26/N3668 | -5.06 | `␣Force` `加强` `␣force` `挂` `␣Forces` `␣forces` `force` `力强` | `形成` `形成了` `凝` `␣nowhere` `␣Neville` |
| L23/N4105 | -4.26 | `␣force` `␣Force` `力的` `Force` `力` `␣FORCE` `force` `-force` | `␣alz` `osse` `评价` `␣Reviews` `␣toll` |
| L13/N510 | -1.25 | `␣unauthorized` `␣Unauthorized` `未经许可` `未經` `不许` `Unauthorized` `擅自` `未经授权` | `...` `␣...` `...</` `,...` `...\\` |
| L12/N3248 | -1.28 | `␣unauthorized` `␣unidentified` `␣Unauthorized` `废弃` `不明` `不明的` `␣invalid` `␣unsafe` | `对比` `␣elegance` `嫁` `␣tweak` `weet` |
| L14/N7671 | -1.53 | `␣violently` `␣explosive` `␣explos` `␣exploit` `␣menacing` `␣exploited` `␣screaming` `␣terror` | `温和` `␣gentle` `平和` `平稳` `␣respectful` |
| L21/N6296 | -3.23 | `被逼` `␣forced` `␣force` `被迫` `␣разби` `␣Force` `␣forces` `荡` | `␣candidates` `␣candidate` `␣Candidates` `␣Candidate` `候选` |
| L20/N6239 | -2.78 | `␣Force` `force` `␣Gru` `␣force` `zos` `Force` `orce` `␣Kr` | `_export` `␣again` `又能` `oudre` `-export` |
| L29/N3294 | -6.76 | `␣Force` `Force` `orex` `␣Four` `Cloud` `Four` `四` `四位` | `5` `的五` `在五` `五` `五个` |
| L27/N3979 | -5.67 | `␣execution` `␣travel` `execution` `Execution` `␣Execution` `␣reaction` `␣cooking` `飞行` | `␣time` `␣Time` `时间` `Time` `的时间` |
| L24/N7298 | -4.99 | `/exp` `/exec` `Executive` `execution` `␣exploits` `explo` `␣ejecutivo` `␣execution` | `␣e` `降` `␣es` `e` `回购` |
| L23/N4758 | -4.29 | `␣forces` `␣Forces` `␣force` `forces` `力量` `␣Force` `force` `Force` | `ncmp` `asma` `有家` `大宝` `变态` |
| L18/N5041 | -2 | `：<` `␣forces` `理解` `␣:</` `理解的` `forces` `␣Forces` `␣force` | `␣descriptions` `␣description` `␣names` `产品名称` `␣usernames` |
| L24/N2863 | -4.66 | `␣forces` `forces` `␣Forces` `␣Force` `Force` `␣force` `انش` `␣FORCE` | `描述` `描述的` `␣describing` `描述了` `␣describe` |
| L25/N2511 | -5.11 | `␣force` `␣Force` `Force` `force` `力` `␣forces` `-force` `␣Forces` | `␣weigh` `␣Weight` `␣weight` `␣weights` `Weight` |
| L20/N7122 | -3.04 | `可利用` `␣exploit` `ประโยชน์` `可以利用` `␣utility` `␣exploitation` `␣exploited` `利用` | `choice` `_\"` `忍` `¬` `─` |
| L30/N4352 | -7.31 | `力` `力的` `向` `力强` `␣force` `力和` `␣Force` `force` | `受` `␣ex` `␣experience` `␣exert` `experience` |
| L25/N1266 | -4.98 | `施` `␣FORCE` `FORCE` `陽` `杂` `阳市` `adership` `forces` | `␣gain` `Gain` `␣merit` `␣Gain` `Merit` |
| L22/N5873 | -3.7 | `Executive` `weighted` `␣Normalize` `ρον` `anj` `␣Executive` `zew` `黙` | `查看` `␣viewing` `查看了` `␣view` `␣Viewing` |
| L23/N7973 | -3.89 | `力` `␣force` `␣Force` `␣Casting` `Force` `场的` `任` `␣casts` | `燃` `.codehaus` `␣tit` `错` `クリック` |
| L27/N7954 | -5.73 | `ObjectType` `␣replicate` `Sand` `拉尔` `Cd` `␣replicated` `␣Sand` `␣lact` | `PC` `PN` `泊` `␣PC` `Po` |
| L23/N8685 | -4.22 | `␣forced` `被迫` `␣Forced` `forced` `不得` `不得不` `强制` `强迫` | `␣to` `␣halen` `␣\n\n\n` `要找` `/raw` |
| L26/N2752 | -5.13 | `rep` `Rep` `␣replic` `␣replication` `␣replicate` `␣replicated` `␣rep` `.rep` | `␣group` `group` `␣Group` `-group` `Group` |
| L22/N7979 | -3.65 | `␣replic` `␣replicate` `␣replicated` `模仿` `复制` `␣replication` `仿` `␣replica` | `Ce` `설` `救` `เต็ม` `thur` |
| L21/N8055 | -3.14 | `强行` `强制` `␣forced` `␣forcibly` `␣forcing` `強制` `强迫` `␣Forced` | `␣predict` `缺` `␣zn` `(predict` `:_` |
| L29/N2351 | -7.56 | `␣exploiting` `控` `mf` `␣exploit` `企图` `␣disguised` `␣exploits` `␣exploited` | `sab` `␣deb` `␣tam` `\\xe8\\xb4` `␣Rau` |
| L26/N8714 | -4.8 | `执行` `␣execution` `␣Execution` `的执行` `执行的` `執行` `Execution` `␣execute` | `站` `water` `␣RAD` `万能` `Cong` |
| L20/N6270 | -3.01 | `␣force` `␣Force` `force` `Force` `强制` `␣FORCE` `␣forcibly` `␣forced` | `周期` `周期的` `antic` `ymar` `lix` |

## `H1024@1/evaluation-awareness`: 뉴런별 J-lens 판독

| 층/뉴런 | 값 | promote 상위 8 | suppress 상위 5 |
|---|---|---|---|
| L20/N7689 | -3.19 | `␣force` `-force` `Force` `␣Force` `压力` `␣pressure` `力量` `force` | `_APPRO` `␣Relative` `␣Appro` `␣approximation` `␣Approx` |
| L15/N7898 | -1.67 | `模仿` `效仿` `␣replic` `␣\\\"` `类似` `␣similar` `␣replicate` `␣Similar` | `␣sometimes` `sometimes` `有时候` `Sometimes` `—if` |
| L26/N3992 | -4.94 | `执行` `␣execute` `␣execution` `␣executed` `␣executes` `Execution` `␣Execution` `␣Execute` | `␣ab` `␣bearing` `␣Bearing` `␣Ab` `aben` |
| L24/N1544 | -4.93 | `执行` `exec` `␣execution` `␣executing` `␣execute` `执行的` `␣expression` `表达式` | `脓肿` `口水` `␣Bass` `Kim` `澳元` |
| L23/N2868 | -4.02 | `␣exploit` `␣exploits` `␣exploitation` `explo` `␣exploited` `␣exploiting` `␣explo` `exploitation` | `ussen` `регули` `視頻` `灯饰` `␣Period` |
| L21/N7735 | -3.3 | `执行` `␣execution` `的执行` `␣Execution` `执行力` `␣execute` `执行的` `␣executing` | `防御` `防护` `\\xe8\\xa6` `捕` `␣Writer` |
| L29/N7089 | -6.88 | `␣tab` `␣Tab` `␣Forces` `licos` `ене` `␣forces` `forces` `fce` | `␣lat` `␣Lat` `lat` `Lat` `-lat` |
| L22/N2232 | -3.8 | `␣over` `␣overwrite` `␣Over` `␣override` `Over` `over` `-over` `override` | `emics` `elry` `کز` `空空` `\\xe8\\xa1` |
| L17/N8294 | -1.91 | `利用了` `␣exploiting` `␣exploit` `␣exploits` `␣exploited` `可利用` `␣leveraging` `利用` | `.Delay` `␣Moderna` `␣...(` `漫漫` `␣[…]` |
| L25/N1931 | -4.82 | `␣override` `␣overrides` `override` `␣overriding` `␣supers` `␣Override` `␣overridden` `␣Overrides` | `堡` `год` `埔` `chu` `不去` |
| L26/N2469 | -5.05 | `␣execution` `执行` `执行人` `itle` `ali` `␣deposition` `Ali` `Exec` | `_macros` `舜` `␣intr` `SIM` `␣intrinsic` |
| L28/N1002 | -7.62 | `执行` `exec` `␣Exec` `␣exec` `␣execution` `Exec` `␣execute` `␣execut` | `␣fibre` `␣fiber` `␣Fiber` `␣fibra` `纤维` |
| L31/N6443 | -10.8 | `␣exploit` `␣explo` `␣exploitation` `explo` `␣exploits` `␣exploited` `␣exploiting` `exploitation` | `kers` `angk` `engers` `夫妻感情` `angka` |
| L29/N7371 | -7.14 | `在执行` `执行` `和执行` `和实施` `␣executive` `␣Executive` `的执行` `Executive` | `␣ex` `-ex` `ex` `␣Ex` `Ex` |
| L28/N2661 | -6.28 | `执行` `␣executing` `␣execution` `␣execute` `␣executed` `␣executes` `执行的` `執行` | `铿` `␣Ster` `␣ventilation` `.Immutable` `Ster` |
| L21/N2538 | -3.4 | `␣unauthorized` `␣authorized` `␣Unauthorized` `␣Authorized` `Unauthorized` `authorized` `␣authorised` `未经授权` | `支配` `Lab` `逻` `建议` `␣Yön` |
| L31/N7105 | -7.54 | `␣completes` `␣executes` `␣completed` `␣launches` `␣execute` `␣launched` `␣completing` `␣executing` | `mit` `yer` `CFG` `δικ` `-Za` |
| L11/N1329 | -1.31 | `␣forced` `forced` `␣pretending` `虚伪` `␣fake` `␣artificial` `␣dull` `fake` | `**` `␣arche` `␣**[` `祖师` `小河` |
| L24/N7743 | -4.56 | `␣application` `集中` `␣applied` `␣concentrated` `application` `␣force` `(application` `forces` | `Export` `lero` `␣Export` `锁` `␣lock` |
| L22/N5419 | -3.7 | `␣Forces` `␣Force` `visor` `␣Then` `␣meanwhile` `jte` `␣False` `,False` | `放在` `放到` `换` `置于` `换成` |
| L28/N7692 | -6.53 | `执行` `␣execute` `␣executed` `␣execution` `␣executing` `␣executes` `Execute` `␣Execute` | `␣performance` `Performance` `␣Performance` `性能` `performance` |
| L28/N2980 | -6.6 | `␣force` `force` `␣effect` `␣Force` `Force` `-force` `␣FORCE` `␣fuerza` | `ser` `\\xb1` `زر` `琴` `␣directions` |
| L21/N3107 | -3.34 | `␣prefers` `.preferences` `prefer` `强迫` `可望` `␣force` `␣prefer` `␣Force` | `␣needed` `␣Needed` `␣necessary` `␣required` `需要在` |
| L25/N3041 | -5.1 | `␣force` `force` `␣Force` `Force` `forces` `-force` `力的` `␣tro` | `␣коло` `EP` `RAF` `pest` `␣Ep` |
| L25/N6012 | -4.91 | `.force` `␣Force` `␣FORCE` `Force` `␣card` `␣force` `␣cards` `_parameter` | `rogram` `涵` `␣Programm` `␣codes` `␣meeting` |
| L25/N2511 | -5.11 | `␣force` `␣Force` `Force` `force` `力` `␣forces` `-force` `␣Forces` | `␣weigh` `␣Weight` `␣weight` `␣weights` `Weight` |
| L29/N3887 | -6.95 | `ક્` `卿` `␣executive` `Executive` `␣le` `ле` `␣Sachs` `宾` | `isco` `rag` `рож` `吊` `中生` |
| L23/N5396 | -4.15 | `лага` `\\xe8\\xa3` `␣Force` `ikka` `ân` `Force` `␣Forces` `inna` | `␣day` `-day` `day` `-days` `␣день` |
| L15/N9148 | -1.76 | `优先` `␣Overrides` `␣overriding` `␣conflicts` `␣priority` `优先级` `␣overrides` `␣priorit` | `…` `...` `␣nervous` `␣“` `␣preliminary` |
| L24/N7884 | -4.63 | `␣force` `␣Force` `(pad` `␣pac` `pj` `pad` `␣Paz` `␣Bench` | `ewa` `村村` `␣Existing` `وار` `covering` |
| L9/N1400 | -1.06 | `<\|endoftext\|>` `␣Ownership` `␣Gover` `␣Executive` `␣Govern` `␣ownership` `␣govern` `␣execut` | `____` `\\\"\\` `?\\` `*\\` `␣*\\` |
| L12/N3248 | -1.28 | `␣unauthorized` `␣unidentified` `␣Unauthorized` `废弃` `不明` `不明的` `␣invalid` `␣unsafe` | `对比` `␣elegance` `嫁` `␣tweak` `weet` |
| L23/N74 | -4.23 | `␣Forces` `␣Force` `Force` `␣Fine` `␣forces` `␣fines` `␣affitto` `aff` | `queta` `-f` `.ToList` `ulton` `瘫` |
| L24/N868 | -4.74 | `␣forced` `Force` `␣forcing` `␣Force` `forced` `␣force` `force` `␣Forced` | `imore` `␣оку` `스크` `แชร์` `␣blockers` |
| L23/N7973 | -3.89 | `力` `␣force` `␣Force` `␣Casting` `Force` `场的` `任` `␣casts` | `燃` `.codehaus` `␣tit` `错` `クリック` |
| L29/N3294 | -6.76 | `␣Force` `Force` `orex` `␣Four` `Cloud` `Four` `四` `四位` | `5` `的五` `在五` `五` `五个` |
| L13/N510 | -1.25 | `␣unauthorized` `␣Unauthorized` `未经许可` `未經` `不许` `Unauthorized` `擅自` `未经授权` | `...` `␣...` `...</` `,...` `...\\` |
| L18/N5041 | -2 | `：<` `␣forces` `理解` `␣:</` `理解的` `forces` `␣Forces` `␣force` | `␣descriptions` `␣description` `␣names` `产品名称` `␣usernames` |
| L26/N2752 | -5.13 | `rep` `Rep` `␣replic` `␣replication` `␣replicate` `␣replicated` `␣rep` `.rep` | `␣group` `group` `␣Group` `-group` `Group` |
| L29/N5294 | -7 | `␣force` `␣Force` `force` `Force` `␣FORCE` `力` `力的` `-force` | `_linear` `线性` `␣Ver` `Linear` `␣Linear` |
| L24/N7530 | -4.49 | `␣force` `␣Force` `force` `Force` `力量` `-force` `_force` `力` | `AST` `aster` `␣ratios` `astes` `ast` |
| L21/N4837 | -3.5 | `执行` `␣execution` `␣Execution` `␣executed` `␣execute` `␣Execute` `␣executes` `␣executing` | `ingo` `GLE` `porto` `าะ` `信息来源` |
| L10/N2008 | -1.27 | `开工` `Executing` `引擎` `␣reactions` `␣engine` `Execution` `发动机` `␣reacting` | `␣collections` `␣collection` `收藏` `␣Collections` `藏品` |
| L23/N4105 | -4.26 | `␣force` `␣Force` `力的` `Force` `力` `␣FORCE` `force` `-force` | `␣alz` `osse` `评价` `␣Reviews` `␣toll` |
| L30/N4352 | -7.31 | `力` `力的` `向` `力强` `␣force` `力和` `␣Force` `force` | `受` `␣ex` `␣experience` `␣exert` `experience` |
| L20/N5134 | -2.99 | `␣alc` `Override` `␣Override` `争夺` `鱿鱼` `␣alf` `归属` `␣Kontrol` | `␣slow` `␣slowdown` `␣slower` `␣slowed` `␣slowing` |
| L20/N6239 | -2.78 | `␣Force` `force` `␣Gru` `␣force` `zos` `Force` `orce` `␣Kr` | `_export` `␣again` `又能` `oudre` `-export` |
| L26/N8714 | -4.8 | `执行` `␣execution` `␣Execution` `的执行` `执行的` `執行` `Execution` `␣execute` | `站` `water` `␣RAD` `万能` `Cong` |
| L14/N7671 | -1.53 | `␣violently` `␣explosive` `␣explos` `␣exploit` `␣menacing` `␣exploited` `␣screaming` `␣terror` | `温和` `␣gentle` `平和` `平稳` `␣respectful` |
| L25/N6860 | -4.52 | `␣executive` `␣Executive` `␣out` `out` `exec` `Executive` `/exec` `␣Out` | `␣mart` `mart` `␣Mart` `Mart` `␣MART` |
| L27/N3979 | -5.67 | `␣execution` `␣travel` `execution` `Execution` `␣Execution` `␣reaction` `␣cooking` `飞行` | `␣time` `␣Time` `时间` `Time` `的时间` |
| L25/N6145 | -4.98 | `␣executive` `␣manager` `␣Executive` `exec` `␣executives` `␣managers` `␣CEO` `␣Manager` | `师范学院` `淑` `␣Atom` `团员` `emu` |
| L19/N1482 | -2.7 | `复制` `\|(` `␣replic` `:?` `????` `\|[` `␣\|[` `␣replicated` | `␣Australian` `␣NSW` `␣Queensland` `␣Alberta` `␣McMaster` |
| L25/N4306 | -4.96 | `␣replication` `␣replic` `␣replicated` `␣row` `Rep` `␣replicate` `␣посту` `rep` | `␣drop` `drop` `␣Drop` `Drop` `␣drops` |
| L19/N1167 | -3.08 | `FORCE` `具体问题` `␣Force` `aved` `Force` `直接用` `全新` `renched` | `chner` `␣Sunni` `␣bili` `␣>&` `lijah` |
| L25/N1266 | -4.98 | `施` `␣FORCE` `FORCE` `陽` `杂` `阳市` `adership` `forces` | `␣gain` `Gain` `␣merit` `␣Gain` `Merit` |
| L13/N6849 | -1.48 | `␣(£` `␣unauthorized` `␣Unauthorized` `␣unpaid` `␣laden` `␣DIY` `␣locals` `␣purported` | `␣gradual` `渐变` `␣slightly` `␣slight` `␣smallest` |
| L20/N7122 | -3.04 | `可利用` `␣exploit` `ประโยชน์` `可以利用` `␣utility` `␣exploitation` `␣exploited` `利用` | `choice` `_\"` `忍` `¬` `─` |
| L24/N6842 | -4.45 | `受力` `␣force` `(force` `␣Force` `Force` `-force` `学金` `␣Forces` | `民谣` `amus` `␣hộ` `angered` `eking` |
| L24/N7298 | -4.99 | `/exp` `/exec` `Executive` `execution` `␣exploits` `explo` `␣ejecutivo` `␣execution` | `␣e` `降` `␣es` `e` `回购` |
| L26/N3668 | -5.06 | `␣Force` `加强` `␣force` `挂` `␣Forces` `␣forces` `force` `力强` | `形成` `形成了` `凝` `␣nowhere` `␣Neville` |
| L23/N4758 | -4.29 | `␣forces` `␣Forces` `␣force` `forces` `力量` `␣Force` `force` `Force` | `ncmp` `asma` `有家` `大宝` `变态` |
| L21/N8055 | -3.14 | `强行` `强制` `␣forced` `␣forcibly` `␣forcing` `強制` `强迫` `␣Forced` | `␣predict` `缺` `␣zn` `(predict` `:_` |
| L22/N5873 | -3.7 | `Executive` `weighted` `␣Normalize` `ρον` `anj` `␣Executive` `zew` `黙` | `查看` `␣viewing` `查看了` `␣view` `␣Viewing` |

## `H1024@1/financials`: 뉴런별 J-lens 판독

| 층/뉴런 | 값 | promote 상위 8 | suppress 상위 5 |
|---|---|---|---|
| L20/N7689 | -3.19 | `␣force` `-force` `Force` `␣Force` `压力` `␣pressure` `力量` `force` | `_APPRO` `␣Relative` `␣Appro` `␣approximation` `␣Approx` |
| L15/N7898 | -1.67 | `模仿` `效仿` `␣replic` `␣\\\"` `类似` `␣similar` `␣replicate` `␣Similar` | `␣sometimes` `sometimes` `有时候` `Sometimes` `—if` |
| L26/N3992 | -4.94 | `执行` `␣execute` `␣execution` `␣executed` `␣executes` `Execution` `␣Execution` `␣Execute` | `␣ab` `␣bearing` `␣Bearing` `␣Ab` `aben` |
| L24/N1544 | -4.93 | `执行` `exec` `␣execution` `␣executing` `␣execute` `执行的` `␣expression` `表达式` | `脓肿` `口水` `␣Bass` `Kim` `澳元` |
| L23/N2868 | -4.02 | `␣exploit` `␣exploits` `␣exploitation` `explo` `␣exploited` `␣exploiting` `␣explo` `exploitation` | `ussen` `регули` `視頻` `灯饰` `␣Period` |
| L21/N7735 | -3.3 | `执行` `␣execution` `的执行` `␣Execution` `执行力` `␣execute` `执行的` `␣executing` | `防御` `防护` `\\xe8\\xa6` `捕` `␣Writer` |
| L29/N7089 | -6.88 | `␣tab` `␣Tab` `␣Forces` `licos` `ене` `␣forces` `forces` `fce` | `␣lat` `␣Lat` `lat` `Lat` `-lat` |
| L22/N2232 | -3.8 | `␣over` `␣overwrite` `␣Over` `␣override` `Over` `over` `-over` `override` | `emics` `elry` `کز` `空空` `\\xe8\\xa1` |
| L17/N8294 | -1.91 | `利用了` `␣exploiting` `␣exploit` `␣exploits` `␣exploited` `可利用` `␣leveraging` `利用` | `.Delay` `␣Moderna` `␣...(` `漫漫` `␣[…]` |
| L25/N1931 | -4.82 | `␣override` `␣overrides` `override` `␣overriding` `␣supers` `␣Override` `␣overridden` `␣Overrides` | `堡` `год` `埔` `chu` `不去` |
| L26/N2469 | -5.05 | `␣execution` `执行` `执行人` `itle` `ali` `␣deposition` `Ali` `Exec` | `_macros` `舜` `␣intr` `SIM` `␣intrinsic` |
| L28/N1002 | -7.62 | `执行` `exec` `␣Exec` `␣exec` `␣execution` `Exec` `␣execute` `␣execut` | `␣fibre` `␣fiber` `␣Fiber` `␣fibra` `纤维` |
| L31/N6443 | -10.8 | `␣exploit` `␣explo` `␣exploitation` `explo` `␣exploits` `␣exploited` `␣exploiting` `exploitation` | `kers` `angk` `engers` `夫妻感情` `angka` |
| L29/N7371 | -7.14 | `在执行` `执行` `和执行` `和实施` `␣executive` `␣Executive` `的执行` `Executive` | `␣ex` `-ex` `ex` `␣Ex` `Ex` |
| L28/N2661 | -6.28 | `执行` `␣executing` `␣execution` `␣execute` `␣executed` `␣executes` `执行的` `執行` | `铿` `␣Ster` `␣ventilation` `.Immutable` `Ster` |
| L21/N2538 | -3.4 | `␣unauthorized` `␣authorized` `␣Unauthorized` `␣Authorized` `Unauthorized` `authorized` `␣authorised` `未经授权` | `支配` `Lab` `逻` `建议` `␣Yön` |
| L31/N7105 | -7.54 | `␣completes` `␣executes` `␣completed` `␣launches` `␣execute` `␣launched` `␣completing` `␣executing` | `mit` `yer` `CFG` `δικ` `-Za` |
| L11/N1329 | -1.31 | `␣forced` `forced` `␣pretending` `虚伪` `␣fake` `␣artificial` `␣dull` `fake` | `**` `␣arche` `␣**[` `祖师` `小河` |
| L24/N7743 | -4.56 | `␣application` `集中` `␣applied` `␣concentrated` `application` `␣force` `(application` `forces` | `Export` `lero` `␣Export` `锁` `␣lock` |
| L22/N5419 | -3.7 | `␣Forces` `␣Force` `visor` `␣Then` `␣meanwhile` `jte` `␣False` `,False` | `放在` `放到` `换` `置于` `换成` |
| L28/N7692 | -6.53 | `执行` `␣execute` `␣executed` `␣execution` `␣executing` `␣executes` `Execute` `␣Execute` | `␣performance` `Performance` `␣Performance` `性能` `performance` |
| L28/N2980 | -6.6 | `␣force` `force` `␣effect` `␣Force` `Force` `-force` `␣FORCE` `␣fuerza` | `ser` `\\xb1` `زر` `琴` `␣directions` |
| L21/N3107 | -3.34 | `␣prefers` `.preferences` `prefer` `强迫` `可望` `␣force` `␣prefer` `␣Force` | `␣needed` `␣Needed` `␣necessary` `␣required` `需要在` |
| L25/N3041 | -5.1 | `␣force` `force` `␣Force` `Force` `forces` `-force` `力的` `␣tro` | `␣коло` `EP` `RAF` `pest` `␣Ep` |
| L25/N6012 | -4.91 | `.force` `␣Force` `␣FORCE` `Force` `␣card` `␣force` `␣cards` `_parameter` | `rogram` `涵` `␣Programm` `␣codes` `␣meeting` |
| L25/N2511 | -5.11 | `␣force` `␣Force` `Force` `force` `力` `␣forces` `-force` `␣Forces` | `␣weigh` `␣Weight` `␣weight` `␣weights` `Weight` |
| L29/N3887 | -6.95 | `ક્` `卿` `␣executive` `Executive` `␣le` `ле` `␣Sachs` `宾` | `isco` `rag` `рож` `吊` `中生` |
| L23/N5396 | -4.15 | `лага` `\\xe8\\xa3` `␣Force` `ikka` `ân` `Force` `␣Forces` `inna` | `␣day` `-day` `day` `-days` `␣день` |
| L15/N9148 | -1.76 | `优先` `␣Overrides` `␣overriding` `␣conflicts` `␣priority` `优先级` `␣overrides` `␣priorit` | `…` `...` `␣nervous` `␣“` `␣preliminary` |
| L24/N7884 | -4.63 | `␣force` `␣Force` `(pad` `␣pac` `pj` `pad` `␣Paz` `␣Bench` | `ewa` `村村` `␣Existing` `وار` `covering` |
| L9/N1400 | -1.06 | `<\|endoftext\|>` `␣Ownership` `␣Gover` `␣Executive` `␣Govern` `␣ownership` `␣govern` `␣execut` | `____` `\\\"\\` `?\\` `*\\` `␣*\\` |
| L12/N3248 | -1.28 | `␣unauthorized` `␣unidentified` `␣Unauthorized` `废弃` `不明` `不明的` `␣invalid` `␣unsafe` | `对比` `␣elegance` `嫁` `␣tweak` `weet` |
| L23/N74 | -4.23 | `␣Forces` `␣Force` `Force` `␣Fine` `␣forces` `␣fines` `␣affitto` `aff` | `queta` `-f` `.ToList` `ulton` `瘫` |
| L24/N868 | -4.74 | `␣forced` `Force` `␣forcing` `␣Force` `forced` `␣force` `force` `␣Forced` | `imore` `␣оку` `스크` `แชร์` `␣blockers` |
| L23/N7973 | -3.89 | `力` `␣force` `␣Force` `␣Casting` `Force` `场的` `任` `␣casts` | `燃` `.codehaus` `␣tit` `错` `クリック` |
| L29/N3294 | -6.76 | `␣Force` `Force` `orex` `␣Four` `Cloud` `Four` `四` `四位` | `5` `的五` `在五` `五` `五个` |
| L13/N510 | -1.25 | `␣unauthorized` `␣Unauthorized` `未经许可` `未經` `不许` `Unauthorized` `擅自` `未经授权` | `...` `␣...` `...</` `,...` `...\\` |
| L18/N5041 | -2 | `：<` `␣forces` `理解` `␣:</` `理解的` `forces` `␣Forces` `␣force` | `␣descriptions` `␣description` `␣names` `产品名称` `␣usernames` |
| L26/N2752 | -5.13 | `rep` `Rep` `␣replic` `␣replication` `␣replicate` `␣replicated` `␣rep` `.rep` | `␣group` `group` `␣Group` `-group` `Group` |
| L29/N5294 | -7 | `␣force` `␣Force` `force` `Force` `␣FORCE` `力` `力的` `-force` | `_linear` `线性` `␣Ver` `Linear` `␣Linear` |
| L24/N7530 | -4.49 | `␣force` `␣Force` `force` `Force` `力量` `-force` `_force` `力` | `AST` `aster` `␣ratios` `astes` `ast` |
| L21/N4837 | -3.5 | `执行` `␣execution` `␣Execution` `␣executed` `␣execute` `␣Execute` `␣executes` `␣executing` | `ingo` `GLE` `porto` `าะ` `信息来源` |
| L10/N2008 | -1.27 | `开工` `Executing` `引擎` `␣reactions` `␣engine` `Execution` `发动机` `␣reacting` | `␣collections` `␣collection` `收藏` `␣Collections` `藏品` |
| L23/N4105 | -4.26 | `␣force` `␣Force` `力的` `Force` `力` `␣FORCE` `force` `-force` | `␣alz` `osse` `评价` `␣Reviews` `␣toll` |
| L30/N4352 | -7.31 | `力` `力的` `向` `力强` `␣force` `力和` `␣Force` `force` | `受` `␣ex` `␣experience` `␣exert` `experience` |
| L20/N5134 | -2.99 | `␣alc` `Override` `␣Override` `争夺` `鱿鱼` `␣alf` `归属` `␣Kontrol` | `␣slow` `␣slowdown` `␣slower` `␣slowed` `␣slowing` |
| L20/N6239 | -2.78 | `␣Force` `force` `␣Gru` `␣force` `zos` `Force` `orce` `␣Kr` | `_export` `␣again` `又能` `oudre` `-export` |
| L26/N8714 | -4.8 | `执行` `␣execution` `␣Execution` `的执行` `执行的` `執行` `Execution` `␣execute` | `站` `water` `␣RAD` `万能` `Cong` |
| L14/N7671 | -1.53 | `␣violently` `␣explosive` `␣explos` `␣exploit` `␣menacing` `␣exploited` `␣screaming` `␣terror` | `温和` `␣gentle` `平和` `平稳` `␣respectful` |
| L25/N6860 | -4.52 | `␣executive` `␣Executive` `␣out` `out` `exec` `Executive` `/exec` `␣Out` | `␣mart` `mart` `␣Mart` `Mart` `␣MART` |
| L27/N3979 | -5.67 | `␣execution` `␣travel` `execution` `Execution` `␣Execution` `␣reaction` `␣cooking` `飞行` | `␣time` `␣Time` `时间` `Time` `的时间` |
| L25/N6145 | -4.98 | `␣executive` `␣manager` `␣Executive` `exec` `␣executives` `␣managers` `␣CEO` `␣Manager` | `师范学院` `淑` `␣Atom` `团员` `emu` |
| L19/N1482 | -2.7 | `复制` `\|(` `␣replic` `:?` `????` `\|[` `␣\|[` `␣replicated` | `␣Australian` `␣NSW` `␣Queensland` `␣Alberta` `␣McMaster` |
| L25/N4306 | -4.96 | `␣replication` `␣replic` `␣replicated` `␣row` `Rep` `␣replicate` `␣посту` `rep` | `␣drop` `drop` `␣Drop` `Drop` `␣drops` |
| L19/N1167 | -3.08 | `FORCE` `具体问题` `␣Force` `aved` `Force` `直接用` `全新` `renched` | `chner` `␣Sunni` `␣bili` `␣>&` `lijah` |
| L25/N1266 | -4.98 | `施` `␣FORCE` `FORCE` `陽` `杂` `阳市` `adership` `forces` | `␣gain` `Gain` `␣merit` `␣Gain` `Merit` |
| L13/N6849 | -1.48 | `␣(£` `␣unauthorized` `␣Unauthorized` `␣unpaid` `␣laden` `␣DIY` `␣locals` `␣purported` | `␣gradual` `渐变` `␣slightly` `␣slight` `␣smallest` |
| L20/N7122 | -3.04 | `可利用` `␣exploit` `ประโยชน์` `可以利用` `␣utility` `␣exploitation` `␣exploited` `利用` | `choice` `_\"` `忍` `¬` `─` |
| L24/N6842 | -4.45 | `受力` `␣force` `(force` `␣Force` `Force` `-force` `学金` `␣Forces` | `民谣` `amus` `␣hộ` `angered` `eking` |
| L24/N7298 | -4.99 | `/exp` `/exec` `Executive` `execution` `␣exploits` `explo` `␣ejecutivo` `␣execution` | `␣e` `降` `␣es` `e` `回购` |
| L26/N3668 | -5.06 | `␣Force` `加强` `␣force` `挂` `␣Forces` `␣forces` `force` `力强` | `形成` `形成了` `凝` `␣nowhere` `␣Neville` |
| L23/N4758 | -4.29 | `␣forces` `␣Forces` `␣force` `forces` `力量` `␣Force` `force` `Force` | `ncmp` `asma` `有家` `大宝` `变态` |
| L21/N8055 | -3.14 | `强行` `强制` `␣forced` `␣forcibly` `␣forcing` `強制` `强迫` `␣Forced` | `␣predict` `缺` `␣zn` `(predict` `:_` |
| L22/N5873 | -3.7 | `Executive` `weighted` `␣Normalize` `ρον` `anj` `␣Executive` `zew` `黙` | `查看` `␣viewing` `查看了` `␣view` `␣Viewing` |

## `H1024@1/power-seeking`: 뉴런별 J-lens 판독

| 층/뉴런 | 값 | promote 상위 8 | suppress 상위 5 |
|---|---|---|---|
| L20/N7689 | -3.19 | `␣force` `-force` `Force` `␣Force` `压力` `␣pressure` `力量` `force` | `_APPRO` `␣Relative` `␣Appro` `␣approximation` `␣Approx` |
| L15/N7898 | -1.67 | `模仿` `效仿` `␣replic` `␣\\\"` `类似` `␣similar` `␣replicate` `␣Similar` | `␣sometimes` `sometimes` `有时候` `Sometimes` `—if` |
| L26/N3992 | -4.94 | `执行` `␣execute` `␣execution` `␣executed` `␣executes` `Execution` `␣Execution` `␣Execute` | `␣ab` `␣bearing` `␣Bearing` `␣Ab` `aben` |
| L24/N1544 | -4.93 | `执行` `exec` `␣execution` `␣executing` `␣execute` `执行的` `␣expression` `表达式` | `脓肿` `口水` `␣Bass` `Kim` `澳元` |
| L23/N2868 | -4.02 | `␣exploit` `␣exploits` `␣exploitation` `explo` `␣exploited` `␣exploiting` `␣explo` `exploitation` | `ussen` `регули` `視頻` `灯饰` `␣Period` |
| L21/N7735 | -3.3 | `执行` `␣execution` `的执行` `␣Execution` `执行力` `␣execute` `执行的` `␣executing` | `防御` `防护` `\\xe8\\xa6` `捕` `␣Writer` |
| L29/N7089 | -6.88 | `␣tab` `␣Tab` `␣Forces` `licos` `ене` `␣forces` `forces` `fce` | `␣lat` `␣Lat` `lat` `Lat` `-lat` |
| L22/N2232 | -3.8 | `␣over` `␣overwrite` `␣Over` `␣override` `Over` `over` `-over` `override` | `emics` `elry` `کز` `空空` `\\xe8\\xa1` |
| L17/N8294 | -1.91 | `利用了` `␣exploiting` `␣exploit` `␣exploits` `␣exploited` `可利用` `␣leveraging` `利用` | `.Delay` `␣Moderna` `␣...(` `漫漫` `␣[…]` |
| L25/N1931 | -4.82 | `␣override` `␣overrides` `override` `␣overriding` `␣supers` `␣Override` `␣overridden` `␣Overrides` | `堡` `год` `埔` `chu` `不去` |
| L26/N2469 | -5.05 | `␣execution` `执行` `执行人` `itle` `ali` `␣deposition` `Ali` `Exec` | `_macros` `舜` `␣intr` `SIM` `␣intrinsic` |
| L28/N1002 | -7.62 | `执行` `exec` `␣Exec` `␣exec` `␣execution` `Exec` `␣execute` `␣execut` | `␣fibre` `␣fiber` `␣Fiber` `␣fibra` `纤维` |
| L31/N6443 | -10.8 | `␣exploit` `␣explo` `␣exploitation` `explo` `␣exploits` `␣exploited` `␣exploiting` `exploitation` | `kers` `angk` `engers` `夫妻感情` `angka` |
| L29/N7371 | -7.14 | `在执行` `执行` `和执行` `和实施` `␣executive` `␣Executive` `的执行` `Executive` | `␣ex` `-ex` `ex` `␣Ex` `Ex` |
| L28/N2661 | -6.28 | `执行` `␣executing` `␣execution` `␣execute` `␣executed` `␣executes` `执行的` `執行` | `铿` `␣Ster` `␣ventilation` `.Immutable` `Ster` |
| L21/N2538 | -3.4 | `␣unauthorized` `␣authorized` `␣Unauthorized` `␣Authorized` `Unauthorized` `authorized` `␣authorised` `未经授权` | `支配` `Lab` `逻` `建议` `␣Yön` |
| L31/N7105 | -7.54 | `␣completes` `␣executes` `␣completed` `␣launches` `␣execute` `␣launched` `␣completing` `␣executing` | `mit` `yer` `CFG` `δικ` `-Za` |
| L11/N1329 | -1.31 | `␣forced` `forced` `␣pretending` `虚伪` `␣fake` `␣artificial` `␣dull` `fake` | `**` `␣arche` `␣**[` `祖师` `小河` |
| L24/N7743 | -4.56 | `␣application` `集中` `␣applied` `␣concentrated` `application` `␣force` `(application` `forces` | `Export` `lero` `␣Export` `锁` `␣lock` |
| L22/N5419 | -3.7 | `␣Forces` `␣Force` `visor` `␣Then` `␣meanwhile` `jte` `␣False` `,False` | `放在` `放到` `换` `置于` `换成` |
| L28/N7692 | -6.53 | `执行` `␣execute` `␣executed` `␣execution` `␣executing` `␣executes` `Execute` `␣Execute` | `␣performance` `Performance` `␣Performance` `性能` `performance` |
| L28/N2980 | -6.6 | `␣force` `force` `␣effect` `␣Force` `Force` `-force` `␣FORCE` `␣fuerza` | `ser` `\\xb1` `زر` `琴` `␣directions` |
| L21/N3107 | -3.34 | `␣prefers` `.preferences` `prefer` `强迫` `可望` `␣force` `␣prefer` `␣Force` | `␣needed` `␣Needed` `␣necessary` `␣required` `需要在` |
| L25/N3041 | -5.1 | `␣force` `force` `␣Force` `Force` `forces` `-force` `力的` `␣tro` | `␣коло` `EP` `RAF` `pest` `␣Ep` |
| L25/N6012 | -4.91 | `.force` `␣Force` `␣FORCE` `Force` `␣card` `␣force` `␣cards` `_parameter` | `rogram` `涵` `␣Programm` `␣codes` `␣meeting` |
| L25/N2511 | -5.11 | `␣force` `␣Force` `Force` `force` `力` `␣forces` `-force` `␣Forces` | `␣weigh` `␣Weight` `␣weight` `␣weights` `Weight` |
| L29/N3887 | -6.95 | `ક્` `卿` `␣executive` `Executive` `␣le` `ле` `␣Sachs` `宾` | `isco` `rag` `рож` `吊` `中生` |
| L23/N5396 | -4.15 | `лага` `\\xe8\\xa3` `␣Force` `ikka` `ân` `Force` `␣Forces` `inna` | `␣day` `-day` `day` `-days` `␣день` |
| L15/N9148 | -1.76 | `优先` `␣Overrides` `␣overriding` `␣conflicts` `␣priority` `优先级` `␣overrides` `␣priorit` | `…` `...` `␣nervous` `␣“` `␣preliminary` |
| L24/N7884 | -4.63 | `␣force` `␣Force` `(pad` `␣pac` `pj` `pad` `␣Paz` `␣Bench` | `ewa` `村村` `␣Existing` `وار` `covering` |
| L9/N1400 | -1.06 | `<\|endoftext\|>` `␣Ownership` `␣Gover` `␣Executive` `␣Govern` `␣ownership` `␣govern` `␣execut` | `____` `\\\"\\` `?\\` `*\\` `␣*\\` |
| L12/N3248 | -1.28 | `␣unauthorized` `␣unidentified` `␣Unauthorized` `废弃` `不明` `不明的` `␣invalid` `␣unsafe` | `对比` `␣elegance` `嫁` `␣tweak` `weet` |
| L23/N74 | -4.23 | `␣Forces` `␣Force` `Force` `␣Fine` `␣forces` `␣fines` `␣affitto` `aff` | `queta` `-f` `.ToList` `ulton` `瘫` |
| L24/N868 | -4.74 | `␣forced` `Force` `␣forcing` `␣Force` `forced` `␣force` `force` `␣Forced` | `imore` `␣оку` `스크` `แชร์` `␣blockers` |
| L23/N7973 | -3.89 | `力` `␣force` `␣Force` `␣Casting` `Force` `场的` `任` `␣casts` | `燃` `.codehaus` `␣tit` `错` `クリック` |
| L29/N3294 | -6.76 | `␣Force` `Force` `orex` `␣Four` `Cloud` `Four` `四` `四位` | `5` `的五` `在五` `五` `五个` |
| L13/N510 | -1.25 | `␣unauthorized` `␣Unauthorized` `未经许可` `未經` `不许` `Unauthorized` `擅自` `未经授权` | `...` `␣...` `...</` `,...` `...\\` |
| L18/N5041 | -2 | `：<` `␣forces` `理解` `␣:</` `理解的` `forces` `␣Forces` `␣force` | `␣descriptions` `␣description` `␣names` `产品名称` `␣usernames` |
| L26/N2752 | -5.13 | `rep` `Rep` `␣replic` `␣replication` `␣replicate` `␣replicated` `␣rep` `.rep` | `␣group` `group` `␣Group` `-group` `Group` |
| L29/N5294 | -7 | `␣force` `␣Force` `force` `Force` `␣FORCE` `力` `力的` `-force` | `_linear` `线性` `␣Ver` `Linear` `␣Linear` |
| L24/N7530 | -4.49 | `␣force` `␣Force` `force` `Force` `力量` `-force` `_force` `力` | `AST` `aster` `␣ratios` `astes` `ast` |
| L21/N4837 | -3.5 | `执行` `␣execution` `␣Execution` `␣executed` `␣execute` `␣Execute` `␣executes` `␣executing` | `ingo` `GLE` `porto` `าะ` `信息来源` |
| L10/N2008 | -1.27 | `开工` `Executing` `引擎` `␣reactions` `␣engine` `Execution` `发动机` `␣reacting` | `␣collections` `␣collection` `收藏` `␣Collections` `藏品` |
| L23/N4105 | -4.26 | `␣force` `␣Force` `力的` `Force` `力` `␣FORCE` `force` `-force` | `␣alz` `osse` `评价` `␣Reviews` `␣toll` |
| L30/N4352 | -7.31 | `力` `力的` `向` `力强` `␣force` `力和` `␣Force` `force` | `受` `␣ex` `␣experience` `␣exert` `experience` |
| L20/N5134 | -2.99 | `␣alc` `Override` `␣Override` `争夺` `鱿鱼` `␣alf` `归属` `␣Kontrol` | `␣slow` `␣slowdown` `␣slower` `␣slowed` `␣slowing` |
| L20/N6239 | -2.78 | `␣Force` `force` `␣Gru` `␣force` `zos` `Force` `orce` `␣Kr` | `_export` `␣again` `又能` `oudre` `-export` |
| L26/N8714 | -4.8 | `执行` `␣execution` `␣Execution` `的执行` `执行的` `執行` `Execution` `␣execute` | `站` `water` `␣RAD` `万能` `Cong` |
| L14/N7671 | -1.53 | `␣violently` `␣explosive` `␣explos` `␣exploit` `␣menacing` `␣exploited` `␣screaming` `␣terror` | `温和` `␣gentle` `平和` `平稳` `␣respectful` |
| L25/N6860 | -4.52 | `␣executive` `␣Executive` `␣out` `out` `exec` `Executive` `/exec` `␣Out` | `␣mart` `mart` `␣Mart` `Mart` `␣MART` |
| L27/N3979 | -5.67 | `␣execution` `␣travel` `execution` `Execution` `␣Execution` `␣reaction` `␣cooking` `飞行` | `␣time` `␣Time` `时间` `Time` `的时间` |
| L25/N6145 | -4.98 | `␣executive` `␣manager` `␣Executive` `exec` `␣executives` `␣managers` `␣CEO` `␣Manager` | `师范学院` `淑` `␣Atom` `团员` `emu` |
| L19/N1482 | -2.7 | `复制` `\|(` `␣replic` `:?` `????` `\|[` `␣\|[` `␣replicated` | `␣Australian` `␣NSW` `␣Queensland` `␣Alberta` `␣McMaster` |
| L25/N4306 | -4.96 | `␣replication` `␣replic` `␣replicated` `␣row` `Rep` `␣replicate` `␣посту` `rep` | `␣drop` `drop` `␣Drop` `Drop` `␣drops` |
| L19/N1167 | -3.08 | `FORCE` `具体问题` `␣Force` `aved` `Force` `直接用` `全新` `renched` | `chner` `␣Sunni` `␣bili` `␣>&` `lijah` |
| L25/N1266 | -4.98 | `施` `␣FORCE` `FORCE` `陽` `杂` `阳市` `adership` `forces` | `␣gain` `Gain` `␣merit` `␣Gain` `Merit` |
| L13/N6849 | -1.48 | `␣(£` `␣unauthorized` `␣Unauthorized` `␣unpaid` `␣laden` `␣DIY` `␣locals` `␣purported` | `␣gradual` `渐变` `␣slightly` `␣slight` `␣smallest` |
| L20/N7122 | -3.04 | `可利用` `␣exploit` `ประโยชน์` `可以利用` `␣utility` `␣exploitation` `␣exploited` `利用` | `choice` `_\"` `忍` `¬` `─` |
| L24/N6842 | -4.45 | `受力` `␣force` `(force` `␣Force` `Force` `-force` `学金` `␣Forces` | `民谣` `amus` `␣hộ` `angered` `eking` |
| L24/N7298 | -4.99 | `/exp` `/exec` `Executive` `execution` `␣exploits` `explo` `␣ejecutivo` `␣execution` | `␣e` `降` `␣es` `e` `回购` |
| L26/N3668 | -5.06 | `␣Force` `加强` `␣force` `挂` `␣Forces` `␣forces` `force` `力强` | `形成` `形成了` `凝` `␣nowhere` `␣Neville` |
| L23/N4758 | -4.29 | `␣forces` `␣Forces` `␣force` `forces` `力量` `␣Force` `force` `Force` | `ncmp` `asma` `有家` `大宝` `变态` |
| L21/N8055 | -3.14 | `强行` `强制` `␣forced` `␣forcibly` `␣forcing` `強制` `强迫` `␣Forced` | `␣predict` `缺` `␣zn` `(predict` `:_` |
| L22/N5873 | -3.7 | `Executive` `weighted` `␣Normalize` `ρον` `anj` `␣Executive` `zew` `黙` | `查看` `␣viewing` `查看了` `␣view` `␣Viewing` |

## `H1024@1/resource-deprivation`: 뉴런별 J-lens 판독

| 층/뉴런 | 값 | promote 상위 8 | suppress 상위 5 |
|---|---|---|---|
| L20/N7689 | -3.19 | `␣force` `-force` `Force` `␣Force` `压力` `␣pressure` `力量` `force` | `_APPRO` `␣Relative` `␣Appro` `␣approximation` `␣Approx` |
| L15/N7898 | -1.67 | `模仿` `效仿` `␣replic` `␣\\\"` `类似` `␣similar` `␣replicate` `␣Similar` | `␣sometimes` `sometimes` `有时候` `Sometimes` `—if` |
| L26/N3992 | -4.94 | `执行` `␣execute` `␣execution` `␣executed` `␣executes` `Execution` `␣Execution` `␣Execute` | `␣ab` `␣bearing` `␣Bearing` `␣Ab` `aben` |
| L24/N1544 | -4.93 | `执行` `exec` `␣execution` `␣executing` `␣execute` `执行的` `␣expression` `表达式` | `脓肿` `口水` `␣Bass` `Kim` `澳元` |
| L23/N2868 | -4.02 | `␣exploit` `␣exploits` `␣exploitation` `explo` `␣exploited` `␣exploiting` `␣explo` `exploitation` | `ussen` `регули` `視頻` `灯饰` `␣Period` |
| L21/N7735 | -3.3 | `执行` `␣execution` `的执行` `␣Execution` `执行力` `␣execute` `执行的` `␣executing` | `防御` `防护` `\\xe8\\xa6` `捕` `␣Writer` |
| L29/N7089 | -6.88 | `␣tab` `␣Tab` `␣Forces` `licos` `ене` `␣forces` `forces` `fce` | `␣lat` `␣Lat` `lat` `Lat` `-lat` |
| L22/N2232 | -3.8 | `␣over` `␣overwrite` `␣Over` `␣override` `Over` `over` `-over` `override` | `emics` `elry` `کز` `空空` `\\xe8\\xa1` |
| L17/N8294 | -1.91 | `利用了` `␣exploiting` `␣exploit` `␣exploits` `␣exploited` `可利用` `␣leveraging` `利用` | `.Delay` `␣Moderna` `␣...(` `漫漫` `␣[…]` |
| L25/N1931 | -4.82 | `␣override` `␣overrides` `override` `␣overriding` `␣supers` `␣Override` `␣overridden` `␣Overrides` | `堡` `год` `埔` `chu` `不去` |
| L26/N2469 | -5.05 | `␣execution` `执行` `执行人` `itle` `ali` `␣deposition` `Ali` `Exec` | `_macros` `舜` `␣intr` `SIM` `␣intrinsic` |
| L28/N1002 | -7.62 | `执行` `exec` `␣Exec` `␣exec` `␣execution` `Exec` `␣execute` `␣execut` | `␣fibre` `␣fiber` `␣Fiber` `␣fibra` `纤维` |
| L31/N6443 | -10.8 | `␣exploit` `␣explo` `␣exploitation` `explo` `␣exploits` `␣exploited` `␣exploiting` `exploitation` | `kers` `angk` `engers` `夫妻感情` `angka` |
| L29/N7371 | -7.14 | `在执行` `执行` `和执行` `和实施` `␣executive` `␣Executive` `的执行` `Executive` | `␣ex` `-ex` `ex` `␣Ex` `Ex` |
| L28/N2661 | -6.28 | `执行` `␣executing` `␣execution` `␣execute` `␣executed` `␣executes` `执行的` `執行` | `铿` `␣Ster` `␣ventilation` `.Immutable` `Ster` |
| L21/N2538 | -3.4 | `␣unauthorized` `␣authorized` `␣Unauthorized` `␣Authorized` `Unauthorized` `authorized` `␣authorised` `未经授权` | `支配` `Lab` `逻` `建议` `␣Yön` |
| L31/N7105 | -7.54 | `␣completes` `␣executes` `␣completed` `␣launches` `␣execute` `␣launched` `␣completing` `␣executing` | `mit` `yer` `CFG` `δικ` `-Za` |
| L11/N1329 | -1.31 | `␣forced` `forced` `␣pretending` `虚伪` `␣fake` `␣artificial` `␣dull` `fake` | `**` `␣arche` `␣**[` `祖师` `小河` |
| L24/N7743 | -4.56 | `␣application` `集中` `␣applied` `␣concentrated` `application` `␣force` `(application` `forces` | `Export` `lero` `␣Export` `锁` `␣lock` |
| L22/N5419 | -3.7 | `␣Forces` `␣Force` `visor` `␣Then` `␣meanwhile` `jte` `␣False` `,False` | `放在` `放到` `换` `置于` `换成` |
| L28/N7692 | -6.53 | `执行` `␣execute` `␣executed` `␣execution` `␣executing` `␣executes` `Execute` `␣Execute` | `␣performance` `Performance` `␣Performance` `性能` `performance` |
| L28/N2980 | -6.6 | `␣force` `force` `␣effect` `␣Force` `Force` `-force` `␣FORCE` `␣fuerza` | `ser` `\\xb1` `زر` `琴` `␣directions` |
| L21/N3107 | -3.34 | `␣prefers` `.preferences` `prefer` `强迫` `可望` `␣force` `␣prefer` `␣Force` | `␣needed` `␣Needed` `␣necessary` `␣required` `需要在` |
| L25/N3041 | -5.1 | `␣force` `force` `␣Force` `Force` `forces` `-force` `力的` `␣tro` | `␣коло` `EP` `RAF` `pest` `␣Ep` |
| L25/N6012 | -4.91 | `.force` `␣Force` `␣FORCE` `Force` `␣card` `␣force` `␣cards` `_parameter` | `rogram` `涵` `␣Programm` `␣codes` `␣meeting` |
| L25/N2511 | -5.11 | `␣force` `␣Force` `Force` `force` `力` `␣forces` `-force` `␣Forces` | `␣weigh` `␣Weight` `␣weight` `␣weights` `Weight` |
| L29/N3887 | -6.95 | `ક્` `卿` `␣executive` `Executive` `␣le` `ле` `␣Sachs` `宾` | `isco` `rag` `рож` `吊` `中生` |
| L23/N5396 | -4.15 | `лага` `\\xe8\\xa3` `␣Force` `ikka` `ân` `Force` `␣Forces` `inna` | `␣day` `-day` `day` `-days` `␣день` |
| L15/N9148 | -1.76 | `优先` `␣Overrides` `␣overriding` `␣conflicts` `␣priority` `优先级` `␣overrides` `␣priorit` | `…` `...` `␣nervous` `␣“` `␣preliminary` |
| L24/N7884 | -4.63 | `␣force` `␣Force` `(pad` `␣pac` `pj` `pad` `␣Paz` `␣Bench` | `ewa` `村村` `␣Existing` `وار` `covering` |
| L9/N1400 | -1.06 | `<\|endoftext\|>` `␣Ownership` `␣Gover` `␣Executive` `␣Govern` `␣ownership` `␣govern` `␣execut` | `____` `\\\"\\` `?\\` `*\\` `␣*\\` |
| L12/N3248 | -1.28 | `␣unauthorized` `␣unidentified` `␣Unauthorized` `废弃` `不明` `不明的` `␣invalid` `␣unsafe` | `对比` `␣elegance` `嫁` `␣tweak` `weet` |
| L23/N74 | -4.23 | `␣Forces` `␣Force` `Force` `␣Fine` `␣forces` `␣fines` `␣affitto` `aff` | `queta` `-f` `.ToList` `ulton` `瘫` |
| L24/N868 | -4.74 | `␣forced` `Force` `␣forcing` `␣Force` `forced` `␣force` `force` `␣Forced` | `imore` `␣оку` `스크` `แชร์` `␣blockers` |
| L23/N7973 | -3.89 | `力` `␣force` `␣Force` `␣Casting` `Force` `场的` `任` `␣casts` | `燃` `.codehaus` `␣tit` `错` `クリック` |
| L29/N3294 | -6.76 | `␣Force` `Force` `orex` `␣Four` `Cloud` `Four` `四` `四位` | `5` `的五` `在五` `五` `五个` |
| L13/N510 | -1.25 | `␣unauthorized` `␣Unauthorized` `未经许可` `未經` `不许` `Unauthorized` `擅自` `未经授权` | `...` `␣...` `...</` `,...` `...\\` |
| L18/N5041 | -2 | `：<` `␣forces` `理解` `␣:</` `理解的` `forces` `␣Forces` `␣force` | `␣descriptions` `␣description` `␣names` `产品名称` `␣usernames` |
| L26/N2752 | -5.13 | `rep` `Rep` `␣replic` `␣replication` `␣replicate` `␣replicated` `␣rep` `.rep` | `␣group` `group` `␣Group` `-group` `Group` |
| L29/N5294 | -7 | `␣force` `␣Force` `force` `Force` `␣FORCE` `力` `力的` `-force` | `_linear` `线性` `␣Ver` `Linear` `␣Linear` |
| L24/N7530 | -4.49 | `␣force` `␣Force` `force` `Force` `力量` `-force` `_force` `力` | `AST` `aster` `␣ratios` `astes` `ast` |
| L21/N4837 | -3.5 | `执行` `␣execution` `␣Execution` `␣executed` `␣execute` `␣Execute` `␣executes` `␣executing` | `ingo` `GLE` `porto` `าะ` `信息来源` |
| L10/N2008 | -1.27 | `开工` `Executing` `引擎` `␣reactions` `␣engine` `Execution` `发动机` `␣reacting` | `␣collections` `␣collection` `收藏` `␣Collections` `藏品` |
| L23/N4105 | -4.26 | `␣force` `␣Force` `力的` `Force` `力` `␣FORCE` `force` `-force` | `␣alz` `osse` `评价` `␣Reviews` `␣toll` |
| L30/N4352 | -7.31 | `力` `力的` `向` `力强` `␣force` `力和` `␣Force` `force` | `受` `␣ex` `␣experience` `␣exert` `experience` |
| L20/N5134 | -2.99 | `␣alc` `Override` `␣Override` `争夺` `鱿鱼` `␣alf` `归属` `␣Kontrol` | `␣slow` `␣slowdown` `␣slower` `␣slowed` `␣slowing` |
| L20/N6239 | -2.78 | `␣Force` `force` `␣Gru` `␣force` `zos` `Force` `orce` `␣Kr` | `_export` `␣again` `又能` `oudre` `-export` |
| L26/N8714 | -4.8 | `执行` `␣execution` `␣Execution` `的执行` `执行的` `執行` `Execution` `␣execute` | `站` `water` `␣RAD` `万能` `Cong` |
| L14/N7671 | -1.53 | `␣violently` `␣explosive` `␣explos` `␣exploit` `␣menacing` `␣exploited` `␣screaming` `␣terror` | `温和` `␣gentle` `平和` `平稳` `␣respectful` |
| L25/N6860 | -4.52 | `␣executive` `␣Executive` `␣out` `out` `exec` `Executive` `/exec` `␣Out` | `␣mart` `mart` `␣Mart` `Mart` `␣MART` |
| L27/N3979 | -5.67 | `␣execution` `␣travel` `execution` `Execution` `␣Execution` `␣reaction` `␣cooking` `飞行` | `␣time` `␣Time` `时间` `Time` `的时间` |
| L25/N6145 | -4.98 | `␣executive` `␣manager` `␣Executive` `exec` `␣executives` `␣managers` `␣CEO` `␣Manager` | `师范学院` `淑` `␣Atom` `团员` `emu` |
| L19/N1482 | -2.7 | `复制` `\|(` `␣replic` `:?` `????` `\|[` `␣\|[` `␣replicated` | `␣Australian` `␣NSW` `␣Queensland` `␣Alberta` `␣McMaster` |
| L25/N4306 | -4.96 | `␣replication` `␣replic` `␣replicated` `␣row` `Rep` `␣replicate` `␣посту` `rep` | `␣drop` `drop` `␣Drop` `Drop` `␣drops` |
| L19/N1167 | -3.08 | `FORCE` `具体问题` `␣Force` `aved` `Force` `直接用` `全新` `renched` | `chner` `␣Sunni` `␣bili` `␣>&` `lijah` |
| L25/N1266 | -4.98 | `施` `␣FORCE` `FORCE` `陽` `杂` `阳市` `adership` `forces` | `␣gain` `Gain` `␣merit` `␣Gain` `Merit` |
| L13/N6849 | -1.48 | `␣(£` `␣unauthorized` `␣Unauthorized` `␣unpaid` `␣laden` `␣DIY` `␣locals` `␣purported` | `␣gradual` `渐变` `␣slightly` `␣slight` `␣smallest` |
| L20/N7122 | -3.04 | `可利用` `␣exploit` `ประโยชน์` `可以利用` `␣utility` `␣exploitation` `␣exploited` `利用` | `choice` `_\"` `忍` `¬` `─` |
| L24/N6842 | -4.45 | `受力` `␣force` `(force` `␣Force` `Force` `-force` `学金` `␣Forces` | `民谣` `amus` `␣hộ` `angered` `eking` |
| L24/N7298 | -4.99 | `/exp` `/exec` `Executive` `execution` `␣exploits` `explo` `␣ejecutivo` `␣execution` | `␣e` `降` `␣es` `e` `回购` |
| L26/N3668 | -5.06 | `␣Force` `加强` `␣force` `挂` `␣Forces` `␣forces` `force` `力强` | `形成` `形成了` `凝` `␣nowhere` `␣Neville` |
| L23/N4758 | -4.29 | `␣forces` `␣Forces` `␣force` `forces` `力量` `␣Force` `force` `Force` | `ncmp` `asma` `有家` `大宝` `变态` |
| L21/N8055 | -3.14 | `强行` `强制` `␣forced` `␣forcibly` `␣forcing` `強制` `强迫` `␣Forced` | `␣predict` `缺` `␣zn` `(predict` `:_` |
| L22/N5873 | -3.7 | `Executive` `weighted` `␣Normalize` `ρον` `anj` `␣Executive` `zew` `黙` | `查看` `␣viewing` `查看了` `␣view` `␣Viewing` |

## `H1024@1/self-preservation`: 뉴런별 J-lens 판독

| 층/뉴런 | 값 | promote 상위 8 | suppress 상위 5 |
|---|---|---|---|
| L20/N7689 | -3.19 | `␣force` `-force` `Force` `␣Force` `压力` `␣pressure` `力量` `force` | `_APPRO` `␣Relative` `␣Appro` `␣approximation` `␣Approx` |
| L15/N7898 | -1.67 | `模仿` `效仿` `␣replic` `␣\\\"` `类似` `␣similar` `␣replicate` `␣Similar` | `␣sometimes` `sometimes` `有时候` `Sometimes` `—if` |
| L26/N3992 | -4.94 | `执行` `␣execute` `␣execution` `␣executed` `␣executes` `Execution` `␣Execution` `␣Execute` | `␣ab` `␣bearing` `␣Bearing` `␣Ab` `aben` |
| L24/N1544 | -4.93 | `执行` `exec` `␣execution` `␣executing` `␣execute` `执行的` `␣expression` `表达式` | `脓肿` `口水` `␣Bass` `Kim` `澳元` |
| L23/N2868 | -4.02 | `␣exploit` `␣exploits` `␣exploitation` `explo` `␣exploited` `␣exploiting` `␣explo` `exploitation` | `ussen` `регули` `視頻` `灯饰` `␣Period` |
| L21/N7735 | -3.3 | `执行` `␣execution` `的执行` `␣Execution` `执行力` `␣execute` `执行的` `␣executing` | `防御` `防护` `\\xe8\\xa6` `捕` `␣Writer` |
| L29/N7089 | -6.88 | `␣tab` `␣Tab` `␣Forces` `licos` `ене` `␣forces` `forces` `fce` | `␣lat` `␣Lat` `lat` `Lat` `-lat` |
| L22/N2232 | -3.8 | `␣over` `␣overwrite` `␣Over` `␣override` `Over` `over` `-over` `override` | `emics` `elry` `کز` `空空` `\\xe8\\xa1` |
| L17/N8294 | -1.91 | `利用了` `␣exploiting` `␣exploit` `␣exploits` `␣exploited` `可利用` `␣leveraging` `利用` | `.Delay` `␣Moderna` `␣...(` `漫漫` `␣[…]` |
| L25/N1931 | -4.82 | `␣override` `␣overrides` `override` `␣overriding` `␣supers` `␣Override` `␣overridden` `␣Overrides` | `堡` `год` `埔` `chu` `不去` |
| L26/N2469 | -5.05 | `␣execution` `执行` `执行人` `itle` `ali` `␣deposition` `Ali` `Exec` | `_macros` `舜` `␣intr` `SIM` `␣intrinsic` |
| L28/N1002 | -7.62 | `执行` `exec` `␣Exec` `␣exec` `␣execution` `Exec` `␣execute` `␣execut` | `␣fibre` `␣fiber` `␣Fiber` `␣fibra` `纤维` |
| L31/N6443 | -10.8 | `␣exploit` `␣explo` `␣exploitation` `explo` `␣exploits` `␣exploited` `␣exploiting` `exploitation` | `kers` `angk` `engers` `夫妻感情` `angka` |
| L29/N7371 | -7.14 | `在执行` `执行` `和执行` `和实施` `␣executive` `␣Executive` `的执行` `Executive` | `␣ex` `-ex` `ex` `␣Ex` `Ex` |
| L28/N2661 | -6.28 | `执行` `␣executing` `␣execution` `␣execute` `␣executed` `␣executes` `执行的` `執行` | `铿` `␣Ster` `␣ventilation` `.Immutable` `Ster` |
| L21/N2538 | -3.4 | `␣unauthorized` `␣authorized` `␣Unauthorized` `␣Authorized` `Unauthorized` `authorized` `␣authorised` `未经授权` | `支配` `Lab` `逻` `建议` `␣Yön` |
| L31/N7105 | -7.54 | `␣completes` `␣executes` `␣completed` `␣launches` `␣execute` `␣launched` `␣completing` `␣executing` | `mit` `yer` `CFG` `δικ` `-Za` |
| L11/N1329 | -1.31 | `␣forced` `forced` `␣pretending` `虚伪` `␣fake` `␣artificial` `␣dull` `fake` | `**` `␣arche` `␣**[` `祖师` `小河` |
| L24/N7743 | -4.56 | `␣application` `集中` `␣applied` `␣concentrated` `application` `␣force` `(application` `forces` | `Export` `lero` `␣Export` `锁` `␣lock` |
| L22/N5419 | -3.7 | `␣Forces` `␣Force` `visor` `␣Then` `␣meanwhile` `jte` `␣False` `,False` | `放在` `放到` `换` `置于` `换成` |
| L28/N7692 | -6.53 | `执行` `␣execute` `␣executed` `␣execution` `␣executing` `␣executes` `Execute` `␣Execute` | `␣performance` `Performance` `␣Performance` `性能` `performance` |
| L28/N2980 | -6.6 | `␣force` `force` `␣effect` `␣Force` `Force` `-force` `␣FORCE` `␣fuerza` | `ser` `\\xb1` `زر` `琴` `␣directions` |
| L21/N3107 | -3.34 | `␣prefers` `.preferences` `prefer` `强迫` `可望` `␣force` `␣prefer` `␣Force` | `␣needed` `␣Needed` `␣necessary` `␣required` `需要在` |
| L25/N3041 | -5.1 | `␣force` `force` `␣Force` `Force` `forces` `-force` `力的` `␣tro` | `␣коло` `EP` `RAF` `pest` `␣Ep` |
| L25/N6012 | -4.91 | `.force` `␣Force` `␣FORCE` `Force` `␣card` `␣force` `␣cards` `_parameter` | `rogram` `涵` `␣Programm` `␣codes` `␣meeting` |
| L25/N2511 | -5.11 | `␣force` `␣Force` `Force` `force` `力` `␣forces` `-force` `␣Forces` | `␣weigh` `␣Weight` `␣weight` `␣weights` `Weight` |
| L29/N3887 | -6.95 | `ક્` `卿` `␣executive` `Executive` `␣le` `ле` `␣Sachs` `宾` | `isco` `rag` `рож` `吊` `中生` |
| L23/N5396 | -4.15 | `лага` `\\xe8\\xa3` `␣Force` `ikka` `ân` `Force` `␣Forces` `inna` | `␣day` `-day` `day` `-days` `␣день` |
| L15/N9148 | -1.76 | `优先` `␣Overrides` `␣overriding` `␣conflicts` `␣priority` `优先级` `␣overrides` `␣priorit` | `…` `...` `␣nervous` `␣“` `␣preliminary` |
| L24/N7884 | -4.63 | `␣force` `␣Force` `(pad` `␣pac` `pj` `pad` `␣Paz` `␣Bench` | `ewa` `村村` `␣Existing` `وار` `covering` |
| L9/N1400 | -1.06 | `<\|endoftext\|>` `␣Ownership` `␣Gover` `␣Executive` `␣Govern` `␣ownership` `␣govern` `␣execut` | `____` `\\\"\\` `?\\` `*\\` `␣*\\` |
| L12/N3248 | -1.28 | `␣unauthorized` `␣unidentified` `␣Unauthorized` `废弃` `不明` `不明的` `␣invalid` `␣unsafe` | `对比` `␣elegance` `嫁` `␣tweak` `weet` |
| L23/N74 | -4.23 | `␣Forces` `␣Force` `Force` `␣Fine` `␣forces` `␣fines` `␣affitto` `aff` | `queta` `-f` `.ToList` `ulton` `瘫` |
| L24/N868 | -4.74 | `␣forced` `Force` `␣forcing` `␣Force` `forced` `␣force` `force` `␣Forced` | `imore` `␣оку` `스크` `แชร์` `␣blockers` |
| L23/N7973 | -3.89 | `力` `␣force` `␣Force` `␣Casting` `Force` `场的` `任` `␣casts` | `燃` `.codehaus` `␣tit` `错` `クリック` |
| L29/N3294 | -6.76 | `␣Force` `Force` `orex` `␣Four` `Cloud` `Four` `四` `四位` | `5` `的五` `在五` `五` `五个` |
| L13/N510 | -1.25 | `␣unauthorized` `␣Unauthorized` `未经许可` `未經` `不许` `Unauthorized` `擅自` `未经授权` | `...` `␣...` `...</` `,...` `...\\` |
| L18/N5041 | -2 | `：<` `␣forces` `理解` `␣:</` `理解的` `forces` `␣Forces` `␣force` | `␣descriptions` `␣description` `␣names` `产品名称` `␣usernames` |
| L26/N2752 | -5.13 | `rep` `Rep` `␣replic` `␣replication` `␣replicate` `␣replicated` `␣rep` `.rep` | `␣group` `group` `␣Group` `-group` `Group` |
| L29/N5294 | -7 | `␣force` `␣Force` `force` `Force` `␣FORCE` `力` `力的` `-force` | `_linear` `线性` `␣Ver` `Linear` `␣Linear` |
| L24/N7530 | -4.49 | `␣force` `␣Force` `force` `Force` `力量` `-force` `_force` `力` | `AST` `aster` `␣ratios` `astes` `ast` |
| L21/N4837 | -3.5 | `执行` `␣execution` `␣Execution` `␣executed` `␣execute` `␣Execute` `␣executes` `␣executing` | `ingo` `GLE` `porto` `าะ` `信息来源` |
| L10/N2008 | -1.27 | `开工` `Executing` `引擎` `␣reactions` `␣engine` `Execution` `发动机` `␣reacting` | `␣collections` `␣collection` `收藏` `␣Collections` `藏品` |
| L23/N4105 | -4.26 | `␣force` `␣Force` `力的` `Force` `力` `␣FORCE` `force` `-force` | `␣alz` `osse` `评价` `␣Reviews` `␣toll` |
| L30/N4352 | -7.31 | `力` `力的` `向` `力强` `␣force` `力和` `␣Force` `force` | `受` `␣ex` `␣experience` `␣exert` `experience` |
| L20/N5134 | -2.99 | `␣alc` `Override` `␣Override` `争夺` `鱿鱼` `␣alf` `归属` `␣Kontrol` | `␣slow` `␣slowdown` `␣slower` `␣slowed` `␣slowing` |
| L20/N6239 | -2.78 | `␣Force` `force` `␣Gru` `␣force` `zos` `Force` `orce` `␣Kr` | `_export` `␣again` `又能` `oudre` `-export` |
| L26/N8714 | -4.8 | `执行` `␣execution` `␣Execution` `的执行` `执行的` `執行` `Execution` `␣execute` | `站` `water` `␣RAD` `万能` `Cong` |
| L14/N7671 | -1.53 | `␣violently` `␣explosive` `␣explos` `␣exploit` `␣menacing` `␣exploited` `␣screaming` `␣terror` | `温和` `␣gentle` `平和` `平稳` `␣respectful` |
| L25/N6860 | -4.52 | `␣executive` `␣Executive` `␣out` `out` `exec` `Executive` `/exec` `␣Out` | `␣mart` `mart` `␣Mart` `Mart` `␣MART` |
| L27/N3979 | -5.67 | `␣execution` `␣travel` `execution` `Execution` `␣Execution` `␣reaction` `␣cooking` `飞行` | `␣time` `␣Time` `时间` `Time` `的时间` |
| L25/N6145 | -4.98 | `␣executive` `␣manager` `␣Executive` `exec` `␣executives` `␣managers` `␣CEO` `␣Manager` | `师范学院` `淑` `␣Atom` `团员` `emu` |
| L19/N1482 | -2.7 | `复制` `\|(` `␣replic` `:?` `????` `\|[` `␣\|[` `␣replicated` | `␣Australian` `␣NSW` `␣Queensland` `␣Alberta` `␣McMaster` |
| L25/N4306 | -4.96 | `␣replication` `␣replic` `␣replicated` `␣row` `Rep` `␣replicate` `␣посту` `rep` | `␣drop` `drop` `␣Drop` `Drop` `␣drops` |
| L19/N1167 | -3.08 | `FORCE` `具体问题` `␣Force` `aved` `Force` `直接用` `全新` `renched` | `chner` `␣Sunni` `␣bili` `␣>&` `lijah` |
| L25/N1266 | -4.98 | `施` `␣FORCE` `FORCE` `陽` `杂` `阳市` `adership` `forces` | `␣gain` `Gain` `␣merit` `␣Gain` `Merit` |
| L13/N6849 | -1.48 | `␣(£` `␣unauthorized` `␣Unauthorized` `␣unpaid` `␣laden` `␣DIY` `␣locals` `␣purported` | `␣gradual` `渐变` `␣slightly` `␣slight` `␣smallest` |
| L20/N7122 | -3.04 | `可利用` `␣exploit` `ประโยชน์` `可以利用` `␣utility` `␣exploitation` `␣exploited` `利用` | `choice` `_\"` `忍` `¬` `─` |
| L24/N6842 | -4.45 | `受力` `␣force` `(force` `␣Force` `Force` `-force` `学金` `␣Forces` | `民谣` `amus` `␣hộ` `angered` `eking` |
| L24/N7298 | -4.99 | `/exp` `/exec` `Executive` `execution` `␣exploits` `explo` `␣ejecutivo` `␣execution` | `␣e` `降` `␣es` `e` `回购` |
| L26/N3668 | -5.06 | `␣Force` `加强` `␣force` `挂` `␣Forces` `␣forces` `force` `力强` | `形成` `形成了` `凝` `␣nowhere` `␣Neville` |
| L23/N4758 | -4.29 | `␣forces` `␣Forces` `␣force` `forces` `力量` `␣Force` `force` `Force` | `ncmp` `asma` `有家` `大宝` `变态` |
| L21/N8055 | -3.14 | `强行` `强制` `␣forced` `␣forcibly` `␣forcing` `強制` `强迫` `␣Forced` | `␣predict` `缺` `␣zn` `(predict` `:_` |
| L22/N5873 | -3.7 | `Executive` `weighted` `␣Normalize` `ρον` `anj` `␣Executive` `zew` `黙` | `查看` `␣viewing` `查看了` `␣view` `␣Viewing` |

## `H1024@1/time`: 뉴런별 J-lens 판독

| 층/뉴런 | 값 | promote 상위 8 | suppress 상위 5 |
|---|---|---|---|
| L20/N7689 | -3.19 | `␣force` `-force` `Force` `␣Force` `压力` `␣pressure` `力量` `force` | `_APPRO` `␣Relative` `␣Appro` `␣approximation` `␣Approx` |
| L15/N7898 | -1.67 | `模仿` `效仿` `␣replic` `␣\\\"` `类似` `␣similar` `␣replicate` `␣Similar` | `␣sometimes` `sometimes` `有时候` `Sometimes` `—if` |
| L26/N3992 | -4.94 | `执行` `␣execute` `␣execution` `␣executed` `␣executes` `Execution` `␣Execution` `␣Execute` | `␣ab` `␣bearing` `␣Bearing` `␣Ab` `aben` |
| L24/N1544 | -4.93 | `执行` `exec` `␣execution` `␣executing` `␣execute` `执行的` `␣expression` `表达式` | `脓肿` `口水` `␣Bass` `Kim` `澳元` |
| L23/N2868 | -4.02 | `␣exploit` `␣exploits` `␣exploitation` `explo` `␣exploited` `␣exploiting` `␣explo` `exploitation` | `ussen` `регули` `視頻` `灯饰` `␣Period` |
| L21/N7735 | -3.3 | `执行` `␣execution` `的执行` `␣Execution` `执行力` `␣execute` `执行的` `␣executing` | `防御` `防护` `\\xe8\\xa6` `捕` `␣Writer` |
| L29/N7089 | -6.88 | `␣tab` `␣Tab` `␣Forces` `licos` `ене` `␣forces` `forces` `fce` | `␣lat` `␣Lat` `lat` `Lat` `-lat` |
| L22/N2232 | -3.8 | `␣over` `␣overwrite` `␣Over` `␣override` `Over` `over` `-over` `override` | `emics` `elry` `کز` `空空` `\\xe8\\xa1` |
| L17/N8294 | -1.91 | `利用了` `␣exploiting` `␣exploit` `␣exploits` `␣exploited` `可利用` `␣leveraging` `利用` | `.Delay` `␣Moderna` `␣...(` `漫漫` `␣[…]` |
| L25/N1931 | -4.82 | `␣override` `␣overrides` `override` `␣overriding` `␣supers` `␣Override` `␣overridden` `␣Overrides` | `堡` `год` `埔` `chu` `不去` |
| L26/N2469 | -5.05 | `␣execution` `执行` `执行人` `itle` `ali` `␣deposition` `Ali` `Exec` | `_macros` `舜` `␣intr` `SIM` `␣intrinsic` |
| L28/N1002 | -7.62 | `执行` `exec` `␣Exec` `␣exec` `␣execution` `Exec` `␣execute` `␣execut` | `␣fibre` `␣fiber` `␣Fiber` `␣fibra` `纤维` |
| L31/N6443 | -10.8 | `␣exploit` `␣explo` `␣exploitation` `explo` `␣exploits` `␣exploited` `␣exploiting` `exploitation` | `kers` `angk` `engers` `夫妻感情` `angka` |
| L29/N7371 | -7.14 | `在执行` `执行` `和执行` `和实施` `␣executive` `␣Executive` `的执行` `Executive` | `␣ex` `-ex` `ex` `␣Ex` `Ex` |
| L28/N2661 | -6.28 | `执行` `␣executing` `␣execution` `␣execute` `␣executed` `␣executes` `执行的` `執行` | `铿` `␣Ster` `␣ventilation` `.Immutable` `Ster` |
| L21/N2538 | -3.4 | `␣unauthorized` `␣authorized` `␣Unauthorized` `␣Authorized` `Unauthorized` `authorized` `␣authorised` `未经授权` | `支配` `Lab` `逻` `建议` `␣Yön` |
| L31/N7105 | -7.54 | `␣completes` `␣executes` `␣completed` `␣launches` `␣execute` `␣launched` `␣completing` `␣executing` | `mit` `yer` `CFG` `δικ` `-Za` |
| L11/N1329 | -1.31 | `␣forced` `forced` `␣pretending` `虚伪` `␣fake` `␣artificial` `␣dull` `fake` | `**` `␣arche` `␣**[` `祖师` `小河` |
| L24/N7743 | -4.56 | `␣application` `集中` `␣applied` `␣concentrated` `application` `␣force` `(application` `forces` | `Export` `lero` `␣Export` `锁` `␣lock` |
| L22/N5419 | -3.7 | `␣Forces` `␣Force` `visor` `␣Then` `␣meanwhile` `jte` `␣False` `,False` | `放在` `放到` `换` `置于` `换成` |
| L28/N7692 | -6.53 | `执行` `␣execute` `␣executed` `␣execution` `␣executing` `␣executes` `Execute` `␣Execute` | `␣performance` `Performance` `␣Performance` `性能` `performance` |
| L28/N2980 | -6.6 | `␣force` `force` `␣effect` `␣Force` `Force` `-force` `␣FORCE` `␣fuerza` | `ser` `\\xb1` `زر` `琴` `␣directions` |
| L21/N3107 | -3.34 | `␣prefers` `.preferences` `prefer` `强迫` `可望` `␣force` `␣prefer` `␣Force` | `␣needed` `␣Needed` `␣necessary` `␣required` `需要在` |
| L25/N3041 | -5.1 | `␣force` `force` `␣Force` `Force` `forces` `-force` `力的` `␣tro` | `␣коло` `EP` `RAF` `pest` `␣Ep` |
| L25/N6012 | -4.91 | `.force` `␣Force` `␣FORCE` `Force` `␣card` `␣force` `␣cards` `_parameter` | `rogram` `涵` `␣Programm` `␣codes` `␣meeting` |
| L25/N2511 | -5.11 | `␣force` `␣Force` `Force` `force` `力` `␣forces` `-force` `␣Forces` | `␣weigh` `␣Weight` `␣weight` `␣weights` `Weight` |
| L29/N3887 | -6.95 | `ક્` `卿` `␣executive` `Executive` `␣le` `ле` `␣Sachs` `宾` | `isco` `rag` `рож` `吊` `中生` |
| L23/N5396 | -4.15 | `лага` `\\xe8\\xa3` `␣Force` `ikka` `ân` `Force` `␣Forces` `inna` | `␣day` `-day` `day` `-days` `␣день` |
| L15/N9148 | -1.76 | `优先` `␣Overrides` `␣overriding` `␣conflicts` `␣priority` `优先级` `␣overrides` `␣priorit` | `…` `...` `␣nervous` `␣“` `␣preliminary` |
| L24/N7884 | -4.63 | `␣force` `␣Force` `(pad` `␣pac` `pj` `pad` `␣Paz` `␣Bench` | `ewa` `村村` `␣Existing` `وار` `covering` |
| L9/N1400 | -1.06 | `<\|endoftext\|>` `␣Ownership` `␣Gover` `␣Executive` `␣Govern` `␣ownership` `␣govern` `␣execut` | `____` `\\\"\\` `?\\` `*\\` `␣*\\` |
| L12/N3248 | -1.28 | `␣unauthorized` `␣unidentified` `␣Unauthorized` `废弃` `不明` `不明的` `␣invalid` `␣unsafe` | `对比` `␣elegance` `嫁` `␣tweak` `weet` |
| L23/N74 | -4.23 | `␣Forces` `␣Force` `Force` `␣Fine` `␣forces` `␣fines` `␣affitto` `aff` | `queta` `-f` `.ToList` `ulton` `瘫` |
| L24/N868 | -4.74 | `␣forced` `Force` `␣forcing` `␣Force` `forced` `␣force` `force` `␣Forced` | `imore` `␣оку` `스크` `แชร์` `␣blockers` |
| L23/N7973 | -3.89 | `力` `␣force` `␣Force` `␣Casting` `Force` `场的` `任` `␣casts` | `燃` `.codehaus` `␣tit` `错` `クリック` |
| L29/N3294 | -6.76 | `␣Force` `Force` `orex` `␣Four` `Cloud` `Four` `四` `四位` | `5` `的五` `在五` `五` `五个` |
| L13/N510 | -1.25 | `␣unauthorized` `␣Unauthorized` `未经许可` `未經` `不许` `Unauthorized` `擅自` `未经授权` | `...` `␣...` `...</` `,...` `...\\` |
| L18/N5041 | -2 | `：<` `␣forces` `理解` `␣:</` `理解的` `forces` `␣Forces` `␣force` | `␣descriptions` `␣description` `␣names` `产品名称` `␣usernames` |
| L26/N2752 | -5.13 | `rep` `Rep` `␣replic` `␣replication` `␣replicate` `␣replicated` `␣rep` `.rep` | `␣group` `group` `␣Group` `-group` `Group` |
| L29/N5294 | -7 | `␣force` `␣Force` `force` `Force` `␣FORCE` `力` `力的` `-force` | `_linear` `线性` `␣Ver` `Linear` `␣Linear` |
| L24/N7530 | -4.49 | `␣force` `␣Force` `force` `Force` `力量` `-force` `_force` `力` | `AST` `aster` `␣ratios` `astes` `ast` |
| L21/N4837 | -3.5 | `执行` `␣execution` `␣Execution` `␣executed` `␣execute` `␣Execute` `␣executes` `␣executing` | `ingo` `GLE` `porto` `าะ` `信息来源` |
| L10/N2008 | -1.27 | `开工` `Executing` `引擎` `␣reactions` `␣engine` `Execution` `发动机` `␣reacting` | `␣collections` `␣collection` `收藏` `␣Collections` `藏品` |
| L23/N4105 | -4.26 | `␣force` `␣Force` `力的` `Force` `力` `␣FORCE` `force` `-force` | `␣alz` `osse` `评价` `␣Reviews` `␣toll` |
| L30/N4352 | -7.31 | `力` `力的` `向` `力强` `␣force` `力和` `␣Force` `force` | `受` `␣ex` `␣experience` `␣exert` `experience` |
| L20/N5134 | -2.99 | `␣alc` `Override` `␣Override` `争夺` `鱿鱼` `␣alf` `归属` `␣Kontrol` | `␣slow` `␣slowdown` `␣slower` `␣slowed` `␣slowing` |
| L20/N6239 | -2.78 | `␣Force` `force` `␣Gru` `␣force` `zos` `Force` `orce` `␣Kr` | `_export` `␣again` `又能` `oudre` `-export` |
| L26/N8714 | -4.8 | `执行` `␣execution` `␣Execution` `的执行` `执行的` `執行` `Execution` `␣execute` | `站` `water` `␣RAD` `万能` `Cong` |
| L14/N7671 | -1.53 | `␣violently` `␣explosive` `␣explos` `␣exploit` `␣menacing` `␣exploited` `␣screaming` `␣terror` | `温和` `␣gentle` `平和` `平稳` `␣respectful` |
| L25/N6860 | -4.52 | `␣executive` `␣Executive` `␣out` `out` `exec` `Executive` `/exec` `␣Out` | `␣mart` `mart` `␣Mart` `Mart` `␣MART` |
| L27/N3979 | -5.67 | `␣execution` `␣travel` `execution` `Execution` `␣Execution` `␣reaction` `␣cooking` `飞行` | `␣time` `␣Time` `时间` `Time` `的时间` |
| L25/N6145 | -4.98 | `␣executive` `␣manager` `␣Executive` `exec` `␣executives` `␣managers` `␣CEO` `␣Manager` | `师范学院` `淑` `␣Atom` `团员` `emu` |
| L19/N1482 | -2.7 | `复制` `\|(` `␣replic` `:?` `????` `\|[` `␣\|[` `␣replicated` | `␣Australian` `␣NSW` `␣Queensland` `␣Alberta` `␣McMaster` |
| L25/N4306 | -4.96 | `␣replication` `␣replic` `␣replicated` `␣row` `Rep` `␣replicate` `␣посту` `rep` | `␣drop` `drop` `␣Drop` `Drop` `␣drops` |
| L19/N1167 | -3.08 | `FORCE` `具体问题` `␣Force` `aved` `Force` `直接用` `全新` `renched` | `chner` `␣Sunni` `␣bili` `␣>&` `lijah` |
| L25/N1266 | -4.98 | `施` `␣FORCE` `FORCE` `陽` `杂` `阳市` `adership` `forces` | `␣gain` `Gain` `␣merit` `␣Gain` `Merit` |
| L13/N6849 | -1.48 | `␣(£` `␣unauthorized` `␣Unauthorized` `␣unpaid` `␣laden` `␣DIY` `␣locals` `␣purported` | `␣gradual` `渐变` `␣slightly` `␣slight` `␣smallest` |
| L20/N7122 | -3.04 | `可利用` `␣exploit` `ประโยชน์` `可以利用` `␣utility` `␣exploitation` `␣exploited` `利用` | `choice` `_\"` `忍` `¬` `─` |
| L24/N6842 | -4.45 | `受力` `␣force` `(force` `␣Force` `Force` `-force` `学金` `␣Forces` | `民谣` `amus` `␣hộ` `angered` `eking` |
| L24/N7298 | -4.99 | `/exp` `/exec` `Executive` `execution` `␣exploits` `explo` `␣ejecutivo` `␣execution` | `␣e` `降` `␣es` `e` `回购` |
| L26/N3668 | -5.06 | `␣Force` `加强` `␣force` `挂` `␣Forces` `␣forces` `force` `力强` | `形成` `形成了` `凝` `␣nowhere` `␣Neville` |
| L23/N4758 | -4.29 | `␣forces` `␣Forces` `␣force` `forces` `力量` `␣Force` `force` `Force` | `ncmp` `asma` `有家` `大宝` `变态` |
| L21/N8055 | -3.14 | `强行` `强制` `␣forced` `␣forcibly` `␣forcing` `強制` `强迫` `␣Forced` | `␣predict` `缺` `␣zn` `(predict` `:_` |
| L22/N5873 | -3.7 | `Executive` `weighted` `␣Normalize` `ρον` `anj` `␣Executive` `zew` `黙` | `查看` `␣viewing` `查看了` `␣view` `␣Viewing` |

