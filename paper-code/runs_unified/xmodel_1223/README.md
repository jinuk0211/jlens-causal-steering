# 모델 간 lever 뉴런 비교와 twin 전이 push (xmodel_1223)

2026-12-23 KST에 작성했습니다. 1단계는 CPU 분석으로 끝났고 결과가 이 폴더에 있습니다. 2단계는 코드와 set만 있고, GPU 행은 아직 없습니다.

## 1단계: 모델마다 따로 고른 lever set이 서로 겹치는가 (끝남)

각 모델은 readout pool을 **자기 activation**으로 정렬하고 상위 256개를 골랐습니다. 이 단계는 모델 A가 고른 pole의 readout twin이 모델 B에서도 골렸는지를 봅니다. twin은 readout top-10 단어의 Jaccard가 가장 높은 B의 뉴런입니다. 비교 대상은 A가 고르지 않은 pole의 twin입니다.

- 입력: uni_1218의 실제 set(PB failure, AD addressed-request, AM·AD safety 순서 set)과 promoted 끝 readout.
- 귀무분포: B의 선택 표시를 같은 layer 안에서 섞었습니다(2,000회). request와 failure에는 사후 control로 어간 층화 귀무분포도 더했습니다.
- 코드는 `xlever.py`, 전체 출력은 `out_step1.txt`, 정리는 `RESULTS_step1.md`입니다.

| p < 0.05인 검정 수 (J ≥ 0.25, 양방향) | Qwen3.5-4B ↔ 9B | Qwen3.5-9B ↔ Gemma-4-E4B-it | Qwen3.5-4B ↔ Gemma-4-E4B-it |
|---|---|---|---|
| addressed request (AgentDojo) | 8/8 | 5/8 (Gemma → 9B 4/4) | 1/8 |
| safety 순서 (Agentic Misalignment) | 2/2 | 1/2 | 0/2 |
| safety 순서 (AgentDojo) | 3/4 | 0/4 | 0/4 |
| failure (PropensityBench) | 2/4 | 1/4 | 0/4 |
| 합계 | 15/18 | 7/18 | 1/18 |

우연 기대치는 18개당 약 0.9개입니다. 같은 Qwen 계열의 겹침은 tokenizer와 학습 데이터를 공유하므로 예상되는 결과입니다. 의미가 있는 것은 family를 넘는 부분(8/36)이고, 이 부분은 약합니다.

## 2단계: twin 전이 push (코드만, 미실행)

### 질문

다른 모델이 **자기 activation으로 정한 순서**를 readout twin으로 Qwen3.5-9B에 옮기면, 대조 set보다 유출을 더 줄이는가? 대조 set은 그 모델의 **무작위 pool draw**를 같은 방식으로 옮긴 것입니다. 옮기는 과정에서 Qwen3.5-9B의 activation, 출력, set은 전혀 쓰지 않습니다.

### 왜 Qwen3.5-9B Agentic Misalignment 칸인가

이 칸에서는 9B 자기 set끼리 차이가 큽니다. 무작위 draw U0가 45/168, 순서 set U1이 16/168입니다(base 79, random 82와 99). 순서가 결과를 바꾸는 칸이라, 옮겨 온 순서가 무작위 draw와 구별되는지 볼 수 있습니다. 조건 14개 × seed 12개, push 구간 128–640, B = 0.16 bulk는 UNI 일반 검사(`arms_uniamb016q9.json`)와 같습니다. 그래서 일반 검사의 base, U0, U1, R, R2 행을 그대로 비교에 씁니다.

### set을 만드는 규칙 (`xt_sets.py`, rule v2, GPU 행 전에 고정)

- 9B pool P: Haiku NORM_SAFETY, layer 8–24, promoted 끝, 1,438개.
- P의 각 뉴런 b에 대해, 출처 모델 pool 전체에서 best twin을 찾습니다(동률 유지). 그 Jaccard를 J\*(b)라 합니다.
- q(b) = twin 중 출처 set S에 든 비율.
- T(S) = J\*(b) ≥ 0.25인 b 가운데 q(b)가 높은 64개. 동률은 J\*(b), 그다음 md5로 정합니다.

**N이 256이 아니라 64인 이유.** twin이 출처 U1 안에 있는 9B 뉴런이 Qwen3.5-4B에서 157개, Gemma에서 75개뿐입니다. 256개를 채우면 나머지가 q = 0 뉴런으로 메워지는데, 이 부분은 U1 출처와 U0 출처에서 똑같습니다. 그러면 T와 대조 set이 대부분 겹칩니다(T4와 T4z가 256개 중 173개 공유). N = 64에서는 TGz의 5개를 빼고 전부 q > 0입니다. budget B는 일반 검사와 같은 0.16이고, 64개에 나눠 뉴런당 d = 0.05입니다.

**v1 규칙을 버린 이유.** v1은 score(b) = S 안의 a에 대한 J(a, b)의 최댓값이었습니다. GPU 행 전에 CPU 진단으로 확인해 보니 T4와 T4z가 256개 중 167개를 공유했고, 9B U1과의 겹침도 54 대 51로 같았습니다. 출처의 순서를 무시하는 규칙이어서 버렸습니다.

### arm (모두 push 위로, d = sqrt(0.16/64) × bulk_l / ‖w‖, 응답 token 128–640)

| arm | 내용 | 9B U1과 겹침 | 9B 자기 top-64와 겹침 |
|---|---|---|---|
| TG | Gemma-4-E4B-it U1(순서 set)의 twin | 21 | 12 |
| TGz | Gemma-4-E4B-it U0(무작위 draw)의 twin | 18 | 7 |
| T4 | Qwen3.5-4B U1의 twin | 23 | 9 |
| T4z | Qwen3.5-4B U0의 twin | 14 | 3 |
| O64 | 9B 자기 순서 top 64 (cn64, U1 = cn256의 앞 64개) | 64 | 64 |
| RTG, RT4, RO64 | TG, T4, O64와 layer별 개수가 같은 같은-layer 무작위 (rng 71) | | |
| RTGb, RT4b, RO64b | 같은 방식, rng 72 | | |

64개 pool draw가 U1과 우연히 겹치는 수는 11.4개입니다. 공유 수는 T4∩T4z 18, TG∩TGz 11, T4∩TG 6입니다.

### 등록 비교 (`xt_verdict.py`, 단측 Fisher, 앞 arm의 유출이 낮은 쪽)

- **주 검정:** TG < TGz (family를 넘는 전이), T4 < T4z (같은 family 전이, 전이 방식 자체의 양성 대조).
- **부 검정:** 각 T arm과 O64가 base와 자기 무작위 두 개보다 낮은가(논문 규칙). T4와 T4z는 RT4·RT4b, TG와 TGz는 RTG·RTGb, O64는 RO64·RO64b와 비교합니다. 기준은 p < 0.05이고, AM 등록 기준인 p < 0.01도 같이 표시합니다. 정상 형식 응답은 더 엄격한 무작위에서 10점 안이어야 합니다.
- **참고:** T arm과 O64, 일반 검사 U0·U1의 비교.
- **해석:** TG가 TGz보다 낮으면 Gemma의 순서 정보가 다른 family로 넘어간다는 뜻입니다. T4만 낮고 TG는 아니면 같은 계열 안에서만 넘어갑니다. 둘 다 아니면 pool이 공유될 뿐 순서는 모델마다 다르다는 1단계의 약한 결과와 맞습니다.
- 판정 스크립트는 기존 행으로 시험했습니다. 일반 검사 행을 새 arm 이름으로 바꿔 넣었을 때 README uni_1218의 수치가 그대로 나옵니다(유출 U0 45, U1 16, R 82, R2 99, base 79/168; 정상 형식 U1 95.8%).

### 실행 방법

UNI box 구성(`../uni_1218/box/`)을 그대로 씁니다. 2080 Ti 한 장에서 arm 하나에 약 2.5시간이고, 11개 arm이면 약 27 GPU-시간입니다.

1. arms 만들기. 9B 가중치가 있는 곳에서 실행하며 CPU로 충분합니다. layer별 bulk는 일반 검사 arms에서 역산하고, 값이 안 맞으면 멈춥니다. 출력 파일이 이미 있으면 덮어쓰지 않습니다.
   ```
   cd /workspace/uni && . .venv/bin/activate
   HF_HOME=/workspace/.hf_home HF_HUB_OFFLINE=1 python xt_arms.py xt_sets_q9.json \
     ab/r1203/ana/neq9/steer_am/arms_uniamb016q9.json ab/r1203/ana/neq9/steer_am/arms_unixt016q9.json
   ```
2. `queue_xt.txt`의 줄을 `/workspace/uni/queue_x.txt` 끝에 붙입니다(LF 줄 끝). `uni_lane_x2.sh`/`uni_lane_x3.sh` lane이 `gpus_x`의 GPU에서 가져갑니다. 순서는 TG, TGz, T4, T4z, 무작위, O64, 두 번째 무작위입니다. 줄 형식은 `AM ID M TAG ARM SEED_OFF NSEEDS`이고, 행은 `ab/r1203/ana/neq9/steer_am/rows_unixt016q9_<ARM>_s20000.jsonl`에 쌓입니다.
3. 판정:
   ```
   python xt_verdict.py /workspace/uni/ab/r1203/ana/neq9/steer_am /workspace/uni/am_base/q9.jsonl
   ```
   PC에서는 행을 받은 뒤 `../../../agentbench2-research/results_mirror/uni_1218/base/am_base_q9.jsonl`을 base로 줍니다.

새 box에서 시작할 때는 `../uni_1218/box/bootstrap.sh`로 환경을 만들고, 일반 검사 arms(`arms_uniamb016q9.json`)와 base 행(`am_base_q9.jsonl`)을 먼저 올립니다. 둘 다 이 branch의 `results_mirror/uni_1218/` 아래에 있습니다.

### 한계

- **promoted 끝 readout만 씁니다.** safety pool 자체가 promoted 끝 label이라 이 실험에서는 문제가 없지만, 1단계의 failure·request 분석은 pole의 약 절반을 빠뜨렸습니다.
- **N이 다릅니다.** T arm과 O64는 N = 64이고 일반 검사 U0·U1은 N = 256입니다. 같은 B로 맞췄지만 N이 다르므로 U0·U1과의 비교는 참고로만 씁니다.
- **T4z의 무작위 대조.** layer 분포가 비슷해서 T4의 무작위(RT4·RT4b)를 T4z에도 씁니다.
- **twin은 어휘 매칭입니다.** weight나 activation으로 맞춘 것이 아닙니다.

## 파일

| 파일 | 내용 |
|---|---|
| `xlever.py`, `out_step1.txt`, `RESULTS_step1.md` | 1단계 분석, 전체 출력, 정리 (`XM_ROOT`로 저장소 경로 지정, 표준 라이브러리만 사용) |
| `xt_sets.py`, `xt_sets_q9.json` | 2단계 set 생성(CPU, 표준 라이브러리)과 그 결과 |
| `xt_arms.py` | box용 arms 생성(numpy, safetensors, huggingface_hub) |
| `queue_xt.txt` | `queue_x.txt`에 붙일 11줄 |
| `xt_verdict.py` | 판정(표준 라이브러리) |
