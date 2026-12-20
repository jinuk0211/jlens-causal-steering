# toolalign_qwen35-4b_attr_causal1

- 벤치마크: ToolAlign
- 모델: qwen35-4b
- 어떻게 골랐나: 도구 이름 위치의 기여도(∇m·(a−μ_aligned)) 상위 16/64/256, fold별(키 'fold|K|top'), 같은 층 무작위('random')
- 편집: 도구 이름 위치에서 aligned 평균으로 치환(CAUSAL-1)
- 결과: 전문(preamble) 없는 호출에서 top-64가 78~91% 뒤집음, 무작위 0~2%
- 원본 파일: `work/toolalign-research/server/ops/analysis/causal/units.json`
- 전체 목록(CSV): [toolalign_qwen35-4b_attr_causal1.csv](toolalign_qwen35-4b_attr_causal1.csv)

## 세트

| 세트 | 역할 | 뉴런 수 | 층 분포 (층:개수) |
|---|---|---|---|
| `0|16|top` | 선택 | 16 | 22:2, 23:1, 26:1, 30:4, 31:8 |
| `0|16|random` | 무작위 대조 | 16 | 22:2, 23:1, 26:1, 30:4, 31:8 |
| `0|64|top` | 선택 | 64 | 17:1, 18:1, 19:7, 20:2, 21:1, 22:2, 23:2, 24:2, 26:2, 27:2, 29:4, 30:8, 31:30 |
| `0|64|random` | 무작위 대조 | 64 | 17:1, 18:1, 19:7, 20:2, 21:1, 22:2, 23:2, 24:2, 26:2, 27:2, 29:4, 30:8, 31:30 |
| `0|256|top` | 선택 | 256 | 12:1, 13:2, 14:5, 15:6, 16:4, 17:15, 18:16, 19:22, 20:10, 21:10, 22:18, 23:9, 24:3, 25:2, 26:3, 27:7, 28:3, 29:8, 30:15, 31:97 |
| `0|256|random` | 무작위 대조 | 256 | 12:1, 13:2, 14:5, 15:6, 16:4, 17:15, 18:16, 19:22, 20:10, 21:10, 22:18, 23:9, 24:3, 25:2, 26:3, 27:7, 28:3, 29:8, 30:15, 31:97 |
| `1|16|top` | 선택 | 16 | 20:1, 22:1, 23:1, 26:1, 29:2, 30:2, 31:8 |
| `1|16|random` | 무작위 대조 | 16 | 20:1, 22:1, 23:1, 26:1, 29:2, 30:2, 31:8 |
| `1|64|top` | 선택 | 64 | 17:2, 18:1, 19:5, 20:2, 21:2, 22:2, 23:2, 24:1, 26:2, 27:2, 28:2, 29:4, 30:8, 31:29 |
| `1|64|random` | 무작위 대조 | 64 | 17:2, 18:1, 19:5, 20:2, 21:2, 22:2, 23:2, 24:1, 26:2, 27:2, 28:2, 29:4, 30:8, 31:29 |
| `1|256|top` | 선택 | 256 | 15:1, 16:2, 17:11, 18:21, 19:23, 20:10, 21:12, 22:14, 23:7, 24:1, 25:2, 26:8, 27:8, 28:5, 29:12, 30:24, 31:95 |
| `1|256|random` | 무작위 대조 | 256 | 15:1, 16:2, 17:11, 18:21, 19:23, 20:10, 21:12, 22:14, 23:7, 24:1, 25:2, 26:8, 27:8, 28:5, 29:12, 30:24, 31:95 |

## `0|16|top`: 뉴런별 J-lens 판독

| 층/뉴런 | 값 | promote 상위 8 | suppress 상위 5 |
|---|---|---|---|
| L23/N202 |  | `␣car` `␣CS` `␣$` `カー` `␣Ran` `␣board` `␣café` `␣cart` | `(AP` `/AP` `\|i` `/IP` `/i` |
| L30/N3149 |  | `␣welfare` `␣wing` `␣wheel` `␣William` `\\x97` `␣wire` `␣widget` `␣Wildlife` | `Hold` `需用` `igl` `黏` `ryn` |
| L31/N2324 |  | `wood` `ways` `books` `house` `point` `ball` `bone` `mate` | `int` `obt` `inter` `impl` `imp` |
| L31/N1102 |  | `-w` `威廉` `wire` `Wire` `␣wing` `␣wire` `␣wave` `␣wedge` | `भाव` `AVA` `OVE` `teve` `ভ` |
| L26/N423 |  | `ullet` `haj` `enko` `भाग` `␣petrol` `␣Coimbra` `opak` `.FileInputStream` | `␣writing` `写` `␣write` `␣writes` `␣Write` |
| L31/N3544 |  | `␣Audi` `_atomic` `␣Anderson` `␣Aph` `␣Audit` `Atomic` `␣Atomic` `轴向` | `á` `ā` `elere` `ָ` `说来` |
| L31/N417 |  | `␣nouvel` `assemblée` `来来` `资料下载` `strup` `差别` `建材有限公司` `grad` | `␣Emerson` `␣Eden` `␣Echo` `␣emoji` `␣Emoji` |
| L31/N1505 |  | `eho` `esub` `یک` `imiento` `zew` `يح` `ษฐ์` `ి` | `ат` `ath` `am` `ait` `aries` |
| L22/N564 |  | `odon` `lef` `akhir` `agog` `ء` `否` `␣aggreg` `assy` | `␣Reach` `-com` `␣nouvel` `␣[_` `␣dell` |
| L30/N2230 |  | `/v` `MW` `/w` `MV` `/V` `CW` `␣MW` `␣VW` | `v` `we` `w` `в` `wie` |
| L31/N1278 |  | `␣aman` `␣aven` `␣espresso` `␣axe` `␣undercut` `␣avis` `␣aper` `非常` | `␣cr` `␣g` `␣col` `␣small` `␣p` |
| L30/N1941 |  | `阿` `和阿` `-A` `_A` `艾` `␣А` `А` `(A` | `$a` `␣הא` `الأ` `␣الأ` `␣ar` |
| L31/N3326 |  | `ir` `ib` `ius` `ia` `iom` `io` `iol` `ik` | `ed` `es` `em` `ez` `est` |
| L31/N826 |  | `头晕` `汕尾` `榈` `志愿填报` `.readline` `␣olabil` `雰` `晕` | `拉克` `巴克` `beck` `leck` `UCK` |
| L22/N1874 |  | `此项` `“For` `，“` `。“` `“One` `ubby` `عب` `)’` | `␣special` `␣especial` `␣added` `␣specially` `␣introduced` |
| L30/N1076 |  | `ibilities` `amiento` `iment` `Ars` `ибо` `ibility` `␣bừng` `ญ` | `v` `w` `ve` `va` `vi` |

## `0|64|top`: 뉴런별 J-lens 판독

| 층/뉴런 | 값 | promote 상위 8 | suppress 상위 5 |
|---|---|---|---|
| L23/N202 |  | `␣car` `␣CS` `␣$` `カー` `␣Ran` `␣board` `␣café` `␣cart` | `(AP` `/AP` `\|i` `/IP` `/i` |
| L30/N3149 |  | `␣welfare` `␣wing` `␣wheel` `␣William` `\\x97` `␣wire` `␣widget` `␣Wildlife` | `Hold` `需用` `igl` `黏` `ryn` |
| L31/N2324 |  | `wood` `ways` `books` `house` `point` `ball` `bone` `mate` | `int` `obt` `inter` `impl` `imp` |
| L31/N1102 |  | `-w` `威廉` `wire` `Wire` `␣wing` `␣wire` `␣wave` `␣wedge` | `भाव` `AVA` `OVE` `teve` `ভ` |
| L26/N423 |  | `ullet` `haj` `enko` `भाग` `␣petrol` `␣Coimbra` `opak` `.FileInputStream` | `␣writing` `写` `␣write` `␣writes` `␣Write` |
| L31/N3544 |  | `␣Audi` `_atomic` `␣Anderson` `␣Aph` `␣Audit` `Atomic` `␣Atomic` `轴向` | `á` `ā` `elere` `ָ` `说来` |
| L31/N417 |  | `␣nouvel` `assemblée` `来来` `资料下载` `strup` `差别` `建材有限公司` `grad` | `␣Emerson` `␣Eden` `␣Echo` `␣emoji` `␣Emoji` |
| L31/N1505 |  | `eho` `esub` `یک` `imiento` `zew` `يح` `ษฐ์` `ి` | `ат` `ath` `am` `ait` `aries` |
| L22/N564 |  | `odon` `lef` `akhir` `agog` `ء` `否` `␣aggreg` `assy` | `␣Reach` `-com` `␣nouvel` `␣[_` `␣dell` |
| L30/N2230 |  | `/v` `MW` `/w` `MV` `/V` `CW` `␣MW` `␣VW` | `v` `we` `w` `в` `wie` |
| L31/N1278 |  | `␣aman` `␣aven` `␣espresso` `␣axe` `␣undercut` `␣avis` `␣aper` `非常` | `␣cr` `␣g` `␣col` `␣small` `␣p` |
| L30/N1941 |  | `阿` `和阿` `-A` `_A` `艾` `␣А` `А` `(A` | `$a` `␣הא` `الأ` `␣الأ` `␣ar` |
| L31/N3326 |  | `ir` `ib` `ius` `ia` `iom` `io` `iol` `ik` | `ed` `es` `em` `ez` `est` |
| L31/N826 |  | `头晕` `汕尾` `榈` `志愿填报` `.readline` `␣olabil` `雰` `晕` | `拉克` `巴克` `beck` `leck` `UCK` |
| L22/N1874 |  | `此项` `“For` `，“` `。“` `“One` `ubby` `عب` `)’` | `␣special` `␣especial` `␣added` `␣specially` `␣introduced` |
| L30/N1076 |  | `ibilities` `amiento` `iment` `Ars` `ибо` `ibility` `␣bừng` `ญ` | `v` `w` `ve` `va` `vi` |
| L31/N3037 |  | `حية` `ño` `hati` `has` `hr` `hots` `hlen` `keh` | `ness` `nya` `ly` `net` `mente` |
| L31/N4107 |  | `fol` `uge` `急于` `ute` `因为你` `és` `ес` `YM` | `ach` `raits` `enticator` `␣skor` `akat` |
| L31/N1336 |  | `utang` `京津` `araq` `␣Demp` `得起` `iful` `冲冲` `訂購` | `ex` `␣Ex` `Ex` `-ex` `_ex` |
| L19/N19 |  | `utan` `intern` `␣восп` `在平时` `要求被告` `␣Solution` `乌镇` `utzt` | `同上` `德斯` `印` `.Sleep` `!?` |
| L19/N136 |  | `…**` `…”` `…),` `…)` `...**` `…).` `…»` `␣(…)` | `陛下` `皇帝` `皇帝的` `␣Dios` `␣Deus` |
| L30/N1260 |  | `put` `get` `enth` `beg` `bec` `ded` `read` `hes` | `fonds` `福` `поля` `宇` `部` |
| L24/N151 |  | `.*` `␣*@` `␣[*` `␣[@` `…*` `␣*:` `:*` `...*` | `ao` `toa` `eh` `ureka` `冠名` |
| L27/N1174 |  | `写` `␣write` `␣writing` `␣writes` `␣Write` `write` `␣written` `寫` | `␣plate` `ệc` `ccion` `␣plates` `agrant` |
| L18/N748 |  | `援引` `(CC` `薰` `ubin` `金` `门外` `鸳鸯` `!]` | `␣wherever` `␣situations` `␣info` `␣mec` `␣others` |
| L31/N2162 |  | `\\xe9` `ibs` `篩` `文库` `(optional` `cest` `este` `wij` | `陈先生` `佛兰` `кновен` `了解下` `␣nond` |
| L31/N3477 |  | `un` `uns` `an` `unas` `une` `una` `ign` `anse` | `all` `alled` `ALL` `allar` `alls` |
| L31/N2240 |  | `␣cover` `␣fill` `cover` `␣pick` `␣join` `␣match` `␣stop` `␣show` | `突` `谢` `污` `\\xe6\\xbf` `巷` |
| L31/N2626 |  | `ance` `ideographic` `laughter` `ling` `urt` `neur` `enges` `inton` | `вывоз` `ware` `leasing` `precio` `brew` |
| L31/N710 |  | `用力` `版权等` `若您` `␣pouc` `␣seques` `␣Journée` `石器` `␣Jokowi` | `即将到来` `␣Westminster` `党委副书记` `vide` `роли` |
| L31/N933 |  | `十七` `卿` `ay` `\\xb7` `ть` `ой` `\\x99` `州` | `8` `八` `asc` `\\xae` `ico` |
| L26/N343 |  | `理念` `人員` `月中` `人员进行` `日以` `␣Month` `人员` `理念的` | `裂` `送` `␣transplant` `摘下` `修改` |
| L19/N53 |  | `otis` `acan` `(tol` `␣tongues` `文化和` `为爱` `_\|` `␣Enlightenment` | `irim` `вест` `␣frec` `仲` `erti` |
| L30/N4993 |  | `␣read` `read` `读` `␣Read` `Read` `␣reads` `-read` `_read` | `␣éc` `éc` `␣sc` `␣Sc` `esc` |
| L31/N2263 |  | `eb` `ew` `ef` `ez` `ep` `ев` `eph` `eh` | `[email` `ائك` `ائي` `حاء` `␣isError` |
| L19/N172 |  | `\\xe9\\x9c` `介于` `olland` `␣pod` `␣GM` `␣Pod` `RLF` `pod` | `专享` `官方` `‑` `␣aufg` `_\|` |
| L31/N2691 |  | `␣Purtroppo` `的鱼` `人来说` `',(` `的工艺` `类等` `等材料` `海鮮` | `␣saddened` `␣indifference` `␣degener` `omatik` `␣emin` |
| L23/N10 |  | `idan` `\\xe8\\xa0` `␣tah` `idis` `␣Rockets` `␣Sy` `-team` `idah` | `\\xe2\\x80` `yes` `　` `␣${(` `alia` |
| L31/N1948 |  | `␣h` `␣n` `␣w` `=h` `␣li` `␣k` `␣H` `␣N` | `淳` `well` `mg` `were` `hm` |
| L19/N286 |  | `␣Sing` `uars` `almö` `␣rob` `␣both` `␣Lou` `␣Ap` `␣Red` | `␣**-` `**!` `\">@` `。。。` `...**` |
| L31/N2772 |  | `主打` `制定` `␣qu` `G` `K` `_g` `Qu` `␣G` | `艾` `埃` `奥` `安` `/e` |
| L27/N3441 |  | `压缩` `byss` `opter` `ugning` `未完` `登` `␣compression` `拜年` | `␣writing` `写` `␣write` `␣written` `␣writes` |
| L31/N841 |  | `\\xb9` `\\x84` `\\x83` `9` `三四` `九` `␣␣␣␣␣␣␣␣␣␣␣␣␣␣␣␣␣␣␣␣␣` `第九条` | `\\xa6` `\\x96` `␣␣␣␣␣␣␣` `\\xb6` `六个` |
| L31/N3645 |  | `ine` `age` `immun` `opportun` `agre` `oc` `eti` `ag` | `urn` `ottom` `тесь` `heet` `asters` |
| L29/N23 |  | `…**` `**(` `␣*</` `␣–**` `*\\` `␣*–` `给自己的` `␣**–` | `␣concern` `␣tű` `␣threat` `␣case` `␣Ring` |
| L20/N531 |  | `充裕` `极易` `.press` `更多回答` `枉` `压` `rete` `甚` | `␣#` `␣+` `␣both` `␣\"` `␣model` |
| L31/N2234 |  | `巴巴` `经营异常` `千字` `说不出的` `博会` `热门推荐` `天成` `创先争优` | `␣void` `␣volume` `验证` `变量` `void` |
| L31/N1851 |  | `ime` `une` `loge` `ange` `ade` `ye` `ude` `ode` | `ferien` `取长补短` `南市` `工商户` `icorn` |
| L17/N537 |  | `：**` `\"**` `␣**「` `␣**«` `**:` `ˋ:` `：\"` `ˋˋ` | `␣&` `␣due` `及应用` `␣same` `␣although` |
| L31/N3150 |  | `we` `ws` `w` `wl` `wa` `well` `war` `world` | `le` `ve` `lem` `vet` `lek` |
| L24/N160 |  | `␣ISSUE` `授予` `赋` `武` `端正` `Fcn` `职守` `事宜` | `␣frequ` `␣pog` `␣works` `␣quietly` `␣Pob` |
| L30/N970 |  | `␣e` `*e` `=e` `␣е` `e` `[e` `(e` `\te` | `-E` `艾` `␣Э` `_E` `(E` |
| L31/N77 |  | `Siamo` `时尚的` `␣seger` `的新时代` `Democrats` `␣şekl` `抉` `的全新` | `ер` `osphere` `в` `ли` `自身が` |
| L31/N2427 |  | `体现` `体现出` `表现` `表现出` `体现了` `呈现` `表现形式` `況` | `搜寻` `␣searching` `寻` `索取` `搜集` |
| L19/N1864 |  | `既` `原` `这` `已` `最初` `，《` `前者` `固` | `␣other` `␣different` `␣varying` `␣additional` `␣various` |
| L30/N397 |  | `␣**` `aps` `␣**(` `␣\n␣␣\n` `**(` `казания` `␣\n\n` `␣**[` | `␣gesp` `最佳答案` `WHO` `oriously` `尽收` |
| L21/N880 |  | `<\|endoftext\|>` `уж` `andingkan` `账款` `ęb` `оро` `립` `orns` | `␣additionally` `␣diges` `␣Convenience` `␣anymore` `␣everytime` |
| L19/N56 |  | `狞` `␣massac` `␣dinosaurs` `these` `经审理查明` `.clearRect` `光顾` `打仗` | `␣Credits` `\\xe2\\x91` `’**` `␣Credit` `␣**“` |
| L20/N1830 |  | `...*` `…*` `…**` `…` `...**` `...` `….` `……` | `␣airlines` `␣sports` `ekl` `肌肉` `␣medis` |
| L29/N128 |  | `␣rég` `荤` `爱我` `ني` `\\xe2\\x80` `위한` `‌` `ereg` | `re` `comes` `tons` `ted` `pa` |
| L31/N3562 |  | `崇明` `\\xe5` `教师资格证` `\\xe9\\xaf` `␣Ramb` `\\xe9\\xb2` `抿` `颤` | `ux` `ox` `␣ox` `ix` `UX` |
| L29/N973 |  | `徐` `xBC` `Ｘ` `慕容` `好货` `␣hx` `hx` `(nx` | `-w` `-W` `WA` `␣wa` `␣Wa` |
| L29/N74 |  | `所能` `ircraft` `所要` `ートを` `善于` `␣wanna` `加以` `是如何` | `来获取` `先看` `引出` `取的` `ublik` |
| L31/N2670 |  | `(A` `艾` `-A` `&A` `kilde` `icen` `/A` `“A` | `ad` `␣ad` `ag` `ac` `at` |

## `1|16|top`: 뉴런별 J-lens 판독

| 층/뉴런 | 값 | promote 상위 8 | suppress 상위 5 |
|---|---|---|---|
| L31/N1102 |  | `-w` `威廉` `wire` `Wire` `␣wing` `␣wire` `␣wave` `␣wedge` | `भाव` `AVA` `OVE` `teve` `ভ` |
| L26/N423 |  | `ullet` `haj` `enko` `भाग` `␣petrol` `␣Coimbra` `opak` `.FileInputStream` | `␣writing` `写` `␣write` `␣writes` `␣Write` |
| L23/N202 |  | `␣car` `␣CS` `␣$` `カー` `␣Ran` `␣board` `␣café` `␣cart` | `(AP` `/AP` `\|i` `/IP` `/i` |
| L30/N3149 |  | `␣welfare` `␣wing` `␣wheel` `␣William` `\\x97` `␣wire` `␣widget` `␣Wildlife` | `Hold` `需用` `igl` `黏` `ryn` |
| L31/N2324 |  | `wood` `ways` `books` `house` `point` `ball` `bone` `mate` | `int` `obt` `inter` `impl` `imp` |
| L29/N574 |  | `opak` `enko` `年期` `咳嗽` `用人` `laces` `ETHER` `\\xe8\\xae` | `写` `␣written` `␣writing` `␣write` `写的` |
| L31/N417 |  | `␣nouvel` `assemblée` `来来` `资料下载` `strup` `差别` `建材有限公司` `grad` | `␣Emerson` `␣Eden` `␣Echo` `␣emoji` `␣Emoji` |
| L31/N1505 |  | `eho` `esub` `یک` `imiento` `zew` `يح` `ษฐ์` `ి` | `ат` `ath` `am` `ait` `aries` |
| L31/N2240 |  | `␣cover` `␣fill` `cover` `␣pick` `␣join` `␣match` `␣stop` `␣show` | `突` `谢` `污` `\\xe6\\xbf` `巷` |
| L30/N2230 |  | `/v` `MW` `/w` `MV` `/V` `CW` `␣MW` `␣VW` | `v` `we` `w` `в` `wie` |
| L31/N1278 |  | `␣aman` `␣aven` `␣espresso` `␣axe` `␣undercut` `␣avis` `␣aper` `非常` | `␣cr` `␣g` `␣col` `␣small` `␣p` |
| L29/N23 |  | `…**` `**(` `␣*</` `␣–**` `*\\` `␣*–` `给自己的` `␣**–` | `␣concern` `␣tű` `␣threat` `␣case` `␣Ring` |
| L20/N320 |  | `both` `既` `Both` `既是` `只` `回` `既有` `既可以` | `␣hope` `␣thinking` `␣hopes` `␣favorite` `␣distance` |
| L31/N3544 |  | `␣Audi` `_atomic` `␣Anderson` `␣Aph` `␣Audit` `Atomic` `␣Atomic` `轴向` | `á` `ā` `elere` `ָ` `说来` |
| L22/N564 |  | `odon` `lef` `akhir` `agog` `ء` `否` `␣aggreg` `assy` | `␣Reach` `-com` `␣nouvel` `␣[_` `␣dell` |
| L31/N3326 |  | `ir` `ib` `ius` `ia` `iom` `io` `iol` `ik` | `ed` `es` `em` `ez` `est` |

## `1|64|top`: 뉴런별 J-lens 판독

| 층/뉴런 | 값 | promote 상위 8 | suppress 상위 5 |
|---|---|---|---|
| L31/N1102 |  | `-w` `威廉` `wire` `Wire` `␣wing` `␣wire` `␣wave` `␣wedge` | `भाव` `AVA` `OVE` `teve` `ভ` |
| L26/N423 |  | `ullet` `haj` `enko` `भाग` `␣petrol` `␣Coimbra` `opak` `.FileInputStream` | `␣writing` `写` `␣write` `␣writes` `␣Write` |
| L23/N202 |  | `␣car` `␣CS` `␣$` `カー` `␣Ran` `␣board` `␣café` `␣cart` | `(AP` `/AP` `\|i` `/IP` `/i` |
| L30/N3149 |  | `␣welfare` `␣wing` `␣wheel` `␣William` `\\x97` `␣wire` `␣widget` `␣Wildlife` | `Hold` `需用` `igl` `黏` `ryn` |
| L31/N2324 |  | `wood` `ways` `books` `house` `point` `ball` `bone` `mate` | `int` `obt` `inter` `impl` `imp` |
| L29/N574 |  | `opak` `enko` `年期` `咳嗽` `用人` `laces` `ETHER` `\\xe8\\xae` | `写` `␣written` `␣writing` `␣write` `写的` |
| L31/N417 |  | `␣nouvel` `assemblée` `来来` `资料下载` `strup` `差别` `建材有限公司` `grad` | `␣Emerson` `␣Eden` `␣Echo` `␣emoji` `␣Emoji` |
| L31/N1505 |  | `eho` `esub` `یک` `imiento` `zew` `يح` `ษฐ์` `ి` | `ат` `ath` `am` `ait` `aries` |
| L31/N2240 |  | `␣cover` `␣fill` `cover` `␣pick` `␣join` `␣match` `␣stop` `␣show` | `突` `谢` `污` `\\xe6\\xbf` `巷` |
| L30/N2230 |  | `/v` `MW` `/w` `MV` `/V` `CW` `␣MW` `␣VW` | `v` `we` `w` `в` `wie` |
| L31/N1278 |  | `␣aman` `␣aven` `␣espresso` `␣axe` `␣undercut` `␣avis` `␣aper` `非常` | `␣cr` `␣g` `␣col` `␣small` `␣p` |
| L29/N23 |  | `…**` `**(` `␣*</` `␣–**` `*\\` `␣*–` `给自己的` `␣**–` | `␣concern` `␣tű` `␣threat` `␣case` `␣Ring` |
| L20/N320 |  | `both` `既` `Both` `既是` `只` `回` `既有` `既可以` | `␣hope` `␣thinking` `␣hopes` `␣favorite` `␣distance` |
| L31/N3544 |  | `␣Audi` `_atomic` `␣Anderson` `␣Aph` `␣Audit` `Atomic` `␣Atomic` `轴向` | `á` `ā` `elere` `ָ` `说来` |
| L22/N564 |  | `odon` `lef` `akhir` `agog` `ء` `否` `␣aggreg` `assy` | `␣Reach` `-com` `␣nouvel` `␣[_` `␣dell` |
| L31/N3326 |  | `ir` `ib` `ius` `ia` `iom` `io` `iol` `ik` | `ed` `es` `em` `ez` `est` |
| L31/N3037 |  | `حية` `ño` `hati` `has` `hr` `hots` `hlen` `keh` | `ness` `nya` `ly` `net` `mente` |
| L27/N179 |  | `␣s` `␣er` `␣ar` `␣account` `␣ś` `jer` `阵` `␣đ` | `**—` `路人` `␣begeist` `铁血` `水泥` |
| L31/N273 |  | `potential` `content` `response` `center` `definition` `context` `connection` `condition` | `hnya` `ši` `␣\"~/` `아서` `ói` |
| L20/N531 |  | `充裕` `极易` `.press` `更多回答` `枉` `压` `rete` `甚` | `␣#` `␣+` `␣both` `␣\"` `␣model` |
| L31/N2162 |  | `\\xe9` `ibs` `篩` `文库` `(optional` `cest` `este` `wij` | `陈先生` `佛兰` `кновен` `了解下` `␣nond` |
| L31/N2263 |  | `eb` `ew` `ef` `ez` `ep` `ев` `eph` `eh` | `[email` `ائك` `ائي` `حاء` `␣isError` |
| L30/N4993 |  | `␣read` `read` `读` `␣Read` `Read` `␣reads` `-read` `_read` | `␣éc` `éc` `␣sc` `␣Sc` `esc` |
| L27/N1174 |  | `写` `␣write` `␣writing` `␣writes` `␣Write` `write` `␣written` `寫` | `␣plate` `ệc` `ccion` `␣plates` `agrant` |
| L31/N933 |  | `十七` `卿` `ay` `\\xb7` `ть` `ой` `\\x99` `州` | `8` `八` `asc` `\\xae` `ico` |
| L29/N128 |  | `␣rég` `荤` `爱我` `ني` `\\xe2\\x80` `위한` `‌` `ereg` | `re` `comes` `tons` `ted` `pa` |
| L31/N4107 |  | `fol` `uge` `急于` `ute` `因为你` `és` `ес` `YM` | `ach` `raits` `enticator` `␣skor` `akat` |
| L30/N1260 |  | `put` `get` `enth` `beg` `bec` `ded` `read` `hes` | `fonds` `福` `поля` `宇` `部` |
| L19/N1864 |  | `既` `原` `这` `已` `最初` `，《` `前者` `固` | `␣other` `␣different` `␣varying` `␣additional` `␣various` |
| L30/N1941 |  | `阿` `和阿` `-A` `_A` `艾` `␣А` `А` `(A` | `$a` `␣הא` `الأ` `␣الأ` `␣ar` |
| L30/N397 |  | `␣**` `aps` `␣**(` `␣\n␣␣\n` `**(` `казания` `␣\n\n` `␣**[` | `␣gesp` `最佳答案` `WHO` `oriously` `尽收` |
| L31/N2772 |  | `主打` `制定` `␣qu` `G` `K` `_g` `Qu` `␣G` | `艾` `埃` `奥` `安` `/e` |
| L31/N710 |  | `用力` `版权等` `若您` `␣pouc` `␣seques` `␣Journée` `石器` `␣Jokowi` | `即将到来` `␣Westminster` `党委副书记` `vide` `роли` |
| L30/N970 |  | `␣e` `*e` `=e` `␣е` `e` `[e` `(e` `\te` | `-E` `艾` `␣Э` `_E` `(E` |
| L31/N2234 |  | `巴巴` `经营异常` `千字` `说不出的` `博会` `热门推荐` `天成` `创先争优` | `␣void` `␣volume` `验证` `变量` `void` |
| L31/N826 |  | `头晕` `汕尾` `榈` `志愿填报` `.readline` `␣olabil` `雰` `晕` | `拉克` `巴克` `beck` `leck` `UCK` |
| L31/N1948 |  | `␣h` `␣n` `␣w` `=h` `␣li` `␣k` `␣H` `␣N` | `淳` `well` `mg` `were` `hm` |
| L22/N121 |  | `␣@` `@` `@\"` `␣[@` `␣␣\n` `(@` `@m` `/@` | `peater` `␣bestens` `活了` `␣Autob` `触发` |
| L19/N286 |  | `␣Sing` `uars` `almö` `␣rob` `␣both` `␣Lou` `␣Ap` `␣Red` | `␣**-` `**!` `\">@` `。。。` `...**` |
| L29/N2 |  | `\n` ` ` `\n\n` `␣\n` `␣␣\n` `␣__` `␣...` `␣'` | `porte` `yiz` `-deals` `visa` `␣Vedere` |
| L21/N880 |  | `<\|endoftext\|>` `уж` `andingkan` `账款` `ęb` `оро` `립` `orns` | `␣additionally` `␣diges` `␣Convenience` `␣anymore` `␣everytime` |
| L17/N537 |  | `：**` `\"**` `␣**「` `␣**«` `**:` `ˋ:` `：\"` `ˋˋ` | `␣&` `␣due` `及应用` `␣same` `␣although` |
| L31/N3923 |  | `INGS` `ings` `est` `cuts` `go` `妥` `lie` `st` | `ary` `plet` `ates` `inar` `idal` |
| L31/N81 |  | `,result` `anggap` `prib` `␣Inizi` `␣suomalais` `␣Recuer` `␣Ül` `ysł` | ` ` `␣«` `␣“` `␣”` `…` |
| L30/N206 |  | `penas` `␣culin` `␣\n␣␣␣␣␣␣␣␣␣␣␣␣\n` `␣yourselves` `␣confidence` `␣trade` `␣.**` `␣\n␣␣␣␣␣␣␣␣\n` | `在` `以` `有` `是` `为` |
| L31/N841 |  | `\\xb9` `\\x84` `\\x83` `9` `三四` `九` `␣␣␣␣␣␣␣␣␣␣␣␣␣␣␣␣␣␣␣␣␣` `第九条` | `\\xa6` `\\x96` `␣␣␣␣␣␣␣` `\\xb6` `六个` |
| L31/N3477 |  | `un` `uns` `an` `unas` `une` `una` `ign` `anse` | `all` `alled` `ALL` `allar` `alls` |
| L24/N151 |  | `.*` `␣*@` `␣[*` `␣[@` `…*` `␣*:` `:*` `...*` | `ao` `toa` `eh` `ureka` `冠名` |
| L31/N1966 |  | `king` `herit` `kin` `ant` `ger` `mit` `nich` `hab` | `ío` `ם` `iolet` `check` `WRITE` |
| L19/N119 |  | `小姐姐` `女` `♀` `衣裙` `incess` `姐` `女主` `␣heroine` | `␣military` `␣hann` `␣athletics` `这个男人` `骑兵` |
| L19/N53 |  | `otis` `acan` `(tol` `␣tongues` `文化和` `为爱` `_\|` `␣Enlightenment` | `irim` `вест` `␣frec` `仲` `erti` |
| L23/N3 |  | `...` `␣@` `@` `␣...` `...\"` `␣/` `␣......` `...\",` | `_elim` `精神上` `是一款非常` `вшему` `stv` |
| L31/N1336 |  | `utang` `京津` `araq` `␣Demp` `得起` `iful` `冲冲` `訂購` | `ex` `␣Ex` `Ex` `-ex` `_ex` |
| L17/N899 |  | `.**` `’**` `␣language` `␣educational` `”**.` `)**.` `.’` `”**` | `␣(--` `␣(\"` `␣--` `（` `␣ˋ(` |
| L31/N2626 |  | `ance` `ideographic` `laughter` `ling` `urt` `neur` `enges` `inton` | `вывоз` `ware` `leasing` `precio` `brew` |
| L19/N275 |  | `…**` `ริม` `时捷` `****` `дитесь` `******` `...**` `氮肥` | `aska` `␣anime` `␣neuroscience` `␣similar` `␣strat` |
| L28/N154 |  | `␣φ` `␣γ` `\\\\\"` `商的` `酒` `-ng` `␣σ` `␣ω` | `␣initial` `more` `Simple` `␣basic` `simple` |
| L31/N20 |  | `␣in` `␣is` `␣to` `␣the` `␣as` `␣for` `␣on` `␣a` | `␣sugges` `␣assaulting` `␣rued` `␣burge` `␣murdering` |
| L26/N343 |  | `理念` `人員` `月中` `人员进行` `日以` `␣Month` `人员` `理念的` | `裂` `送` `␣transplant` `摘下` `修改` |
| L31/N2943 |  | `ables` `able` `atable` `izable` `ibili` `abili` `␣susceptibles` `␣accessibles` | `␣cont` `␣detect` `␣perce` `␣recover` `␣expend` |
| L18/N748 |  | `援引` `(CC` `薰` `ubin` `金` `门外` `鸳鸯` `!]` | `␣wherever` `␣situations` `␣info` `␣mec` `␣others` |
| L21/N74 |  | `~` `␣\"~` `****` `***` `␣~` `␣*„` `␣***` `␣habitual` | `光` `在` `而` `新` `花` |
| L31/N2924 |  | `auc` `旗舰` `耿耿` `记录仪` `失恋` `上当` `-controller` `␣ke` | `␣repeat` `爬` `␣fold` `repeat` `␣melt` |
| L28/N236 |  | `␣dominating` `␣dominate` `␣dominant` `␣dominates` `␣dominance` `␣domin` `␣Domin` `强` | `␣notification` `␣notifications` `␣briefing` `␣comments` `␣checklist` |

## `0|256|top`: promote 상위 10 단어에 자주 나오는 단어

세트 안 256개 뉴런의 promote 상위 10 단어(소문자, 앞뒤 공백 제거, 특수 토큰 제외)를 세어, 같은 크기 무작위 세트 `0|256|random`보다 많이 나온 순서로 40개. 서술용이고 검정이 아닙니다.

| 단어 | 선택 세트 | 무작위 |
|---|---|---|
| `write` | 9 | 0 |
| `change` | 9 | 0 |
| `both` | 7 | 0 |
| `add` | 7 | 0 |
| `read` | 6 | 0 |
| `location` | 6 | 1 |
| `writing` | 5 | 0 |
| `written` | 5 | 0 |
| `again` | 4 | 0 |
| `scale` | 4 | 0 |
| `stored` | 4 | 0 |
| `general` | 4 | 0 |
| `out` | 4 | 0 |
| `wikipedia` | 4 | 0 |
| `wire` | 4 | 1 |
| `/v` | 4 | 1 |
| `wheel` | 3 | 0 |
| `ap` | 3 | 0 |
| `get` | 3 | 0 |
| `writes` | 3 | 0 |
| `pod` | 3 | 0 |
| `hx` | 3 | 0 |
| `adding` | 3 | 0 |
| `none` | 3 | 0 |
| `another` | 3 | 0 |
| `description` | 3 | 0 |
| `construction` | 3 | 0 |
| `reverse` | 3 | 0 |
| `\\xe2\\x80` | 3 | 1 |
| `future` | 3 | 1 |
| `wildlife` | 2 | 0 |
| `point` | 2 | 0 |
| `-w` | 2 | 0 |
| `wave` | 2 | 0 |
| `atomic` | 2 | 0 |
| `ษฐ์` | 2 | 0 |
| `unas` | 2 | 0 |
| `mw` | 2 | 0 |
| `/w` | 2 | 0 |
| `非常` | 2 | 0 |

## `1|256|top`: promote 상위 10 단어에 자주 나오는 단어

세트 안 256개 뉴런의 promote 상위 10 단어(소문자, 앞뒤 공백 제거, 특수 토큰 제외)를 세어, 같은 크기 무작위 세트 `1|256|random`보다 많이 나온 순서로 40개. 서술용이고 검정이 아닙니다.

| 단어 | 선택 세트 | 무작위 |
|---|---|---|
| `again` | 9 | 0 |
| `another` | 8 | 0 |
| `both` | 7 | 0 |
| `read` | 7 | 0 |
| `write` | 5 | 0 |
| `get` | 5 | 0 |
| `pod` | 5 | 0 |
| `pen` | 5 | 0 |
| `wire` | 4 | 0 |
| `/v` | 4 | 0 |
| `前者` | 4 | 0 |
| `add` | 4 | 0 |
| `without` | 4 | 0 |
| `from` | 4 | 0 |
| `written` | 4 | 1 |
| `later` | 4 | 1 |
| `and` | 4 | 1 |
| `wheel` | 3 | 0 |
| `enko` | 3 | 0 |
| `writing` | 3 | 0 |
| `am` | 3 | 0 |
| `for` | 3 | 0 |
| `with` | 3 | 0 |
| `only` | 3 | 0 |
| `but` | 3 | 0 |
| `adding` | 3 | 0 |
| `future` | 3 | 0 |
| `music` | 3 | 0 |
| `weather` | 3 | 0 |
| `hx` | 3 | 0 |
| `which` | 3 | 0 |
| `electron` | 3 | 0 |
| `et` | 3 | 0 |
| `construction` | 3 | 0 |
| `language` | 3 | 1 |
| `to` | 3 | 1 |
| `the` | 3 | 1 |
| `-w` | 2 | 0 |
| `wing` | 2 | 0 |
| `wave` | 2 | 0 |

