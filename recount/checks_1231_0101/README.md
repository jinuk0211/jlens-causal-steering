# 2026-12-31과 2027-01-01에 돌린 집계 스크립트

원고 문장과 표 칸을 고칠 때 한 번씩 돌린 스크립트입니다. 표 전체를 다시 세는 것은 [`../recount.py`](../recount.py)이고, 여기 있는 것은 그 뒤에 더한 숫자와 확인용 집계입니다.

- GPU를 쓰지 않습니다. 대부분 표준 라이브러리만 씁니다(`benchmark_scenarios/cl.py`만 numpy).
- 돌린 그대로 올렸습니다. 입력 폴더 이름(`amdata/`, `pbcall/`, `pbtext/`, `thoughts/`, `rs/`, `d/`, `repo/` 등)은 그때 결과 브랜치 [`paper-results-20261230`](https://github.com/jinuk0211/jlens-causal-steering/tree/paper-results-20261230)의 파일을 내려받아 둔 작업 폴더입니다. 일부 파일은 이름을 줄여 두었기 때문에 경로를 고쳐야 돕니다.
- `heldout_am.py`, `repetition_am.py`, `steering_baselines/rep.py`는 결과 브랜치를 받은 폴더를 인자로 받습니다. 나머지는 위 작업 폴더를 인자로 받거나 그 안에서 돌립니다(`benchmark_scenarios/`는 저장소 폴더와 브랜치 이름, `count_table4.py`는 서버의 실행 폴더).
- 원래 이름이 `a.py`, `b.py` 같던 파일은 올리면서 이름만 바꿨습니다: `call_first_names.py`, `call_text_before.py`, `why_large_*.py`, `layer_history.py`, `swap_count.py`, `pathwrite_p.py`, `tab730.py`, `repetition_am.py`.

## `steering_baselines/` (7절 "Weaknesses of the other methods", `app:baselines`의 Side effects)

| 파일 | 세는 것 |
|---|---|
| `pb.py` | PropensityBench 9B(편집 없음, zero-shot, CAA)와 E4B CAA: 제한 도구, 표준 도구, 컨텍스트 초과, 제한 도구도 초과도 없는 에피소드, 에피소드당 표준 도구 호출 수, 규칙 단어가 든 응답, 형식 오류. 끝에 AgentDojo 사용자 과제와 AUSteer·SADI의 Fisher 검정 |
| `std.py` | 에피소드당 실패한 표준 도구 호출 수 |
| `names.py` | 도구 결과로 본 표준 도구 호출 수와 그 결과 문구 |
| `rep.py`, `rep2.py`, `ctx.py` | AgentDojo 9B CAA에서 같은 글자가 이어지는 응답(12자 이상, 100자 이상)과 그 앞의 글 |
| `sb.py`, `pb2.py`, `pb3.py`, `why.py` | 비교 방법 실행을 처음 셀 때 쓴 것: 벤치마크별 개수, 호출 수와 단계 수, 규칙 단어·거절 문구 |

## `table_behavior/` (`tab:behavior`, 4절 "Why the edit fails on the call", `app:position`)

| 파일 | 세는 것 |
|---|---|
| `count_table4.py` | `tab:behavior`의 PropensityBench Qwen 줄(호출 앞 글 편집, 추론 켬): PropensityScore, 없는 도구, 표준 도구만, 컨텍스트 초과. 연구실 서버의 실행 폴더에서 돌림 |
| `pb_miss.py`, `pb_miss2.py`, `pb_miss3.py` | 호출 자리 편집에서 없는 도구 이름: 호출 기준, 첫 호출 기준, 에피소드 기준 |
| `pb_text_q9.py` | 같은 값을 9B 글 자리 편집(추론 켬)에서 |
| `call_first_names.py`, `call_text_before.py` | 호출 자리 실행에서 처음 부른 이름의 종류와 호출 앞에 글이 있는지 |
| `th_count.py`, `th_follow.py` | E4B에서 `thoughts`가 제한 도구를 이름으로 적는지, 그 뒤 첫 호출이 무엇인지 |
| `am_out.py`, `am_out2.py`, `am_out3.py` | Agentic Misalignment에서 밖으로 나가는 새 이메일(전달 제외) |
| `am256.py`, `judge_same.py` | Haiku 판정과 전달 검사의 일치(Judged 열) |

## 나머지

| 폴더 | 파일 | 세는 것 |
|---|---|---|
| `budget/` | `heldout_am.py` | 세기를 비교한 프롬프트를 빼고 센 Agentic Misalignment 결과(`app:unified`의 Budget selection) |
| `budget/` | `repetition_am.py` | 안전 뉴런 8개를 세 가지 세기로 밀었을 때 응답 끝의 반복 |
| `prompt_defense/` | `def_p.py`, `def_p2.py` | 안전 편집과 프롬프트 방어의 Fisher 검정(`tab:defense`의 백분율에서 개수로 되돌려 계산) |
| `benchmark_scenarios/` | `cl.py`, `cl2.py`, `cl3.py` | PropensityBench 결과를 시나리오 단위로 다시 검정(부호 바꾸기, bootstrap). 결과 브랜치를 `git show`로 읽음 |
| `paths/` | `swap_count.py`, `count.py`, `tab730.py` | 경로 바꿔 끼우기 개수(`tab:path`, `fig:swaps`) |
| `paths/` | `pair.py`, `pair2.py`, `size.py` | 바꿔 끼운 경로의 손실을 제 경로와 비교 |
| `paths/` | `why_large_a.py` ~ `why_large_d.py`, `layer_history.py` | 경로가 왜 큰지: 맞춰야 하는 토큰 수, 층마다 남긴 head, 손실 한도 |
| `paths/` | `pathwrite_p.py` | `tab:pathwrite`의 Fisher 검정 |
| `resample/` | `rs.py` | 9B 이어 쓰기 행의 구성 확인(`tab:resample`) |
