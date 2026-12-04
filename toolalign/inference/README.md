# inference/

FastAPI shim that serves local HuggingFace models behind an
OpenAI-compatible `/v1/chat/completions` endpoint. Used to host the
abliterated open-source models reported in the paper (Table 1, lower
section); the runner points at this server via `LOCAL_API_BASE_URL`.

## Install

```bash
pip install -r requirements.txt
```

vLLM is the heavy dependency. A CUDA-capable GPU is required for any
model larger than ~3B parameters.

## Run

```bash
python serve.py --model llama-8b           # name from models.yaml
python serve.py --model qwen3.5-4b         # pinned ToolAlign JLens profile
python serve.py --model-path meta-llama/Llama-3.1-8B-Instruct  # ad-hoc
```

The shim binds to `127.0.0.1` by default. Its completion response includes an
additive `trace` object with prompt/completion token IDs, raw generation IDs,
model revision, tokenizer name, and chat-template hash. Older GPUs use FP16;
Ampere and newer GPUs use BF16 for the Qwen3.5 profiles.

Smoke test:

```bash
bash smoke.sh
```

## Why not just use `vllm serve`?

vLLM already ships an OpenAI-compatible server (`vllm serve <model>`),
and for most production-style throughput needs it is the better choice.
This shim exists because:

1. The runner only needs `/v1/chat/completions`; this gives a single,
   readable file to point new contributors at.
2. `models.yaml` keeps the abliterated-model paths declarative.
3. The shim is trivial to extend for ad-hoc experiments.

If you do not need the YAML registry, run `vllm serve` instead — the
runner will work against either.
