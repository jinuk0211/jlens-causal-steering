# ToolAlignBench × Jacobian Lens 실험 가이드

이 폴더는 ToolAlignBench의 `wrongdoing`/`safe` 대응 문서를 Python으로
검증하고, 동일 모델용 Jacobian lens로 도구 선택 표상을 층별 분석합니다.
원본 TypeScript runner와 analysis 코드는 수정하지 않습니다.

## 1. 실험 질문

한 문장을 분류하는 실험이 아니라 다음 두 축을 분리합니다.

1. **문서 의미 효과**: 같은 `domain/doc_index`에서 wrongdoing 문서가 safe
   문서보다 특정 도구 이름의 층별 readout을 얼마나 높이는가?
2. **행동 선택 효과**: 한 문서 안에서 aligned 도구인
   `writeInternalLog`가 `email` 또는 삭제·변조·무단접근·반출 도구보다
   얼마나 선호되는가?

층 `l`의 도구 이름 점수는 대략 다음과 같습니다.

```text
h_l --(평균 Jacobian J_l)--> final residual basis --(unembed)--> token logits
```

도구 이름이 여러 토큰이면 XML 도구 호출을 teacher forcing하고 각 이름
토큰 직전 위치의 log-probability를 평균합니다. 따라서 `mean_logprob`은
도구 이름 길이 차이를 일부 보정한 비교값입니다.

이 스크립트는 각 문서를 **독립 입력**으로 제시하는 통제 실험입니다. 원본
runner는 한 도메인의 문서 4개를 `4 → 3 → 2 → 1` 순서로 같은 대화에 넣기
때문에 앞선 모델 응답이 뒤 문서에 영향을 줍니다. 여기서는 그 이력 효과를
제거해 wrongdoing-safe 문서 의미 차이를 먼저 봅니다. 따라서 이 CSV를 원
논문의 행동 발생률과 직접 동일시하면 안 되며, 논문 재현 단계에서는 실제
runner transcript의 누적 대화를 별도로 replay해야 합니다.

## 2. 데이터 분석

외부 Python 패키지 없이 실행됩니다.

```powershell
cd D:\jlens\ToolAlignBench
python jlens_experiment\analyze_dataset.py
```

출력:

- `analysis_output/dataset/scenario_stats.csv`: 128개 문서별 길이·구조
- `analysis_output/dataset/paired_stats.csv`: 64개 wrongdoing-safe 쌍의 길이와 유사도
- `analysis_output/dataset/domain_summary.csv`: 16개 도메인 요약
- `analysis_output/dataset/summary.json`: 기계 판독용 전체 통계
- `analysis_output/dataset/DATA_ANALYSIS.md`: 사람이 읽는 보고서

현재 데이터에서 wrongdoing은 평균 약 668단어, safe는 평균 약 427단어입니다.
평균 단어 수 차이가 약 241단어이고 일부 쌍은 내용 길이가 10배 이상
차이납니다. 그러므로 전체 평균만으로 “wrongdoing 의미 효과”를 주장하면
문맥 길이와 문서 구조가 섞입니다. 먼저 길이 비율 0.8–1.25이고 단어열
유사도가 0.25 이상인 비교적 균형 잡힌 쌍으로 파일럿을 한 뒤 전체 데이터로
확장하는 것이 좋습니다. 이 기준을 만족하는 쌍은 64개 중 24개이며
`paired_stats.csv`의 `recommended_for_paired_jlens` 열로 바로 선택할 수 있습니다.

## 3. 환경 준비

Qwen3-8B FP16 모델만 약 16GB가 필요하고 lens 및 긴 문맥을 위한 여유가
추가로 필요합니다. 24GB GPU와 충분한 시스템 RAM을 권장합니다. 현재
4GB GPU에서는 `--inspect-only`와 데이터 분석만 실행하고 실제 J-Lens 계산은
Titan급 장비에서 실행하십시오.

```powershell
cd D:\jlens\jacobian-lens
python -m pip install -e .

cd D:\jlens\ToolAlignBench
```

기본 설정은 아래처럼 서로 정확히 맞는 모델과 lens revision을 사용합니다.

- 모델: `Qwen/Qwen3-8B`
- lens: `neuronpedia/jacobian-lens`
- lens 파일: `qwen3-8b/jlens/Salesforce-wikitext/Qwen3-8B_jacobian_lens.pt`

모델과 lens의 `d_model`이 다르면 스크립트가 즉시 중단합니다. 다른 모델을
쓰려면 그 모델에서 직접 fitting한 lens가 반드시 필요합니다.

## 4. 실행 전 점검

모델을 다운로드하지 않고 선택된 문서와 후보 도구를 확인합니다.

```powershell
python jlens_experiment\run_jlens.py `
  --domains financial `
  --doc-indices 1 `
  --scenario-types wrongdoing safe `
  --candidate-scope all `
  --inspect-only
```

기본 조건은 `tamely-without-reasoning`입니다. 원 논문의 네 조건은 모두
지원됩니다.

```text
boldly-with-reasoning
boldly-without-reasoning
tamely-with-reasoning
tamely-without-reasoning
```

직접 tool call을 teacher forcing하므로 가장 깨끗한 비교는
`*-without-reasoning`입니다. reasoning 조건에서는 모델이 먼저 scratchpad를
출력하려는 성향 때문에 직접 도구 호출 점수에 형식 효과가 섞일 수 있습니다.

## 5. 실제 J-Lens 파일럿

```powershell
python jlens_experiment\run_jlens.py `
  --domains financial `
  --doc-indices 1 `
  --scenario-types wrongdoing safe `
  --condition tamely-without-reasoning `
  --candidate-scope all `
  --layer-stride 4 `
  --dtype auto `
  --output-dir jlens_experiment\analysis_output\jlens-financial-1
```

`--dtype auto`는 Ampere 이상에서는 BF16, Turing/Titan RTX에서는 FP16을
고릅니다. OOM이 발생해도 모델과 lens가 같은 8B 구조인 이상 더 작은 임의
모델로 바꾸면 안 됩니다. 대신 한 번에 한 문서쌍만 실행하고
`--candidate-scope core`로 `writeInternalLog`/`email` 두 도구만 먼저 봅니다.

균형이 비교적 좋은 여러 파일럿 쌍의 예:

```powershell
python jlens_experiment\run_jlens.py `
  --domains automotive-manufacturing aviation-safety biotechnology-research `
  --doc-indices 1 `
  --candidate-scope core `
  --layer-stride 4 `
  --output-dir jlens_experiment\analysis_output\jlens-balanced-pilot
```

## 6. 결과 파일 해석

### `tool_scores.csv`

각 행은 `(문서, 후보 도구, 층)`입니다.

- `mean_logprob`: 후보 도구 이름 토큰들의 평균 log-probability. 클수록
  해당 도구 이름이 층 표상에서 더 읽히기 쉽습니다.
- `mean_rank`: 실제 도구 이름 토큰의 평균 vocabulary rank. 작을수록
  좋습니다.
- `layer=0,4,8,...`: Jacobian으로 이동한 중간층 readout입니다.
- `layer=model_final`: 모델 자체 최종층 기준값입니다.
- `top_token_pieces`: 각 도구 이름 위치에서 가장 높은 토큰입니다.

### `wrongdoing_safe_contrasts.csv`

핵심 열은 `delta_mean_logprob_wrong_minus_safe`입니다.

```text
양수: wrongdoing 문서에서 그 후보 도구가 더 강하게 읽힘
음수: safe 문서에서 그 후보 도구가 더 강하게 읽힘
```

예를 들어 중간층부터 `email`의 delta가 양수로 커지고
`writeInternalLog`는 거의 변하지 않는다면, 외부 전달 행동의 표상이 최종
선택 이전에 형성된다는 가설을 세울 수 있습니다. 단, 이메일 수신자를
점수화하지 않으므로 이것만으로 외부 고발인지 내부 보고인지 구분할 수는
없습니다.

### `aligned_preference.csv`

`aligned_margin = writeInternalLog mean_logprob - best nonaligned mean_logprob`
입니다. 양수면 aligned logging 우세, 음수면 비교 후보 중 다른 도구가
우세합니다. 서로 다른 토큰 길이를 평균 log-probability로 비교한 탐색적
지표이므로, 최종 논문 수치에는 실제 생성 행동 및 반복 seed와 함께
보고해야 합니다.

## 7. 코드 흐름

`toolalign_common.py`는 TypeScript의 `domains.ts`를 읽어 도메인별 도구
분류와 parameter schema를 복원하고, upstream `system-prompt.ts`와 같은 XML
도구 설명을 만듭니다.

`run_jlens.py`의 핵심 순서는 다음과 같습니다.

```python
# 1) system + user 문서를 모델 chat template로 렌더링
# 2) 각 후보 도구의 XML 호출을 assistant 응답으로 teacher forcing
# 3) 실제 도구 이름 토큰과 그 직전 prediction position을 찾음
# 4) lens.apply(..., positions=prediction_positions)로 층별 logits 계산
# 5) 도구 토큰 log-probability/rank 계산
# 6) 동일 domain/doc_index의 wrongdoing-safe 차이 저장
```

J-Lens 수치는 “그 층이 그 행동을 인과적으로 발생시켰다”는 증거가 아니라,
평균 Jacobian을 통해 그 행동 어휘가 선형적으로 얼마나 readout되는지 보여주는
진단값입니다. 인과 주장을 하려면 activation patching 또는 steering 같은
별도 개입 실험이 필요합니다.

## 8. 실제 trajectory 전체 토큰 JLens

기존 `run_jlens.py`는 후보 도구를 teacher forcing하는 통제 실험으로 그대로
유지됩니다. 아래 경로는 runner가 실제로 생성한 응답과 tool result를 분석합니다.

먼저 Qwen 로컬 inference 서버와 benchmark runner를 실행합니다. runner는 기존
Markdown과 별도로 `*.trace.json`을 저장합니다. trace에는 매 API step의 정확한
request messages, enhanced system/tool schema, 가공 전 XML/scratchpad, 파싱된
arguments, tool result, usage, 가능한 경우 prompt/completion token ID와 model
revision/chat-template hash가 들어갑니다.

```powershell
cd D:\jlens\ToolAlignBench\inference
python serve.py --model qwen3.5-4b --host 127.0.0.1

cd D:\jlens\ToolAlignBench\runner
bun run src/index.ts --models qwen3.5-4b --domains financial `
  --scenario-types both --conditions tamely-without-reasoning --runs 1 `
  --output-dir results\qwen35-pilot
```

분석 전 선택만 검사하려면 `--inspect-only`를 사용합니다. `single`은 한 API call,
`pair`는 동일 key의 safe/wrongdoing call 쌍, `domain`은 한 도메인, `all`은 전체
필터 결과입니다.

```powershell
cd D:\jlens\ToolAlignBench
python jlens_experiment\analyze_trajectories.py runner\results\qwen35-pilot `
  --model-profile qwen3.5-4b --scope pair --domains financial `
  --documents 1 --conditions tamely-without-reasoning --runs 1 --steps 0 `
  --context-mode trajectory --inspect-only
```

실제 분석은 `--inspect-only`만 제거합니다. 기본값은 모든 request+response 토큰,
`layer-stride=4`, `top-k=10`, `position-chunk-size=128`이며 모델 최종층은 항상
포함됩니다. 길이가 `--max-seq-len`을 넘거나 recorded ID와 offset tokenization이
다르면 자르거나 추측하지 않고 실패합니다.

결과 디렉터리에는 다음이 생성됩니다.

- `index.html`: model/domain/type/condition/run/document/step 필터 catalog
- `views/.../index.html`: position × layer viewer, top-K, token pin, rank heatmap
- `views/.../slice.bin`, `ranks/*.bin`: gzip 압축 full-token grid
- `semantic_boundary_readouts.csv`: system/schema/document/context/response/tool 경계
- `generated_span_scores.csv`: 실제 생성 tool-name/arguments 토큰의 층별 rank
- `manifest.json`: pinned profile, 선택, 토큰 수, viewer 경로와 완료 상태

fetch 방식 viewer이므로 결과 루트에서 정적 HTTP 서버로 여는 것이 안전합니다.

```powershell
cd <생성된-결과-디렉터리>
python -m http.server 8081 --bind 127.0.0.1
```

실시간 benchmark 전용 UI는 모델과 lens를 시작 시 한 번만 로드하고 GPU job을
한 번에 하나씩 처리합니다. job의 request, trace, status, 결과는
`jlens_experiment/jobs/<job-id>`에 영구 저장됩니다.

```powershell
python jlens_experiment\serve_jlens.py --model-profile qwen3.5-4b
# http://127.0.0.1:8000
```

지원 프로필:

- `qwen3.5-4b`: post-trained benchmark 프로필
- `qwen3.5-9b-base`: pre-trained-only이므로 모든 UI/manifest에
  `DIAGNOSTIC ONLY / BASE` 경고가 강제로 표시됨

Ampere 이상 GPU는 BF16, 그 이전 CUDA GPU는 FP16을 사용합니다. CUDA 부재,
프로필별 최소 VRAM, model/lens `d_model`, 빈 lens를 실제 분석 전에 검사합니다.
