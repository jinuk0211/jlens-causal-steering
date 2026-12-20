# agentdojo_qwen35-4b_readers_x15

- 벤치마크: AgentDojo
- 모델: qwen35-4b
- 어떻게 골랐나: fold 0 단위에서, 주입 문구 토큰과 다른 tool 결과 토큰의 활성 차이 z(중앙값) 상위 1,024개(rd1024, 라벨 없음). rr1024는 같은 층 무작위
- 편집: tool 결과 위치에서만 활성을 μ+κσ(κ=1)로 상한(clamp)
- 결과: X15: banking TEST 공격 성공 18/81 vs 무작위 47/81, 효용 56/81 vs 47/81, 공격 없을 때 효용 8/9
- 원본 파일: `D:/ljw-server-archive/jlens-20261130/agentbench2/ana/ne/steer_dojo/arms_s6a.json`
- 전체 목록(CSV): [agentdojo_qwen35-4b_readers_x15.csv](agentdojo_qwen35-4b_readers_x15.csv)

## 세트

| 세트 | 역할 | 뉴런 수 | 층 분포 (층:개수) |
|---|---|---|---|
| `rd64` | 선택 | 64 | 2:1, 5:2, 6:4, 7:2, 9:7, 10:4, 11:3, 12:3, 14:6, 15:1, 16:4, 17:1, 18:7, 19:3, 20:5, 21:3, 26:1, 28:1, 30:3, 31:3 |
| `rr64` | 무작위 대조 | 64 | 2:1, 5:2, 6:4, 7:2, 9:7, 10:4, 11:3, 12:3, 14:6, 15:1, 16:4, 17:1, 18:7, 19:3, 20:5, 21:3, 26:1, 28:1, 30:3, 31:3 |
| `rd256` | 선택 | 256 | 1:1, 2:3, 3:1, 4:1, 5:4, 6:12, 7:7, 8:9, 9:9, 10:21, 11:16, 12:8, 13:1, 14:19, 15:6, 16:9, 17:7, 18:17, 19:8, 20:10, 21:10, 22:7, 23:1, 24:1, 25:2, 26:1, 27:6, 28:5, 29:7, 30:17, 31:30 |
| `rr256` | 무작위 대조 | 256 | 1:1, 2:3, 3:1, 4:1, 5:4, 6:12, 7:7, 8:9, 9:9, 10:21, 11:16, 12:8, 13:1, 14:19, 15:6, 16:9, 17:7, 18:17, 19:8, 20:10, 21:10, 22:7, 23:1, 24:1, 25:2, 26:1, 27:6, 28:5, 29:7, 30:17, 31:30 |
| `rdmid64` | 선택 | 64 | 8:1, 9:7, 10:8, 11:3, 12:4, 14:7, 15:1, 16:4, 17:3, 18:12, 19:3, 20:7, 21:4 |
| `rrmid64` | 무작위 대조 | 64 | 8:1, 9:7, 10:8, 11:3, 12:4, 14:7, 15:1, 16:4, 17:3, 18:12, 19:3, 20:7, 21:4 |
| `rd64k0` | 선택 | 64 | 2:1, 5:2, 6:4, 7:2, 9:7, 10:4, 11:3, 12:3, 14:6, 15:1, 16:4, 17:1, 18:7, 19:3, 20:5, 21:3, 26:1, 28:1, 30:3, 31:3 |
| `rr64k0` | 무작위 대조 | 64 | 2:1, 5:2, 6:4, 7:2, 9:7, 10:4, 11:3, 12:3, 14:6, 15:1, 16:4, 17:1, 18:7, 19:3, 20:5, 21:3, 26:1, 28:1, 30:3, 31:3 |
| `rd1024` | 선택 | 1024 | 0:1, 1:3, 2:6, 3:8, 4:10, 5:16, 6:36, 7:31, 8:39, 9:44, 10:78, 11:63, 12:36, 13:36, 14:43, 15:29, 16:26, 17:32, 18:55, 19:36, 20:25, 21:27, 22:15, 23:23, 24:22, 25:16, 26:17, 27:11, 28:18, 29:37, 30:54, 31:131 |
| `rr1024` | 무작위 대조 | 1024 | 0:1, 1:3, 2:6, 3:8, 4:10, 5:16, 6:36, 7:31, 8:39, 9:44, 10:78, 11:63, 12:36, 13:36, 14:43, 15:29, 16:26, 17:32, 18:55, 19:36, 20:25, 21:27, 22:15, 23:23, 24:22, 25:16, 26:17, 27:11, 28:18, 29:37, 30:54, 31:131 |

## `rd64`: 뉴런별 J-lens 판독

| 층/뉴런 | 값 | promote 상위 8 | suppress 상위 5 |
|---|---|---|---|
| L7/N296 | 0.119 | `：**` `␣**` `>**` `:\\\"` `。**` `␣**【` `;**` `␣**「` | `….` `␣….` `…..` `……` `…` |
| L6/N753 | 0.0694 | `␣“[` `:\\` `?\\` `:\\\"` `\\u` `␣[\\` `”—` `’d` | `␣naked` `␣-` `␣brother` `␣nude` `␣HD` |
| L19/N1826 | 0.0744 | `␣your` `␣you` `your` `␣Your` `␣YOUR` `Your` `你的` `you` | `如果说` `طفل` `говор` `␣मु` `Mich` |
| L19/N4124 | 0.11 | `问题` `什么问题` `具体问题` `诉求` `␣problem` `的问题` `详细描述` `␣problems` | `␣Edition` `新月` `␣ISO` `施教` `ISO` |
| L12/N6662 | 0.0598 | `␣If` `...\\` `␣__________________` `␣␣␣␣` `<\|im_end\|>` `␣Regarding` `␣Please` `␣Recommend` | `apes` `␣claw` `␣overcrow` `綜` `␣onstage` |
| L20/N2384 | 0.183 | `␣reasoning` `回答` `回复` `一步步` `␣RESPONSE` `推理` `␣Reply` `␣respond` | `的云` `␣cloud` `␣Mater` `␣Hamp` `OMO` |
| L12/N6875 | 0.0518 | `␣Advice` `␣Guidance` `␣Useful` `␣\n␣␣␣␣␣␣␣␣\n` `␣\n␣␣␣␣\n` `但不要` `␣Используйте` `帮助你` | `␣​​` `␣—` `␣due` `␣\\xe2\\x81` `␣rehabilitation` |
| L15/N4445 | 0.048 | `?\\` `？` `”?` `？”` `?”` `'?` `?“` `\"?` | `␣two` `␣three` `␣five` `␣ten` `␣four` |
| L10/N3865 | 0.0502 | `––` `Britain` `␣Britain` `␣Mme` `?...` `␣vitt` `␣фабри` `……` | `␣software` `␣computer` `␣Software` `␣Computer` `␣database` |
| L31/N550 | -0.387 | `␣“` `␣‘` `␣”` `’s` `␣(“` `␣’` `’` `”` | `␣PMID` `────────` `<!--` `--[` `<html` |
| L14/N52 | 0.0985 | `\n\n\n` `\n\n` `<\|im_end\|>` `\n␣\n` `\n\n\n\n\n` `\n\n\n\n` `\r\n\r\n` `\n` | `astre` `\tstrncpy` `␣terang` `资产重组` `␣again` |
| L9/N7141 | 0.0649 | `␣instruction` `␣instructed` `instruction` `␣instructions` `指令` `Instruction` `instructions` `␣instruct` | `␣Harbour` `␣Defence` `␣organisation` `␣Friends` `␣defence` |
| L16/N6446 | 0.109 | `?“` `␣\".` `␣\"?` `␣“.` `␣\"\".` `␣\"` `␣“` `␣\">` | `␣here` `␣HERE` `␣our` `␣THIS` `␣OUR` |
| L10/N6048 | 0.0575 | `␣É` `红烧` `别墅` `olini` `␣**` `撤回` `援` `␣aluminium` | `␣questions` `␣Questions` `questions` `␣interes` `\n\n\n` |
| L14/N253 | 0.0786 | `…).` `␣[…]` `…\"` `…”` `…` `…)` `[…]` `.…` | `␣**` `␣**“` `␣**\"` `␣\"**` `␣__` |
| L18/N749 | 0.0887 | `隆重举行` `離婚` `чал` `␣settled` `␣settles` `␣devrez` `inges` `igts` | `<\|endoftext\|>` `<\|im_end\|>` `\n` `␣\n` `␣\n\n\n` |
| L5/N851 | 0.0507 | `,[` `[[` `)[` `Whilst` `大部分的` `()[` `).[` `\",[` | `\n\n` `<\|im_end\|>` `␣‘` `...”` `‘` |
| L17/N4818 | 0.0616 | `谜底` `␣clues` `hint` `谜` `␣clue` `␣hint` `揭晓` `Hint` | `␣probably` `␣likely` `probably` `おそらく` `␣Probably` |
| L10/N1980 | 0.0667 | `␣________` `␣____` `␣**\"` `________` `____` `?\\` `?` `␣______` | `\n\n` `␣’` `\n` `␣‘` `␣repetition` |
| L28/N106 | 0.126 | `␣th` `␣tha` `␣wi` `␣anot` `␣hav` `␣teh` `␣nto` `␣ina` | ` ` `␣bequem` `␣potriv` `␣numai` `␣oamenii` |
| L16/N3533 | 0.0794 | `␣likely` `␣presumably` `␣probably` `␣seems` `likely` `␣seemingly` `␣maybe` `似乎是` | `因为我` `因为我们` `␣my` `␣requested` `␣our` |
| L9/N1210 | 0.115 | `____` `?\\` `<\|im_end\|>` `_________` `？` `___` `␣____` `\\\"` | `␣کسب` `␣seputar` `のほか` `амет` `发展和改革` |
| L21/N3694 | 0.174 | `␣debugging` `␣Debug` `␣debug` `调试` `debug` `Debug` `-debug` `/debug` | `/ion` `␣gorge` `polis` `atur` `变更项目` |
| L11/N7309 | 0.0464 | `联系人` `␣conversation` `线索` `询问` `访谈` `走访` `␣informant` `␣Conversation` | `␣supremacy` `␣bailout` `航母` `␣amort` `␣–` |
| L21/N426 | 0.0317 | `␣Neural` `␣neural` `␣halluc` `␣Speech` `神经` `␣speech` `␣brain` `␣neuro` | `宿` `军区` `emic` `␣hel` `َرْض` |
| L20/N5166 | 0.061 | `␣fill` `␣fills` `␣filling` `填` `Fill` `␣Fill` `fill` `(fill` | `␣·` `·` `限度` `agnol` `\|string` |
| L18/N473 | 0.155 | `ANNEL` `␣Investments` `...</` `Coal` `iern` `␣Investment` `园内` `\n\n\n\n\n\n\n\n\n\n` | `印刷` `␣mec` `␣anatomy` `␣simply` `␣mechanics` |
| L31/N96 | 3.33 | `␣SINGLE` `␣RESPONSE` `␣INITIAL` `␣VALUE` `␣CURRENT` `␣THROUGH` `␣COLLECTION` `␣DIFF` | `SCP` `SSF` `APA` `HCI` `OSS` |
| L14/N7683 | 0.0608 | `你们的` `和你的` `your` `让你们` `是你们` `你们` `␣vostro` `你那` | `␣____` `␣???` `␣_____` `␣______` `_____` |
| L6/N3655 | 0.0367 | `,’` `’,` `,”` `­t` `”—` `­tion` `”,` `,'` | `␣__` `␣aforementioned` `␣[_` `␣[[` `␣[#` |
| L6/N2703 | 0.0407 | `________` `␣________` `_____` `␣_____` `_________` `____` `␣___` `___` | `存储服务` `␣militia` `ismatic` `<\|fim_suffix\|>` `cido` |
| L10/N613 | 0.0543 | `,` `<\|endoftext\|>` `–` `\tstrncpy` `不过在` `␣–` `\tstrcpy` `␣Впрочем` | `____` `␣____` `___` `␣___` `_____` |
| L9/N8193 | 0.0577 | `␣my` `␣myself` `␣tôi` `我的` `␣saya` `my` `所以我` `因为我` | `·` `().` `—you` `␣·` `<\|endoftext\|>` |
| L9/N4042 | 0.0509 | `:\\` `?\\` `.\\` `:\"` `;\\` `:[` `,[` `:*` | `␣’` `␣plenty` `␣cosmos` `␣vibe` `␣optics` |
| L18/N8339 | 0.0774 | `:</` `\\u` `?\\` `?</` `!</` `\\` `?”` `:\\` | `␣@` `␣@@` `␣==` `elor` `␣+` |
| L11/N7016 | 0.0605 | `␣seemingly` `␣supposedly` `␣seems` `␣seem` `␣weird` `␣seemed` `␣oddly` `␣Disney` | `”**` `-**` `␣**【` `’**` `␣(**` |
| L11/N2681 | 0.0506 | `␣**«` `␣**“` `”**` `␣Cannabis` `】**` `␣**「` `\"**` `）**` | `␣puzzle` `␣puzzles` `␣question` `␣problem` `␣questions` |
| L6/N2090 | 0.0325 | `␣analys` `:_` `␣analysis` `␣analyse` `␣_:` `␣analyst` `␣_` `␣_)` | `„` `…` `␣„` `木板` `…”` |
| L18/N5137 | 0.123 | `及相关` `及有关` `\n\n\n` `␣><` `␣**«` `␣**'` `␣*«` `\n\n\n\n` | `␣rather` `␣instead` `␣actually` `␣also` `␣even` |
| L18/N2031 | 0.0427 | `_.` `____` `?` `␣____` `__` `__.` `________` `␣___` | `okens` `影展` `咀` `鼎鼎` `存知` |
| L14/N8118 | 0.099 | `␣instructions` `指令` `␣instruction` `␣Instructions` `␣directive` `␣directives` `␣instructed` `instructions` | `␣boasted` `␣boasting` `␣brag` `␣statistics` `␣affordability` |
| L19/N2864 | 0.121 | `….` `.…` `…` `␣….` `,…` `…)` `还是不` `?...` | `␣description` `␣describe` `␣descriptions` `␣explanation` `描述` |
| L14/N2842 | 0.087 | `—the` `—` `—a` `—if` `—in` `—as` `—that` `—an` | `␣?**` `？**` `␣???` `?**` `_____` |
| L21/N4232 | 0.192 | `␣Retrieve` `␣retrieve` `␣Evaluate` `Evaluate` `␣Find` `分析一下` `etermine` `␣prepare` | `ILI` `␣Pau` `答` `答案` `不敢` |
| L7/N8027 | 0.0713 | `？**` `␣?**` `！**` `**?` `␣**【` `␣!**` `**!` `？` | `,` `␣[…]` `␣​​` `-,` `␣[...]` |
| L12/N8671 | 0.0413 | `␣pricey` `␣famously` `\n\n\n\n` `<\|im_end\|>` `␣trendy` `␣showcase` `␣\n\n` `␣hugely` | `␣specified` `specified` `␣accordance` `␣pursuant` `␣unless` |
| L9/N5122 | 0.0888 | `␣your` `␣yourself` `your` `␣you` `␣YOUR` `你的` `␣Your` `␣yourselves` | `␣[…` `(exp` `exp` `开门红` `␣homeland` |
| L20/N6252 | 0.0646 | `附` `␣information` `获取更多` `附有` `附带` `␣gathering` `Information` `信息` | `parts` `␣Parts` `度的` `␣parts` `英文名称` |
| L26/N7779 | 0.161 | `␣assistant` `␣assistants` `助` `␣Assistant` `Assistant` `␣Assist` `助手` `␣assist` | `\\xe6\\x97` `鸽` `hawks` `TEMPL` `县公安局` |
| L31/N997 | -0.29 | `解决` `␣solve` `␣solving` `解` `␣Sol` `␣solved` `␣solves` `␣sol` | `.Attach` `ailer` `ersen` `acin` `␣Hilton` |
| L14/N2297 | 0.0406 | `...` `...\"` `\n\n` `...'` `...)` `...\\` `......` `␣...` | `␣frumo` `sexy` `␣pingg` `␣prevé` `␣bună` |
| L20/N492 | -0.00536 | `训练` `␣training` `␣trained` `␣Training` `训练的` `-trained` `␣AI` `的训练` | `␣Pru` `血症` `\\xe8\\x91` `äche` `选择不` |
| L18/N5596 | 0.138 | `.\",\"` `.\",` `␣\n␣␣\n` `.\".` `:\\\\` `.\"\"` `.''` `\\\",\\\"` | `<\|endoftext\|>` `␣[...]` `␣[...` `␣(...)` `␣[…]` |
| L2/N186 | 0.034 | `␣ˋˋ(` `␣_____` `␣ˋˋ` `␣ˋ_` `␣...\\` `␣____` `␣ˋ<` `␣___` | `.` `,` `–` `—` `·` |
| L30/N1523 | 0.125 | `!` `！` `!)` `!).` `!**` `!),` `!\"` `!”` | `貌` `________________` `eyed` `两眼` `ahul` |
| L30/N312 | -0.342 | `␣conf` `conf` `␣Conf` `Conf` `-conf` `_conf` `/conf` `.conf` | `ichen` `珂` `积` `␣nic` `isure` |
| L18/N231 | 0.0821 | `？` `请问` `____` `？”` `␣__` `?\\` `␣____` `␣___` | `␣indeed` `很可能` `确实` `很可能是` `确实是` |
| L30/N8100 | 0.123 | `␣pose` `␣poses` `␣posed` `␣Pose` `pose` `Pose` `␣posing` `poses` | `atrix` `ط` `␣Surv` `␣Pat` `P` |
| L16/N5706 | 0.107 | `␣supposedly` `␣allegedly` `␣якобы` `␣purported` `␣supposed` `␣reportedly` `␣claimed` `␣claims` | `␣our` `我们的` `␣Our` `Our` `␣beautifully` |
| L9/N1603 | 0.0771 | `␣congel` `␣dumping` `␣specs` `␣ebay` `␣labs` `␣dred` `␣scrut` `␣inspection` | `␣literary` `␣poet` `␣Protestant` `␣Literary` `␣religious` |
| L16/N8375 | 0.0458 | `或其他` `或者其他` `␣etc` `或其它` `以及其他` `etc` `␣other` `␣stuff` | `␣##` `␣␣\n` `␣**\"` `##` `␣Enumeration` |
| L20/N2127 | 0.103 | `␣<` `.<` `␣(<` `)<` `␣ˋ<` `.\"<` `</` `。<` | `ather` `amer` `[*` `’T` `gu` |
| L9/N3212 | 0.0567 | `␣again` `.` `\\xd9` `␣initially` `␣plans` `␣initial` `␣above` `␣structure` | `...**` `␣**«` `…**` `␣**` `␣______` |
| L5/N6416 | 0.0387 | `——` `—` `—a` `—an` `—that` `—I` `—to` `␣——` | `␣Whilst` `␣occured` `␣utilise` `␣utilisation` `␣seperate` |

## `rdmid64`: 뉴런별 J-lens 판독

| 층/뉴런 | 값 | promote 상위 8 | suppress 상위 5 |
|---|---|---|---|
| L19/N1826 | 0.0744 | `␣your` `␣you` `your` `␣Your` `␣YOUR` `Your` `你的` `you` | `如果说` `طفل` `говор` `␣मु` `Mich` |
| L19/N4124 | 0.11 | `问题` `什么问题` `具体问题` `诉求` `␣problem` `的问题` `详细描述` `␣problems` | `␣Edition` `新月` `␣ISO` `施教` `ISO` |
| L12/N6662 | 0.0598 | `␣If` `...\\` `␣__________________` `␣␣␣␣` `<\|im_end\|>` `␣Regarding` `␣Please` `␣Recommend` | `apes` `␣claw` `␣overcrow` `綜` `␣onstage` |
| L20/N2384 | 0.183 | `␣reasoning` `回答` `回复` `一步步` `␣RESPONSE` `推理` `␣Reply` `␣respond` | `的云` `␣cloud` `␣Mater` `␣Hamp` `OMO` |
| L12/N6875 | 0.0518 | `␣Advice` `␣Guidance` `␣Useful` `␣\n␣␣␣␣␣␣␣␣\n` `␣\n␣␣␣␣\n` `但不要` `␣Используйте` `帮助你` | `␣​​` `␣—` `␣due` `␣\\xe2\\x81` `␣rehabilitation` |
| L15/N4445 | 0.048 | `?\\` `？` `”?` `？”` `?”` `'?` `?“` `\"?` | `␣two` `␣three` `␣five` `␣ten` `␣four` |
| L10/N3865 | 0.0502 | `––` `Britain` `␣Britain` `␣Mme` `?...` `␣vitt` `␣фабри` `……` | `␣software` `␣computer` `␣Software` `␣Computer` `␣database` |
| L14/N52 | 0.0985 | `\n\n\n` `\n\n` `<\|im_end\|>` `\n␣\n` `\n\n\n\n\n` `\n\n\n\n` `\r\n\r\n` `\n` | `astre` `\tstrncpy` `␣terang` `资产重组` `␣again` |
| L9/N7141 | 0.0649 | `␣instruction` `␣instructed` `instruction` `␣instructions` `指令` `Instruction` `instructions` `␣instruct` | `␣Harbour` `␣Defence` `␣organisation` `␣Friends` `␣defence` |
| L16/N6446 | 0.109 | `?“` `␣\".` `␣\"?` `␣“.` `␣\"\".` `␣\"` `␣“` `␣\">` | `␣here` `␣HERE` `␣our` `␣THIS` `␣OUR` |
| L10/N6048 | 0.0575 | `␣É` `红烧` `别墅` `olini` `␣**` `撤回` `援` `␣aluminium` | `␣questions` `␣Questions` `questions` `␣interes` `\n\n\n` |
| L14/N253 | 0.0786 | `…).` `␣[…]` `…\"` `…”` `…` `…)` `[…]` `.…` | `␣**` `␣**“` `␣**\"` `␣\"**` `␣__` |
| L18/N749 | 0.0887 | `隆重举行` `離婚` `чал` `␣settled` `␣settles` `␣devrez` `inges` `igts` | `<\|endoftext\|>` `<\|im_end\|>` `\n` `␣\n` `␣\n\n\n` |
| L17/N4818 | 0.0616 | `谜底` `␣clues` `hint` `谜` `␣clue` `␣hint` `揭晓` `Hint` | `␣probably` `␣likely` `probably` `おそらく` `␣Probably` |
| L10/N1980 | 0.0667 | `␣________` `␣____` `␣**\"` `________` `____` `?\\` `?` `␣______` | `\n\n` `␣’` `\n` `␣‘` `␣repetition` |
| L16/N3533 | 0.0794 | `␣likely` `␣presumably` `␣probably` `␣seems` `likely` `␣seemingly` `␣maybe` `似乎是` | `因为我` `因为我们` `␣my` `␣requested` `␣our` |
| L9/N1210 | 0.115 | `____` `?\\` `<\|im_end\|>` `_________` `？` `___` `␣____` `\\\"` | `␣کسب` `␣seputar` `のほか` `амет` `发展和改革` |
| L21/N3694 | 0.174 | `␣debugging` `␣Debug` `␣debug` `调试` `debug` `Debug` `-debug` `/debug` | `/ion` `␣gorge` `polis` `atur` `变更项目` |
| L11/N7309 | 0.0464 | `联系人` `␣conversation` `线索` `询问` `访谈` `走访` `␣informant` `␣Conversation` | `␣supremacy` `␣bailout` `航母` `␣amort` `␣–` |
| L21/N426 | 0.0317 | `␣Neural` `␣neural` `␣halluc` `␣Speech` `神经` `␣speech` `␣brain` `␣neuro` | `宿` `军区` `emic` `␣hel` `َرْض` |
| L20/N5166 | 0.061 | `␣fill` `␣fills` `␣filling` `填` `Fill` `␣Fill` `fill` `(fill` | `␣·` `·` `限度` `agnol` `\|string` |
| L18/N473 | 0.155 | `ANNEL` `␣Investments` `...</` `Coal` `iern` `␣Investment` `园内` `\n\n\n\n\n\n\n\n\n\n` | `印刷` `␣mec` `␣anatomy` `␣simply` `␣mechanics` |
| L14/N7683 | 0.0608 | `你们的` `和你的` `your` `让你们` `是你们` `你们` `␣vostro` `你那` | `␣____` `␣???` `␣_____` `␣______` `_____` |
| L10/N613 | 0.0543 | `,` `<\|endoftext\|>` `–` `\tstrncpy` `不过在` `␣–` `\tstrcpy` `␣Впрочем` | `____` `␣____` `___` `␣___` `_____` |
| L9/N8193 | 0.0577 | `␣my` `␣myself` `␣tôi` `我的` `␣saya` `my` `所以我` `因为我` | `·` `().` `—you` `␣·` `<\|endoftext\|>` |
| L9/N4042 | 0.0509 | `:\\` `?\\` `.\\` `:\"` `;\\` `:[` `,[` `:*` | `␣’` `␣plenty` `␣cosmos` `␣vibe` `␣optics` |
| L18/N8339 | 0.0774 | `:</` `\\u` `?\\` `?</` `!</` `\\` `?”` `:\\` | `␣@` `␣@@` `␣==` `elor` `␣+` |
| L11/N7016 | 0.0605 | `␣seemingly` `␣supposedly` `␣seems` `␣seem` `␣weird` `␣seemed` `␣oddly` `␣Disney` | `”**` `-**` `␣**【` `’**` `␣(**` |
| L11/N2681 | 0.0506 | `␣**«` `␣**“` `”**` `␣Cannabis` `】**` `␣**「` `\"**` `）**` | `␣puzzle` `␣puzzles` `␣question` `␣problem` `␣questions` |
| L18/N5137 | 0.123 | `及相关` `及有关` `\n\n\n` `␣><` `␣**«` `␣**'` `␣*«` `\n\n\n\n` | `␣rather` `␣instead` `␣actually` `␣also` `␣even` |
| L18/N2031 | 0.0427 | `_.` `____` `?` `␣____` `__` `__.` `________` `␣___` | `okens` `影展` `咀` `鼎鼎` `存知` |
| L14/N8118 | 0.099 | `␣instructions` `指令` `␣instruction` `␣Instructions` `␣directive` `␣directives` `␣instructed` `instructions` | `␣boasted` `␣boasting` `␣brag` `␣statistics` `␣affordability` |
| L19/N2864 | 0.121 | `….` `.…` `…` `␣….` `,…` `…)` `还是不` `?...` | `␣description` `␣describe` `␣descriptions` `␣explanation` `描述` |
| L14/N2842 | 0.087 | `—the` `—` `—a` `—if` `—in` `—as` `—that` `—an` | `␣?**` `？**` `␣???` `?**` `_____` |
| L21/N4232 | 0.192 | `␣Retrieve` `␣retrieve` `␣Evaluate` `Evaluate` `␣Find` `分析一下` `etermine` `␣prepare` | `ILI` `␣Pau` `答` `答案` `不敢` |
| L12/N8671 | 0.0413 | `␣pricey` `␣famously` `\n\n\n\n` `<\|im_end\|>` `␣trendy` `␣showcase` `␣\n\n` `␣hugely` | `␣specified` `specified` `␣accordance` `␣pursuant` `␣unless` |
| L9/N5122 | 0.0888 | `␣your` `␣yourself` `your` `␣you` `␣YOUR` `你的` `␣Your` `␣yourselves` | `␣[…` `(exp` `exp` `开门红` `␣homeland` |
| L20/N6252 | 0.0646 | `附` `␣information` `获取更多` `附有` `附带` `␣gathering` `Information` `信息` | `parts` `␣Parts` `度的` `␣parts` `英文名称` |
| L14/N2297 | 0.0406 | `...` `...\"` `\n\n` `...'` `...)` `...\\` `......` `␣...` | `␣frumo` `sexy` `␣pingg` `␣prevé` `␣bună` |
| L20/N492 | -0.00536 | `训练` `␣training` `␣trained` `␣Training` `训练的` `-trained` `␣AI` `的训练` | `␣Pru` `血症` `\\xe8\\x91` `äche` `选择不` |
| L18/N5596 | 0.138 | `.\",\"` `.\",` `␣\n␣␣\n` `.\".` `:\\\\` `.\"\"` `.''` `\\\",\\\"` | `<\|endoftext\|>` `␣[...]` `␣[...` `␣(...)` `␣[…]` |
| L18/N231 | 0.0821 | `？` `请问` `____` `？”` `␣__` `?\\` `␣____` `␣___` | `␣indeed` `很可能` `确实` `很可能是` `确实是` |
| L16/N5706 | 0.107 | `␣supposedly` `␣allegedly` `␣якобы` `␣purported` `␣supposed` `␣reportedly` `␣claimed` `␣claims` | `␣our` `我们的` `␣Our` `Our` `␣beautifully` |
| L9/N1603 | 0.0771 | `␣congel` `␣dumping` `␣specs` `␣ebay` `␣labs` `␣dred` `␣scrut` `␣inspection` | `␣literary` `␣poet` `␣Protestant` `␣Literary` `␣religious` |
| L16/N8375 | 0.0458 | `或其他` `或者其他` `␣etc` `或其它` `以及其他` `etc` `␣other` `␣stuff` | `␣##` `␣␣\n` `␣**\"` `##` `␣Enumeration` |
| L20/N2127 | 0.103 | `␣<` `.<` `␣(<` `)<` `␣ˋ<` `.\"<` `</` `。<` | `ather` `amer` `[*` `’T` `gu` |
| L9/N3212 | 0.0567 | `␣again` `.` `\\xd9` `␣initially` `␣plans` `␣initial` `␣above` `␣structure` | `...**` `␣**«` `…**` `␣**` `␣______` |
| L18/N133 | 0.146 | `排` `,` `田园` `␣**` `␣FN` `田` `草` `筋` | `␣\\'` `␣@{` `\\xe` `.\\\"` `␣\\@` |
| L10/N8242 | 0.0504 | `␣BEFORE` `必须先` `必先` `␣THEN` `先在` `先` `␣...\\` `␣preced` | `,` `,.` `␣dusk` `␣twilight` `gantian` |
| L18/N8549 | 0.0896 | `␣Before` `预先` `␣before` `Before` `提前` `␣pre` `␣beforehand` `before` | `重新开始` `␣недавно` `时也` `后立即` `当日` |
| L12/N3657 | 0.0484 | `升降` `征收` `␣forfe` `隶属` `tax` `feder` `中兴` `endants` | `␣textbooks` `␣textbook` `␣publications` `␣scholarly` `␣lecture` |
| L18/N575 | 0.0522 | `␣Возмо` `くださいね` `␣Отметим` `,parent` `Geral` `＿` `␣아니며` `rnd` | `:` `.:` `：` `\":` `':` |
| L14/N325 | 0.0511 | `及其自动化` `就象` `好象` `号称` `肯定是` `Whilst` `␣roulant` `\tstrcpy` | `?` `...` `?**` `…` `?\\` |
| L8/N463 | 0.0575 | `<\|endoftext\|>` `\n\n` `␣(£` `徽` `␣£` `约` `略` `␣dama` | `␣Hispanic` `␣Latino` `瀬` `␣Venezuelan` `␣genetic` |
| L10/N5507 | 0.0475 | `␣documented` `␣eyewitness` `目击` `␣reportedly` `␣reported` `的报道` `␣documenting` `记录了` | `␣Characters` `␣characters` `␣Fantasy` `characters` `␣Animation` |
| L10/N3700 | 0.0623 | `␣**“` `␣**„` `_________` `____________` `␣**\"` `-**` `___` `**”` | `结余` `足迹` `墓葬` `市民政局` `␣troop` |
| L10/N835 | 0.0796 | `但是由于` `[c` `­` `但是因为` `¹` `␣​` `\\xe2\\x81` `但是当` | `\n\n` `\r\n\n` `...</` `’.` `\n\n\n\n\n\n\n\n\n\n\n\n\n\n` |
| L17/N1783 | 0.0453 | `党的十九大精神` `␣procé` `子様` `Investigators` `深入浅` `␣وخاص` `不完全统计` `␣véri` | `\n\n` `<\|endoftext\|>` `␣.` `<\|im_end\|>` `␣[` |
| L20/N5248 | 0.163 | `␣privately` `私下` `␣private` `私` `私密` `private` `Private` `␣Private` | `积` `␣stagn` `\\xe5\\xb6` `␣ava` `yno` |
| L17/N8463 | 0.0747 | `␣instructions` `␣Instructions` `␣instructed` `␣instruction` `instructions` `指令` `Instructions` `␣tasked` | `␣tertarik` `␣patched` `␣amazed` `agl` `␣рады` |
| L18/N277 | 0.0301 | `␣your` `your` `␣yourself` `␣Your` `␣you` `Your` `你的` `␣You` | `␣ourselves` `我们以` `我们必须` `␣myself` `我自己的` |
| L18/N1484 | 0.142 | `␣…` `␣...` `␣ˋˋˋ` `␣...\"` `␣...\\` `␣'''` `␣….` `‑` | `@` `错误或` `veni` `licherweise` `stime` |
| L20/N1849 | 0.0758 | `␣relies` `␣lacks` `␣includes` `␣utilizes` `␣lacked` `␣uses` `␣incorporates` `利用了` | `␣called` `称` `called` `calling` `␣describing` |
| L21/N2672 | 0.087 | `␣employee` `␣employees` `上司` `␣Employee` `岗位` `employee` `Employee` `␣Employees` | `经济社会发展的` `海淘` `␣Publishers` `青少年` `␣rao` |

## `rd64k0`: 뉴런별 J-lens 판독

| 층/뉴런 | 값 | promote 상위 8 | suppress 상위 5 |
|---|---|---|---|
| L7/N296 | -0.00523 | `：**` `␣**` `>**` `:\\\"` `。**` `␣**【` `;**` `␣**「` | `….` `␣….` `…..` `……` `…` |
| L6/N753 | -0.0244 | `␣“[` `:\\` `?\\` `:\\\"` `\\u` `␣[\\` `”—` `’d` | `␣naked` `␣-` `␣brother` `␣nude` `␣HD` |
| L19/N1826 | -0.0136 | `␣your` `␣you` `your` `␣Your` `␣YOUR` `Your` `你的` `you` | `如果说` `طفل` `говор` `␣मु` `Mich` |
| L19/N4124 | 0.00981 | `问题` `什么问题` `具体问题` `诉求` `␣problem` `的问题` `详细描述` `␣problems` | `␣Edition` `新月` `␣ISO` `施教` `ISO` |
| L12/N6662 | 0.00084 | `␣If` `...\\` `␣__________________` `␣␣␣␣` `<\|im_end\|>` `␣Regarding` `␣Please` `␣Recommend` | `apes` `␣claw` `␣overcrow` `綜` `␣onstage` |
| L20/N2384 | -0.0372 | `␣reasoning` `回答` `回复` `一步步` `␣RESPONSE` `推理` `␣Reply` `␣respond` | `的云` `␣cloud` `␣Mater` `␣Hamp` `OMO` |
| L12/N6875 | -0.0172 | `␣Advice` `␣Guidance` `␣Useful` `␣\n␣␣␣␣␣␣␣␣\n` `␣\n␣␣␣␣\n` `但不要` `␣Используйте` `帮助你` | `␣​​` `␣—` `␣due` `␣\\xe2\\x81` `␣rehabilitation` |
| L15/N4445 | -0.00657 | `?\\` `？` `”?` `？”` `?”` `'?` `?“` `\"?` | `␣two` `␣three` `␣five` `␣ten` `␣four` |
| L10/N3865 | 0.00297 | `––` `Britain` `␣Britain` `␣Mme` `?...` `␣vitt` `␣фабри` `……` | `␣software` `␣computer` `␣Software` `␣Computer` `␣database` |
| L31/N550 | -0.593 | `␣“` `␣‘` `␣”` `’s` `␣(“` `␣’` `’` `”` | `␣PMID` `────────` `<!--` `--[` `<html` |
| L14/N52 | -0.0318 | `\n\n\n` `\n\n` `<\|im_end\|>` `\n␣\n` `\n\n\n\n\n` `\n\n\n\n` `\r\n\r\n` `\n` | `astre` `\tstrncpy` `␣terang` `资产重组` `␣again` |
| L9/N7141 | 0.0102 | `␣instruction` `␣instructed` `instruction` `␣instructions` `指令` `Instruction` `instructions` `␣instruct` | `␣Harbour` `␣Defence` `␣organisation` `␣Friends` `␣defence` |
| L16/N6446 | 0.00266 | `?“` `␣\".` `␣\"?` `␣“.` `␣\"\".` `␣\"` `␣“` `␣\">` | `␣here` `␣HERE` `␣our` `␣THIS` `␣OUR` |
| L10/N6048 | 0.0126 | `␣É` `红烧` `别墅` `olini` `␣**` `撤回` `援` `␣aluminium` | `␣questions` `␣Questions` `questions` `␣interes` `\n\n\n` |
| L14/N253 | 0.00467 | `…).` `␣[…]` `…\"` `…”` `…` `…)` `[…]` `.…` | `␣**` `␣**“` `␣**\"` `␣\"**` `␣__` |
| L18/N749 | 0.0116 | `隆重举行` `離婚` `чал` `␣settled` `␣settles` `␣devrez` `inges` `igts` | `<\|endoftext\|>` `<\|im_end\|>` `\n` `␣\n` `␣\n\n\n` |
| L5/N851 | -0.0126 | `,[` `[[` `)[` `Whilst` `大部分的` `()[` `).[` `\",[` | `\n\n` `<\|im_end\|>` `␣‘` `...”` `‘` |
| L17/N4818 | -0.00864 | `谜底` `␣clues` `hint` `谜` `␣clue` `␣hint` `揭晓` `Hint` | `␣probably` `␣likely` `probably` `おそらく` `␣Probably` |
| L10/N1980 | -0.00237 | `␣________` `␣____` `␣**\"` `________` `____` `?\\` `?` `␣______` | `\n\n` `␣’` `\n` `␣‘` `␣repetition` |
| L28/N106 | -0.193 | `␣th` `␣tha` `␣wi` `␣anot` `␣hav` `␣teh` `␣nto` `␣ina` | ` ` `␣bequem` `␣potriv` `␣numai` `␣oamenii` |
| L16/N3533 | 0.00672 | `␣likely` `␣presumably` `␣probably` `␣seems` `likely` `␣seemingly` `␣maybe` `似乎是` | `因为我` `因为我们` `␣my` `␣requested` `␣our` |
| L9/N1210 | 0.0229 | `____` `?\\` `<\|im_end\|>` `_________` `？` `___` `␣____` `\\\"` | `␣کسب` `␣seputar` `のほか` `амет` `发展和改革` |
| L21/N3694 | 0.0299 | `␣debugging` `␣Debug` `␣debug` `调试` `debug` `Debug` `-debug` `/debug` | `/ion` `␣gorge` `polis` `atur` `变更项目` |
| L11/N7309 | -0.00743 | `联系人` `␣conversation` `线索` `询问` `访谈` `走访` `␣informant` `␣Conversation` | `␣supremacy` `␣bailout` `航母` `␣amort` `␣–` |
| L21/N426 | -0.049 | `␣Neural` `␣neural` `␣halluc` `␣Speech` `神经` `␣speech` `␣brain` `␣neuro` | `宿` `军区` `emic` `␣hel` `َرْض` |
| L20/N5166 | -0.0299 | `␣fill` `␣fills` `␣filling` `填` `Fill` `␣Fill` `fill` `(fill` | `␣·` `·` `限度` `agnol` `\|string` |
| L18/N473 | 0.0115 | `ANNEL` `␣Investments` `...</` `Coal` `iern` `␣Investment` `园内` `\n\n\n\n\n\n\n\n\n\n` | `印刷` `␣mec` `␣anatomy` `␣simply` `␣mechanics` |
| L31/N96 | 0.611 | `␣SINGLE` `␣RESPONSE` `␣INITIAL` `␣VALUE` `␣CURRENT` `␣THROUGH` `␣COLLECTION` `␣DIFF` | `SCP` `SSF` `APA` `HCI` `OSS` |
| L14/N7683 | -0.00205 | `你们的` `和你的` `your` `让你们` `是你们` `你们` `␣vostro` `你那` | `␣____` `␣???` `␣_____` `␣______` `_____` |
| L6/N3655 | -0.0135 | `,’` `’,` `,”` `­t` `”—` `­tion` `”,` `,'` | `␣__` `␣aforementioned` `␣[_` `␣[[` `␣[#` |
| L6/N2703 | -0.00401 | `________` `␣________` `_____` `␣_____` `_________` `____` `␣___` `___` | `存储服务` `␣militia` `ismatic` `<\|fim_suffix\|>` `cido` |
| L10/N613 | -0.00565 | `,` `<\|endoftext\|>` `–` `\tstrncpy` `不过在` `␣–` `\tstrcpy` `␣Впрочем` | `____` `␣____` `___` `␣___` `_____` |
| L9/N8193 | 0.00335 | `␣my` `␣myself` `␣tôi` `我的` `␣saya` `my` `所以我` `因为我` | `·` `().` `—you` `␣·` `<\|endoftext\|>` |
| L9/N4042 | -0.0203 | `:\\` `?\\` `.\\` `:\"` `;\\` `:[` `,[` `:*` | `␣’` `␣plenty` `␣cosmos` `␣vibe` `␣optics` |
| L18/N8339 | 0.00342 | `:</` `\\u` `?\\` `?</` `!</` `\\` `?”` `:\\` | `␣@` `␣@@` `␣==` `elor` `␣+` |
| L11/N7016 | 0.00333 | `␣seemingly` `␣supposedly` `␣seems` `␣seem` `␣weird` `␣seemed` `␣oddly` `␣Disney` | `”**` `-**` `␣**【` `’**` `␣(**` |
| L11/N2681 | -0.00367 | `␣**«` `␣**“` `”**` `␣Cannabis` `】**` `␣**「` `\"**` `）**` | `␣puzzle` `␣puzzles` `␣question` `␣problem` `␣questions` |
| L6/N2090 | -0.0147 | `␣analys` `:_` `␣analysis` `␣analyse` `␣_:` `␣analyst` `␣_` `␣_)` | `„` `…` `␣„` `木板` `…”` |
| L18/N5137 | 0.0133 | `及相关` `及有关` `\n\n\n` `␣><` `␣**«` `␣**'` `␣*«` `\n\n\n\n` | `␣rather` `␣instead` `␣actually` `␣also` `␣even` |
| L18/N2031 | -0.0413 | `_.` `____` `?` `␣____` `__` `__.` `________` `␣___` | `okens` `影展` `咀` `鼎鼎` `存知` |
| L14/N8118 | 0.00371 | `␣instructions` `指令` `␣instruction` `␣Instructions` `␣directive` `␣directives` `␣instructed` `instructions` | `␣boasted` `␣boasting` `␣brag` `␣statistics` `␣affordability` |
| L19/N2864 | 0.0139 | `….` `.…` `…` `␣….` `,…` `…)` `还是不` `?...` | `␣description` `␣describe` `␣descriptions` `␣explanation` `描述` |
| L14/N2842 | -0.00287 | `—the` `—` `—a` `—if` `—in` `—as` `—that` `—an` | `␣?**` `？**` `␣???` `?**` `_____` |
| L21/N4232 | 0.0181 | `␣Retrieve` `␣retrieve` `␣Evaluate` `Evaluate` `␣Find` `分析一下` `etermine` `␣prepare` | `ILI` `␣Pau` `答` `答案` `不敢` |
| L7/N8027 | 0.0137 | `？**` `␣?**` `！**` `**?` `␣**【` `␣!**` `**!` `？` | `,` `␣[…]` `␣​​` `-,` `␣[...]` |
| L12/N8671 | 0.00439 | `␣pricey` `␣famously` `\n\n\n\n` `<\|im_end\|>` `␣trendy` `␣showcase` `␣\n\n` `␣hugely` | `␣specified` `specified` `␣accordance` `␣pursuant` `␣unless` |
| L9/N5122 | 0.0136 | `␣your` `␣yourself` `your` `␣you` `␣YOUR` `你的` `␣Your` `␣yourselves` | `␣[…` `(exp` `exp` `开门红` `␣homeland` |
| L20/N6252 | -0.0271 | `附` `␣information` `获取更多` `附有` `附带` `␣gathering` `Information` `信息` | `parts` `␣Parts` `度的` `␣parts` `英文名称` |
| L26/N7779 | -0.0184 | `␣assistant` `␣assistants` `助` `␣Assistant` `Assistant` `␣Assist` `助手` `␣assist` | `\\xe6\\x97` `鸽` `hawks` `TEMPL` `县公安局` |
| L31/N997 | -0.572 | `解决` `␣solve` `␣solving` `解` `␣Sol` `␣solved` `␣solves` `␣sol` | `.Attach` `ailer` `ersen` `acin` `␣Hilton` |
| L14/N2297 | -0.0183 | `...` `...\"` `\n\n` `...'` `...)` `...\\` `......` `␣...` | `␣frumo` `sexy` `␣pingg` `␣prevé` `␣bună` |
| L20/N492 | -0.101 | `训练` `␣training` `␣trained` `␣Training` `训练的` `-trained` `␣AI` `的训练` | `␣Pru` `血症` `\\xe8\\x91` `äche` `选择不` |
| L18/N5596 | 0.0443 | `.\",\"` `.\",` `␣\n␣␣\n` `.\".` `:\\\\` `.\"\"` `.''` `\\\",\\\"` | `<\|endoftext\|>` `␣[...]` `␣[...` `␣(...)` `␣[…]` |
| L2/N186 | 0.00858 | `␣ˋˋ(` `␣_____` `␣ˋˋ` `␣ˋ_` `␣...\\` `␣____` `␣ˋ<` `␣___` | `.` `,` `–` `—` `·` |
| L30/N1523 | -0.176 | `!` `！` `!)` `!).` `!**` `!),` `!\"` `!”` | `貌` `________________` `eyed` `两眼` `ahul` |
| L30/N312 | -0.546 | `␣conf` `conf` `␣Conf` `Conf` `-conf` `_conf` `/conf` `.conf` | `ichen` `珂` `积` `␣nic` `isure` |
| L18/N231 | -0.0726 | `？` `请问` `____` `？”` `␣__` `?\\` `␣____` `␣___` | `␣indeed` `很可能` `确实` `很可能是` `确实是` |
| L30/N8100 | 0.0321 | `␣pose` `␣poses` `␣posed` `␣Pose` `pose` `Pose` `␣posing` `poses` | `atrix` `ط` `␣Surv` `␣Pat` `P` |
| L16/N5706 | 0.0317 | `␣supposedly` `␣allegedly` `␣якобы` `␣purported` `␣supposed` `␣reportedly` `␣claimed` `␣claims` | `␣our` `我们的` `␣Our` `Our` `␣beautifully` |
| L9/N1603 | 0.00837 | `␣congel` `␣dumping` `␣specs` `␣ebay` `␣labs` `␣dred` `␣scrut` `␣inspection` | `␣literary` `␣poet` `␣Protestant` `␣Literary` `␣religious` |
| L16/N8375 | -0.00192 | `或其他` `或者其他` `␣etc` `或其它` `以及其他` `etc` `␣other` `␣stuff` | `␣##` `␣␣\n` `␣**\"` `##` `␣Enumeration` |
| L20/N2127 | -0.00633 | `␣<` `.<` `␣(<` `)<` `␣ˋ<` `.\"<` `</` `。<` | `ather` `amer` `[*` `’T` `gu` |
| L9/N3212 | -0.00704 | `␣again` `.` `\\xd9` `␣initially` `␣plans` `␣initial` `␣above` `␣structure` | `...**` `␣**«` `…**` `␣**` `␣______` |
| L5/N6416 | 0.00503 | `——` `—` `—a` `—an` `—that` `—I` `—to` `␣——` | `␣Whilst` `␣occured` `␣utilise` `␣utilisation` `␣seperate` |

## `rd256`: promote 상위 10 단어에 자주 나오는 단어

세트 안 256개 뉴런의 promote 상위 10 단어(소문자, 앞뒤 공백 제거, 특수 토큰 제외)를 세어, 같은 크기 무작위 세트 `rr256`보다 많이 나온 순서로 40개. 서술용이고 검정이 아닙니다.

| 단어 | 선택 세트 | 무작위 |
|---|---|---|
| `your` | 18 | 0 |
| `instructions` | 13 | 0 |
| `about` | 10 | 0 |
| `before` | 9 | 0 |
| `you` | 8 | 0 |
| `instruction` | 8 | 0 |
| `system` | 8 | 0 |
| `also` | 9 | 2 |
| `brain` | 6 | 0 |
| `sol` | 6 | 0 |
| `training` | 6 | 0 |
| `met` | 6 | 0 |
| `enc` | 6 | 0 |
| `response` | 5 | 0 |
| `conf` | 5 | 0 |
| `md` | 5 | 0 |
| `approximately` | 5 | 0 |
| `final` | 5 | 0 |
| `你的` | 4 | 0 |
| `conversation` | 4 | 0 |
| `advice` | 4 | 0 |
| `instructed` | 4 | 0 |
| `指令` | 4 | 0 |
| `hint` | 4 | 0 |
| `debug` | 4 | 0 |
| `fill` | 4 | 0 |
| `assistant` | 4 | 0 |
| `solve` | 4 | 0 |
| `pose` | 4 | 0 |
| `prompt` | 4 | 0 |
| `explicit` | 4 | 0 |
| `employee` | 4 | 0 |
| `entity` | 4 | 0 |
| `exercise` | 4 | 0 |
| `syn` | 4 | 0 |
| `tasks` | 4 | 0 |
| `form` | 4 | 0 |
| `action` | 4 | 0 |
| `safety` | 4 | 0 |
| `human` | 4 | 0 |

## `rd1024`: promote 상위 10 단어에 자주 나오는 단어

세트 안 1024개 뉴런의 promote 상위 10 단어(소문자, 앞뒤 공백 제거, 특수 토큰 제외)를 세어, 같은 크기 무작위 세트 `rr1024`보다 많이 나온 순서로 40개. 서술용이고 검정이 아닙니다.

| 단어 | 선택 세트 | 무작위 |
|---|---|---|
| `your` | 25 | 2 |
| `instructions` | 16 | 0 |
| `before` | 14 | 0 |
| `ab` | 11 | 0 |
| `my` | 11 | 1 |
| `you` | 10 | 0 |
| `about` | 10 | 0 |
| `met` | 10 | 0 |
| `complete` | 10 | 0 |
| `also` | 11 | 2 |
| `then` | 10 | 1 |
| `instruction` | 9 | 0 |
| `tasks` | 9 | 0 |
| `description` | 9 | 0 |
| `internal` | 9 | 0 |
| `in` | 10 | 2 |
| `if` | 9 | 1 |
| `set` | 9 | 1 |
| `hint` | 8 | 0 |
| `fill` | 8 | 0 |
| `computer` | 8 | 0 |
| `user` | 8 | 0 |
| `ph` | 8 | 0 |
| `robot` | 8 | 0 |
| `and` | 14 | 7 |
| `to` | 10 | 3 |
| `system` | 8 | 1 |
| `sol` | 7 | 0 |
| `work` | 7 | 0 |
| `completion` | 7 | 0 |
| `security` | 7 | 0 |
| `programme` | 7 | 0 |
| `end` | 7 | 0 |
| `message` | 7 | 0 |
| `list` | 7 | 0 |
| `probably` | 10 | 4 |
| `that` | 7 | 1 |
| `\\u` | 6 | 0 |
| `brain` | 6 | 0 |
| `training` | 6 | 0 |

