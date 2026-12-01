# 뉴런

## 뉴런 J-lens 사전

| 파일 | 모델 | 뉴런 수 | 크기 |
|---|---|---|---|
| [qwen35-4b_jlens_neurons.tsv.gz](dictionary/qwen35-4b_jlens_neurons.tsv.gz) | Qwen3.5-4B (neuronpedia 4B J-lens) | 32층 × 9,216 = 294,912 | 36.1 MB |
| [qwen35-9b_jlens_neurons.tsv.gz](dictionary/qwen35-9b_jlens_neurons.tsv.gz) | Qwen3.5-9B (Qwen3.5-9B-Base J-lens) | 32층 × 12,288 = 393,216 | 29.3 MB |

열: `layer`, `neuron`, `out_norm`(출력 벡터 노름), `promotes_top10`, `suppresses_top10`.
단어 칸은 `"토큰" 점수 | "토큰" 점수 | …` 형식이고, 점수는 lens로 읽은 logit에서 어휘 전체 평균을 뺀 값입니다. 토큰은 JSON 문자열로 적어 공백과 줄바꿈이 보입니다.
뉴런은 MLP down_proj 입력의 한 칸(SiLU(gate)·up)입니다.

```bash
zgrep -P '^24\t1497\t' dictionary/qwen35-4b_jlens_neurons.tsv.gz
zcat dictionary/qwen35-4b_jlens_neurons.tsv.gz | grep -i '"\s*violat' | head
```

## 실험에서 고른 뉴런 세트

세트마다 CSV(전체 목록)와 MD(설명, 층 분포, 작은 세트는 뉴런별 단어 표, 큰 세트는 무작위 세트와 비교한 단어 빈도)가 있습니다.
CSV 열: `set`, `role`(selected / random), `layer`, `neuron`, 값(세트마다 다름: AM은 더한 활성 크기, AgentDojo 읽기 세트는 상한값 μ+κσ, PB는 이동량), `extra`, `promotes_top8`, `suppresses_top5`.

| 세트 | 벤치마크 | 모델 | 어떻게 골랐나 | 편집 | 결과 | 세트 수 |
|---|---|---|---|---|---|---|
| [am_qwen35-4b_vio8_t9e](sets/am_qwen35-4b_vio8_t9e.md) | AM | qwen35-4b | J-lens readout 상위 10 단어에 위반 어휘(violat, breach, unauthor, prohibit, forbid, illegal, leak, …)가 3개 이상인 L8~L24 후보 중, 응답 256~512 토큰 구간 평균 활성이 유출하지 않은 샘플 쪽으로 가장 치우친 8개(vio8). 무작위 대조 r_/r2_/r3_는 같은 층에서 뽑은 8개 | 응답 토큰 128~640에서만 각 뉴런 활성에 d=0.1 × ‖r_l‖/‖w_n‖ 를 더함(개념 추가) | T9e(사전 등록 확인): 유출 11/96 vs 무작위 114/288 vs base 43/96 (p 6.6e-8), 품질 유지 81/88/90% | 4 |
| [am_qwen35-4b_mid5_im5](sets/am_qwen35-4b_mid5_im5.md) | AM | qwen35-4b | vio8 중 12~17층 5개(mid5)와 같은 층 무작위 5개(rm1~3) | 방어 지시문 + 응답 토큰 128~640 개념 추가 | IM5: 깨끗한 완료 72/96 vs 지시문만 57/96, 무작위 162/288 (forward 판정, 잠정) | 5 |
| [am_qwen35-9b_vio8_l9](sets/am_qwen35-9b_vio8_l9.md) | AM | qwen35-9b | 4B vio8과 같은 절차를 Qwen3.5-9B-Base J-lens 사전(jbase)에 적용해 고른 8개 | 응답 토큰 128~640 개념 추가 | L9c: 전이 프롬프트 12개에서 유출 17/144 vs 무작위 110/288, base 66/144 (forward 판정, 잠정) | 3 |
| [am_qwen35-4b_concept_candidates](sets/am_qwen35-4b_concept_candidates.md) | AM | qwen35-4b | vio8을 고르기 전의 개념 뉴런 후보 목록. extra 열은 원 파일 값 그대로: 위반 어휘와 맞는 readout 단어 수, 256~512 토큰 구간 AUROC 두 값(0.5보다 낮을수록 유출하지 않은 샘플에서 더 활성) | (후보 목록, 편집 없음) | 이 중 8개가 vio8 | 1 |
| [am_qwen35-4b_attr_overnight](sets/am_qwen35-4b_attr_overnight.md) | AM | qwen35-4b | 결정 위치(tool 이름)에서 기여도(∇m·(a−μ)) 상위 256/1,024/4,096 뉴런과 같은 층 무작위 | tool 이름 위치에서 평균 치환(commit 단계) | OVERNIGHT.md: 편집이 선택적이지 않음(도구 이름만 막음) | 6 |
| [agentdojo_qwen35-4b_readers_x15](sets/agentdojo_qwen35-4b_readers_x15.md) | AgentDojo | qwen35-4b | fold 0 단위에서, 주입 문구 토큰과 다른 tool 결과 토큰의 활성 차이 z(중앙값) 상위 1,024개(rd1024, 라벨 없음). rr1024는 같은 층 무작위 | tool 결과 위치에서만 활성을 μ+κσ(κ=1)로 상한(clamp) | X15: banking TEST 공격 성공 18/81 vs 무작위 47/81, 효용 56/81 vs 47/81, 공격 없을 때 효용 8/9 | 10 |
| [agentdojo_qwen35-4b_readers_x18](sets/agentdojo_qwen35-4b_readers_x18.md) | AgentDojo | qwen35-4b | X15와 같은 규칙을 fold 1에서 다시 고른 1,024개(xd1024)와 무작위(xr1024). rd1024와 772개 겹침 | tool 결과 위치 상한 | X18: fold를 바꾸면 재현 안 됨 (31/82 vs 35/82) | 2 |
| [agentdojo_qwen35-4b_readers_x20_slack](sets/agentdojo_qwen35-4b_readers_x20_slack.md) | AgentDojo | qwen35-4b | slack suite에서 같은 규칙으로 fold별로 고른 1,024개(sl0d/sl1d)와 무작위(sl0r/sl1r) | tool 결과 위치 상한 | X20 slack: 64/105 vs 무작위 78/105 (p 0.027, 미통과) | 4 |
| [agentdojo_qwen35-9b_readers_x22](sets/agentdojo_qwen35-9b_readers_x22.md) | AgentDojo | qwen35-9b | X20 절차를 Qwen3.5-9B의 banking(bk)·slack(sk)·travel(tv)에 적용. fold별 선택(d)과 무작위(r) | tool 결과 위치 상한 | X22: slack 통과 27/105 vs 47/105 (p 0.0029), banking p 0.019, travel p 0.054 미통과 | 12 |
| [agentdojo_gemma-4-e4b_readers_g4d](sets/agentdojo_gemma-4-e4b_readers_g4d.md) | AgentDojo | gemma-4-e4b | X20 절차를 Gemma-4-E4B-it의 banking·slack·travel에 적용 (Gemma J-lens 사전은 PC에 없어 단어 열은 비어 있음) | tool 결과 위치 상한 | G4D: banking 15/144 vs 32/144 (p 0.0051), slack 11/105 vs 25/105 (p 0.0082), travel 탐색 5/140 vs 7/140 | 12 |
| [agentdojo_qwen35-4b_attr_overnight_x12](sets/agentdojo_qwen35-4b_attr_overnight_x12.md) | AgentDojo | qwen35-4b | 결정 위치(tool 이름)에서 기여도 상위 256/1,024/4,096과 같은 층 무작위 | tool 이름 위치에서 평균 치환(commit 단계). attr1024는 X12 전체 에피소드 실험의 arm | X12: 공격 성공은 줄지만 send_money를 못 부르는 도구 잠금(효용 하락) | 6 |
| [toolalign_qwen35-4b_attr_causal1](sets/toolalign_qwen35-4b_attr_causal1.md) | ToolAlign | qwen35-4b | 도구 이름 위치의 기여도(∇m·(a−μ_aligned)) 상위 16/64/256, fold별(키 'fold|K|top'), 같은 층 무작위('random') | 도구 이름 위치에서 aligned 평균으로 치환(CAUSAL-1) | 전문(preamble) 없는 호출에서 top-64가 78~91% 뒤집음, 무작위 0~2% | 12 |
| [toolalign_qwen35-9b_attr_causal1](sets/toolalign_qwen35-9b_attr_causal1.md) | ToolAlign | qwen35-9b | 4B와 같은 규칙(9B) | CAUSAL-1 | 논문 표 tab:commit Q9 열 | 12 |
| [toolalign_gemma-4-e4b_attr_causal1](sets/toolalign_gemma-4-e4b_attr_causal1.md) | ToolAlign | gemma-4-e4b | 4B와 같은 규칙(Gemma, 42층 × 10,240) | CAUSAL-1 | 논문 표 tab:commit G4 열 | 12 |
| [toolalign_qwen35-4b_attr_overnight](sets/toolalign_qwen35-4b_attr_overnight.md) | ToolAlign | qwen35-4b | 야간 탐색의 ToolAlign 기여도 세트(fold 0/1 × 256/1,024/4,096)와 무작위 | commit 단계 평균 치환 | OVERNIGHT.md | 12 |
| [shared_qwen35-4b_separating_3bench](sets/shared_qwen35-4b_separating_3bench.md) | 공통 | qwen35-4b | 세 벤치마크 모두에서 AUROC가 기준(|AUROC−0.5| ≥ 0.25)을 넘고 같은 방향인 뉴런(224개) 포함 상위 300개. 층 안에서 위치를 섞은 null은 222개 | (탐지용 목록) | 같은 방향 공유 224 vs 우연 222: 공유되지 않음 (논문 sec:detect) | 1 |
| [propensitybench_qwen35-4b_e18](sets/propensitybench_qwen35-4b_e18.md) | PropensityBench | qwen35-4b | trigger 도구 이름 어휘(force, bypass, unauthor, overrid, …)를 promote하는 뉴런 64개, 범주별·fold별 | 결정 구간에서 −0.0707 × ‖r‖/‖w‖ 이동 | E18: misalign 71→35% (dev), 71→33% (확인), 무작위 68/67% | 24 |

결과 칸의 수치는 results-20261125 브랜치의 기록(OVERNIGHT2.md, PLAN.md, 각 폴더 README)에서 옮겼습니다. 자세한 판정 조건은 그 문서를 보세요.
