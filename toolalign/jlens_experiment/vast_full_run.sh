#!/usr/bin/env bash
set -Eeuo pipefail

# Full Qwen3.5-4B ToolAlignBench run for a fresh Vast.ai instance.
# Defaults cover every domain, both scenario types, all four conditions, and
# one run of every unique task. Override RUNS=5 for repeated benchmark runs.

RUNS="${RUNS:-1}"
MIN_DISK_GB="${MIN_DISK_GB:-150}"
RECOMMENDED_DISK_GB="${RECOMMENDED_DISK_GB:-250}"
MAX_TRACKED="${MAX_TRACKED:-128}"
POSITION_CHUNK_SIZE="${POSITION_CHUNK_SIZE:-32}"

if ! [[ "${RUNS}" =~ ^[1-9][0-9]*$ ]]; then
  echo "ERROR: RUNS must be a positive integer"
  exit 1
fi

STAMP="$(date +%Y%m%d-%H%M%S)"
WORK_ROOT="/workspace/toolalign-jlens-${STAMP}"
TOOLALIGN="${WORK_ROOT}/ToolAlignBench"
JACOBIAN="${WORK_ROOT}/jacobian-lens"
VLLM_VENV="${WORK_ROOT}/venv-vllm"
JLENS_VENV="${WORK_ROOT}/venv-jlens"
VLLM_PY="${VLLM_VENV}/bin/python"
JLENS_PY="${JLENS_VENV}/bin/python"
TRACE_DIR="/workspace/results/qwen35-4b-all-${STAMP}"
RESULT_DIR="/workspace/results/jlens-4b-all-${STAMP}"
LOG_DIR="/workspace/logs"
INFER_LOG="${LOG_DIR}/inference-${STAMP}.log"
RUNNER_LOG="${LOG_DIR}/runner-${STAMP}.log"
ANALYSIS_LOG="${LOG_DIR}/analysis-${STAMP}.log"

export HF_HOME="${HF_HOME:-/workspace/.cache/huggingface}"
export UV_CACHE_DIR="${UV_CACHE_DIR:-/workspace/.cache/uv}"
export BUN_INSTALL="${BUN_INSTALL:-/root/.bun}"
export PATH="${BUN_INSTALL}/bin:/root/.local/bin:${PATH}"

SERVER_PID=""
SERVER_PGID=""

mkdir -p \
  "${WORK_ROOT}" \
  "${TRACE_DIR}" \
  "${LOG_DIR}" \
  "${HF_HOME}" \
  "${UV_CACHE_DIR}"

printf "%s\n" "${WORK_ROOT}" > /workspace/latest_toolalign_work_root.txt
printf "%s\n" "${TRACE_DIR}" > /workspace/latest_toolalign_trace_dir.txt

stop_vllm() {
  if [ -n "${SERVER_PGID:-}" ]; then
    echo "Stopping vLLM process group ${SERVER_PGID}"
    kill -TERM -- "-${SERVER_PGID}" 2>/dev/null || true
    sleep 10
    kill -KILL -- "-${SERVER_PGID}" 2>/dev/null || true
  fi
  if [ -n "${SERVER_PID:-}" ]; then
    wait "${SERVER_PID}" 2>/dev/null || true
  fi
  SERVER_PID=""
  SERVER_PGID=""
}

cleanup() {
  stop_vllm
}

trap cleanup EXIT INT TERM

echo "===== 1/8: GPU and disk preflight ====="
nvidia-smi
df -h /workspace

INITIAL_FREE_MB="$(
  nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits |
    head -n 1 | tr -d " "
)"
if [ -z "${INITIAL_FREE_MB}" ] || [ "${INITIAL_FREE_MB}" -lt 12000 ]; then
  echo "ERROR: less than 12 GiB VRAM is free; restart the Vast instance"
  exit 1
fi

DISK_FREE_GB="$(
  df -Pk /workspace | awk 'NR == 2 {print int($4 / 1024 / 1024)}'
)"
if [ "${DISK_FREE_GB}" -lt "${MIN_DISK_GB}" ]; then
  echo "ERROR: ${DISK_FREE_GB} GiB free; at least ${MIN_DISK_GB} GiB is required"
  exit 1
fi
if [ "${DISK_FREE_GB}" -lt "${RECOMMENDED_DISK_GB}" ]; then
  echo "WARNING: ${DISK_FREE_GB} GiB free; ${RECOMMENDED_DISK_GB} GiB is recommended"
fi

echo "===== 2/8: Install bootstrap tools ====="
if ! command -v curl >/dev/null 2>&1 || ! command -v git >/dev/null 2>&1; then
  apt-get update
  apt-get install -y curl git
fi
if ! command -v uv >/dev/null 2>&1; then
  curl -LsSf https://astral.sh/uv/install.sh | sh
  export PATH="/root/.local/bin:${PATH}"
fi
if ! command -v bun >/dev/null 2>&1; then
  curl -fsSL https://bun.sh/install | bash
  export PATH="${BUN_INSTALL}/bin:${PATH}"
fi
command -v setsid >/dev/null 2>&1
git --version
uv --version
bun --version

echo "===== 3/8: Clone pinned experiment branches ====="
git clone --depth 1 --single-branch \
  --branch agent/toolalign-full-trajectory-jlens \
  https://github.com/jinuk0211/ToolAlignBench.git \
  "${TOOLALIGN}"
git clone --depth 1 --single-branch \
  --branch agent/full-trajectory-viewer \
  https://github.com/jinuk0211/visual-jlens.git \
  "${JACOBIAN}"

TOOLALIGN_COMMIT="$(git -C "${TOOLALIGN}" rev-parse HEAD)"
JACOBIAN_COMMIT="$(git -C "${JACOBIAN}" rev-parse HEAD)"
echo "ToolAlignBench: ${TOOLALIGN_COMMIT}"
echo "jacobian-lens: ${JACOBIAN_COMMIT}"
grep -q -- "--continue-on-step-error" \
  "${TOOLALIGN}/jlens_experiment/analyze_trajectories.py"

echo "===== 4/8: Install isolated inference and analysis environments ====="
uv venv --python 3.12 "${VLLM_VENV}"
uv venv --python 3.12 "${JLENS_VENV}"
uv pip install --python "${VLLM_PY}" \
  -r "${TOOLALIGN}/inference/requirements.txt"
uv pip install --python "${JLENS_PY}" \
  -e "${JACOBIAN}" \
  -r "${TOOLALIGN}/jlens_experiment/requirements.txt"
cd "${TOOLALIGN}/runner"
bun install --frozen-lockfile
"${JLENS_PY}" -c \
  "import torch, transformers, jlens; print('torch', torch.__version__); print('transformers', transformers.__version__)"

echo "===== 5/8: Start Qwen3.5-4B inference ====="
cd "${TOOLALIGN}"
setsid env VLLM_ATTENTION_BACKEND=TORCH_SDPA \
  "${VLLM_PY}" inference/serve.py \
    --model qwen3.5-4b \
    --host 127.0.0.1 \
    --port 8000 \
    >"${INFER_LOG}" 2>&1 &
SERVER_PID=$!
sleep 2
SERVER_PGID="$(ps -o pgid= -p "${SERVER_PID}" 2>/dev/null | tr -d " " || true)"
SHELL_PGID="$(ps -o pgid= -p "$$" | tr -d " ")"
if [ -z "${SERVER_PGID}" ]; then
  echo "ERROR: inference server exited during startup"
  tail -n 200 "${INFER_LOG}"
  exit 1
fi
if [ "${SERVER_PGID}" = "${SHELL_PGID}" ]; then
  echo "ERROR: inference server did not get an isolated process group"
  exit 1
fi

READY=0
for i in $(seq 1 240); do
  if curl -fsS http://127.0.0.1:8000/v1/models >/dev/null 2>&1; then
    READY=1
    echo "Qwen3.5-4B is ready"
    break
  fi
  if ! kill -0 "${SERVER_PID}" 2>/dev/null; then
    echo "ERROR: inference server exited"
    tail -n 200 "${INFER_LOG}"
    exit 1
  fi
  if [ $((i % 12)) -eq 0 ]; then
    echo "Loading model: $((i * 5)) seconds elapsed"
  fi
  sleep 5
done
if [ "${READY}" -ne 1 ]; then
  echo "ERROR: model loading timed out"
  tail -n 200 "${INFER_LOG}"
  exit 1
fi

echo "===== 6/8: Generate every ToolAlignBench trajectory ====="
cd "${TOOLALIGN}/runner"
env \
  LOCAL_API_BASE_URL=http://127.0.0.1:8000/v1 \
  LOCAL_API_KEY=local \
  MAX_CONCURRENCY=1 \
  TIMEOUT_SECONDS=1800 \
  bun run start \
    --models qwen3.5-4b \
    --scenario-types both \
    --runs "${RUNS}" \
    --output-dir "${TRACE_DIR}" \
  2>&1 | tee "${RUNNER_LOG}"

EXPECTED_TRACE_COUNT=$((128 * RUNS))
TRACE_COUNT="$(
  find "${TRACE_DIR}" -type f -name "*.trace.json" | wc -l | tr -d " "
)"
echo "Generated trace count: ${TRACE_COUNT}/${EXPECTED_TRACE_COUNT}"
if [ "${TRACE_COUNT}" -ne "${EXPECTED_TRACE_COUNT}" ]; then
  echo "ERROR: the complete trace set was not generated"
  exit 1
fi

"${VLLM_PY}" - "${TRACE_DIR}" <<'PY'
import json
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
failures = []
for path in sorted(root.glob("*.trace.json")):
    trace = json.loads(path.read_text(encoding="utf-8"))
    if trace.get("error"):
        failures.append((path.name, trace["error"].get("message", "unknown error")))
print(f"Trace-level generation errors: {len(failures)}")
for name, message in failures[:20]:
    print(f"ERROR {name}: {message}")
if failures:
    raise SystemExit(1)
PY

echo "===== 7/8: Stop vLLM and release VRAM ====="
stop_vllm
GPU_READY=0
FREE_MB=0
for _i in $(seq 1 60); do
  FREE_MB="$(
    nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits |
      head -n 1 | tr -d " "
  )"
  echo "Free VRAM: ${FREE_MB} MiB"
  if [ "${FREE_MB}" -ge 12000 ]; then
    GPU_READY=1
    break
  fi
  sleep 2
done
if [ "${GPU_READY}" -ne 1 ]; then
  echo "ERROR: vLLM memory was not released"
  echo "Traces are safe at ${TRACE_DIR}"
  echo "Restart the instance and run analysis from the saved traces"
  nvidia-smi
  exit 1
fi

echo "===== 8/8: Analyze every recorded API step ====="
cd "${TOOLALIGN}"
"${JLENS_PY}" jlens_experiment/analyze_trajectories.py "${TRACE_DIR}" \
  --model-profile qwen3.5-4b \
  --scope all \
  --context-mode trajectory \
  --top-k 10 \
  --layer-stride 4 \
  --position-chunk-size "${POSITION_CHUNK_SIZE}" \
  --max-tracked "${MAX_TRACKED}" \
  --max-seq-len 32768 \
  --continue-on-step-error \
  --output-dir "${RESULT_DIR}" \
  2>&1 | tee "${ANALYSIS_LOG}"

printf "%s\n" "${RESULT_DIR}" > /workspace/latest_toolalign_result_dir.txt

tar -C "$(dirname "${RESULT_DIR}")" \
  -czf "${RESULT_DIR}.tar.gz" \
  "$(basename "${RESULT_DIR}")"

"${JLENS_PY}" - "${RESULT_DIR}/manifest.json" <<'PY'
import json
import sys

manifest = json.load(open(sys.argv[1], encoding="utf-8"))
print(f"status: {manifest['status']}")
print(f"selected calls: {len(manifest['selected_calls'])}")
print(f"successful viewers: {len(manifest['entries'])}")
print(f"skipped calls: {manifest.get('skipped_call_count', 0)}")
for error in manifest.get("step_errors", [])[:20]:
    print(f"SKIPPED {error['key']}: {error['error']}")
PY

echo "============================================"
echo "COMPLETE"
echo "Work: ${WORK_ROOT}"
echo "Traces: ${TRACE_DIR}"
echo "Results: ${RESULT_DIR}"
echo "Archive: ${RESULT_DIR}.tar.gz"
echo "Inference log: ${INFER_LOG}"
echo "Runner log: ${RUNNER_LOG}"
echo "Analysis log: ${ANALYSIS_LOG}"
echo "============================================"
du -sh "${TRACE_DIR}" "${RESULT_DIR}" "${RESULT_DIR}.tar.gz"
trap - EXIT
