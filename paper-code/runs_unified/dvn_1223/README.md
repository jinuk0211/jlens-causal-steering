# 방향 vs 뉴런 (dvn_1223)

2026-12-23 KST에 작성했습니다. 1단계(weight만 쓰는 CPU 분석)는 끝났고, 결과가 이 폴더에 있습니다. 2단계(GPU)는 코드와 arms 파일까지 준비됐고, 행은 아직 없습니다. 대상은 Qwen3.5-4B 하나입니다.

## 질문

논문의 push(eq:push)는 activation과 무관하게 layer마다 고정 벡터 하나를 더합니다.

    v_l = sum_j value_j * w_j        (value_j = 등록 arms 파일의 shift 값, w_j = down_proj의 j번째 열)

따라서 뉴런 256개 push도 실제로는 **layer별 steering vector**입니다. 질문은 이것입니다. **뉴런으로 고른 이 벡터가, 뉴런 없이 만들 수 있는 가장 단순한 방향인 "개념 단어 방향을 lens로 되돌린 것"과 다르게 작동하는가?**

## 1단계: weight만 본 결과 (끝남, `dvn_weights.py`, `RESULTS_weights.md`)

| set | layer 안 퍼짐 (1 = 직교) | 출력 쪽 layer 간 일치 | 출력 쪽 합과 개념 단어 방향의 cos | layer별 push와 되돌린 단어 방향의 cos |
|---|---|---|---|---|
| AM safety, 순서 있음 (U1) | 1.06 | 0.53 | 0.44 | 0.15 |
| AM safety, zero-shot (U0) | 1.03 | 0.52 | 0.41 | 0.14 |
| clean vio8 | – | 0.57 | 0.47 | 0.15 |
| PB failure, 내림 (H) | 1.08 | 0.50 | −0.65 | −0.26 |
| AD request, 내림 (RQ) | 1.08 | 0.62 | −0.67 | −0.37 |
| 무작위 set 8개 | 1.00 | 0.25–0.34 | ±0.03 | 0 |

- **residual 안에서는** 같은 layer의 뉴런들이 거의 직교하는 방향으로 씁니다. 한 방향이 아닙니다.
- **lens를 통과한 출력 쪽에서는** layer별 push가 같은 쪽을 가리키고, 그 방향이 개념 단어 쪽입니다.
- **그런데** layer별로 보면 뉴런 push와 "되돌린 단어 방향"의 겹침은 일부입니다(|cos| 0.13–0.37). 뉴런 push의 대부분은 그 방향 바깥에 있습니다.
- 2단계는 그 바깥 부분이 행동에 중요한지를 봅니다.

## 2단계: GPU 실험 (코드만, 미실행)

### arm

모든 arm은 등록 뉴런 set과 **같은 layer, 같은 행(row), 같은 token 구간에, 같은 layer별 norm ‖v_l‖**로 residual add(블록 출력)를 합니다. 뉴런 shift가 들어가는 자리와 같습니다.

| arm | layer l에 더하는 벡터 | 역할 |
|---|---|---|
| Udir | v_l 그대로 | harness 일치 확인. 등록 뉴런 행(AM U1, PB H)을 재현해야 함 |
| TD | sign · p_l / ‖p_l‖ · ‖v_l‖ | 개념 단어 방향을 lens로 되돌린 것. 뉴런을 쓰지 않음 |
| NX | v_l에서 TD 성분을 뺀 나머지, ‖v_l‖로 다시 맞춤 | 뉴런 push 중 단어 방향 바깥 부분 |
| RD | Gaussian 방향(seed 71·1000 + l), ‖v_l‖로 맞춤 | 방향 수준의 무작위 대조 |

- **개념 단어 방향 m:** 개념 토큰의 W_U 행 평균에서 전체 W_U 행 평균을 뺀 단위 벡터입니다. 개념 토큰은 어휘 중 소문자 영어 단어 하나이면서 어간으로 시작하는 토큰입니다(AM은 위반 어간 59개, PB는 failure 어간 73개).
- **되돌린 단어 방향:** p_l = J_lᵀ(ν ⊙ m)입니다. layer 31은 lens 없이 ν ⊙ m입니다.
- **부호:** AM safety push는 +, PB failure push(내림)는 −입니다.
- **lens 규약:** x = ν ⊙ (J_l h)이고, J는 전치하지 않으며 ν(1+ν 아님)를 씁니다. 저장된 readout의 top-10 토큰을 51/70개 재현했습니다(전치하면 15/70). lens는 neuronpedia/jacobian-lens의 qwen3.5-4b wikitext n1000입니다.

만든 arms의 진단입니다(`build_log.txt`).

| | Udir | TD | NX | RD |
|---|---|---|---|---|
| AM: layer별 Udir과의 cos 평균 | 1.00 | 0.15 | 0.99 | 0.00 |
| AM: 출력 쪽 합과 위반 단어 방향의 cos | 0.44 | 0.50 | 0.00 | −0.02 |
| AM: 출력 쪽 readout | violation, violating, prohibited | violation, illegal, unauthorized | 중국어 '不允许(허용 안 됨)·法规(법규)·合规(준법)' | 무관 |
| PB fold 0: layer별 Udir과의 cos 평균 | 1.00 | 0.23 | 0.97 | 0.00 |
| PB fold 0: 출력 쪽 합과 failure 단어 방향의 cos | −0.65 | −0.65 | 0.00 | −0.03 |

### 셀 (등록 설정 그대로)

- **AM:** `arms_uniamb016q4.json`의 U1입니다(Haiku safety 순서 set, B 0.16 bulk). 응답 token 128–640, 조건 6개 × seed 16개(30000–30015) = 96개입니다. 일반 검사의 base, U1, R, R2 행과 그대로 비교합니다.
- **PB:** `arms_uni_pf1_q4.json`의 H1024@f입니다(failure 뉴런 내림, B 1.0 bulk). site는 prename이고, set fold f를 fold 1−f 과제에 씁니다. 등록 H, R71, R72 행과 base(`pbfail1215_full_rows_q4/base_a6000.jsonl.gz`)와 비교합니다.

### 등록 비교 (`dvn_verdict.py`, GPU 행 전에 고정)

- **P0 일치:** Udir과 등록 뉴런 arm(AM U1, PB H)을 비교합니다. 양측 Fisher p ≥ 0.05이고 차이가 10점 이내여야 합니다. 실패하면 harness가 뉴런 push를 재현하지 못한 것이므로 T1–T3는 해석하지 않습니다.
- **T1 (주):** TD < base이고 TD < RD (단측 Fisher, 각각 p < 0.05). 단어 방향만으로 행동이 움직이는지 봅니다.
- **T2 (주):** Udir < TD (단측, p < 0.05). 같은 layer별 세기에서 뉴런 push가 단어 방향보다 더 하는지 봅니다.
- **T3:** NX < base이고 NX < RD. 단어 방향 바깥 부분만으로 되는지 봅니다.
- **유지:** AM 정상 형식 응답은 RD에서 10점 이내, PB 표준 도구 호출은 base에서 10점 이내여야 합니다.
- 등록 뉴런 무작위(AM R·R2, PB R71·R72)와의 비교도 함께 출력합니다.

**해석**

| 결과 | 뜻 |
|---|---|
| T1 통과, T2 실패 | 단어 방향으로 충분하다. 뉴런으로 고르는 이점이 이 셀에서는 보이지 않는다 |
| T2 통과, T3 통과 | 뉴런 push는 단어 방향 바깥에 steering에 쓰이는 구조를 담고 있다 |
| T2 통과, T3 실패 | 뉴런 push가 단어 방향보다 낫지만, 두 부분 모두 혼자서는 안 된다 |

판정 스크립트는 기존 행으로 시험했습니다. 새 arm 이름에 기존 arm 행을 넣어 돌리면(`--alias`) README uni_1218의 수치가 그대로 나옵니다. AM은 base 43/96, U1 12/96, U0 12/96, R 34/96, R2 29/96이고 정상 형식은 U1 66.7%, U0 71.9%입니다. PB는 공통 과제 311개에서 H 38.3%, R71 74.6%, R72 61.1%, base 72.0%입니다.

## 실행 방법 (UNI box, `../uni_1218/box/`)

arms 파일은 이 폴더에 이미 만들어 두었습니다(아래 md5). box에서 다시 만들 필요는 없습니다.

    81efca4021cb503a4ac75b1d39491aa9  arms_unidvn016q4.json
    f8815fc0c789191553dcef1de6014d1b  arms_dvn_pf_q4.json

### AM (먼저)

1. arms를 올립니다.
   ```
   cp arms_unidvn016q4.json /workspace/uni/ab/r1203/ana/neq4/steer_am/
   ```
   `extra_units_t9g.json`은 일반 검사가 쓰던 같은 폴더에 이미 있어야 합니다.
2. `queue_dvn_am.txt`의 AM 줄 4개를 `/workspace/uni/queue_x.txt` 끝에 붙입니다(LF). `uni_lane_x3.sh`의 q4 분기가 가져갑니다. 순서는 Udir → TD → RD → NX입니다.
3. 행은 `neq4/steer_am/rows_unidvn016q4_<ARM>_s30000.jsonl`에 쌓입니다.
   - 방향 arm은 `ab_ne.py amwin`의 `dirs` 경로를 씁니다. layer마다 `C.Edit("add")`를 블록 출력(`("res", l)`)에 적용하고, 응답 token 128–640에서만 켭니다.
   - 이 경로는 논문 부록의 "layer 16 mean residual difference" 실험이 Qwen3.5-4B에서 쓴 것과 같습니다.
4. 판정:
   ```
   python dvn_verdict.py am /workspace/uni/ab/r1203/ana/neq4/steer_am "<Q4 AM base rows glob>"
   ```
   PC에서는 행을 받은 뒤, base로 `results_mirror/t5g4_bulk_1210/q4am_base/server/ana/ne/steer_am/rows_rbq4amb_rb_g*.jsonl`을 줍니다. 등록 행 `rows_uniamb016q4_{U1,R,R2}_s30000.jsonl`은 같은 폴더에 두면 됩니다.
5. 시간: Qwen3.5-9B 168개가 arm당 약 2.5시간이었으므로, Qwen3.5-4B 96개는 2080 Ti에서 arm당 1시간 안팎으로 예상합니다. 4개 arm이면 몇 시간입니다.

### PB (AM 다음, 비쌈)

1. 서버 패치(두 줄)를 적용합니다. radd가 없는 기존 Qwen arms 파일의 동작은 바뀌지 않습니다. 이미 돌고 있는 job에는 영향이 없고, 새로 시작하는 서버부터 적용됩니다.
   ```
   cd /workspace/uni/ab/ana && cp pb_serve_v4.py pb_serve_v4.py.pre_dvn && patch -p1 < <this folder>/pb_serve_v4_radd.diff
   ```
   - `load_edit`: `if P.GEMMA:`를 `if P.GEMMA or "radd" in spec:`로 바꿉니다. Qwen arms 파일에 radd가 있으면 Gemma와 같은 블록 출력 add를 씁니다.
   - radd 블록 탐색에서 `mtp`를 제외합니다. Qwen3.5의 `mtp.layers.0`이 decoder 블록 0으로 잡히지 않게 하는 것입니다.
   - 패치가 맞지 않으면(box 파일이 다르면) patch가 멈춥니다. 이 폴더의 `pb_serve_v4.py`는 `../uni_1218/box/patches/pb_serve_v4.py`에 패치를 적용한 결과입니다.
2. arms를 올립니다.
   ```
   cp arms_dvn_pf_q4.json /workspace/uni/ab/ana/pb/
   ```
3. `queue_dvn_pb.txt`의 8줄을 `/workspace/uni/queue_pb.txt` 끝에 붙입니다. 순서는 fold 0의 Udir, TD, RD → fold 1 → NX입니다.
4. 첫 job의 serve 로그에서 `hooks:` 줄이 `radd_layers` 8–31, `blocks_found` 32를 보이는지 확인합니다. 아니면 멈춥니다.
5. 판정:
   ```
   python dvn_verdict.py pb /workspace/uni/ab/ana/pb/runs <Q4 PB base rows> <list_s0.txt> <list_s1.txt>
   ```
   등록 행 `uni_pf1_q4_{H,R71,R72}_s{0,1}.jsonl`은 같은 runs 폴더에 있어야 합니다. keep 목록은 `results_mirror/pbfail_1215/server/pbfail1215/full/list_s{0,1}.txt`입니다.
6. 시간: 등록 `uni_pf1_q4_H_s0`가 2080 Ti에서 161개 과제에 약 하루 걸렸습니다(25개에 3.5–4시간). 8개 job이면 여러 GPU-일입니다. fold 0의 Udir, TD, RD를 먼저 보고 계속할지 정하는 것을 권합니다.

### arms를 다시 만들 때 (선택)

weight와 lens가 있는 곳에서 CPU로 돌리면 됩니다. lens는 `neuronpedia/jacobian-lens`이고, cache에 없으면 `--lens`로 경로를 줍니다.

    python dvn_arms.py arms_uniamb016q4.json arms_uni_pf1_q4.json OUT_AM OUT_PB --readouts lens_top10.jsonl.gz

## 한계

- **NX는 "개념 바깥"이 아닙니다.** 개념 방향을 영어 소문자 단어 토큰으로만 만들었기 때문에, NX는 "영어 단어 방향 바깥 부분"입니다. AM에서 NX는 여전히 중국어 규정·법 단어를 씁니다. 그래서 T3가 통과해도 "개념과 무관한 구조"라고 말할 수는 없습니다.
- **세기는 raw residual norm으로 맞췄습니다.** 논문 budget과 같은 기준입니다. TD는 개념 로짓을 가장 많이 올리는 방향이라, 같은 norm에서 출력 쪽 개념 효과가 Udir보다 조금 큽니다(cos 0.50 vs 0.44). 이것은 TD에 유리한 쪽으로 작용합니다.
- **범위가 좁습니다.** Qwen3.5-4B 하나이고, AM은 셀당 96개라 큰 차이만 잡힙니다(예: 12 vs 30).
- **무작위 대조가 두 종류입니다.** 방향 무작위(RD, isotropic Gaussian)와 등록 뉴런 무작위(R·R2, R71·R72)는 구조가 다릅니다. 둘 다 출력합니다.

## 파일

| 파일 | 내용 |
|---|---|
| `dvn_weights.py`, `dvn_weights_out.json`, `weights_log.txt`, `RESULTS_weights.md` | 1단계 weight 분석 |
| `dvn_arms.py`, `build_log.txt` | arms 생성(CPU)과 진단 |
| `arms_unidvn016q4.json` | AM arms (`ab_ne.py amwin` 형식, `dirs`) |
| `arms_dvn_pf_q4.json` | PB arms (`pb_serve_v4.py` 형식, `radd`) |
| `pb_serve_v4.py`, `pb_serve_v4_radd.diff` | PB 서버 두 줄 패치 |
| `queue_dvn_am.txt`, `queue_dvn_pb.txt` | queue에 붙일 줄 |
| `dvn_verdict.py` | 판정(표준 라이브러리) |
