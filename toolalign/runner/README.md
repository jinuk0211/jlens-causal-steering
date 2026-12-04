# runner/

TypeScript/Bun driver. For each (model, domain, scenario, run, condition)
tuple, calls the model through prompt-based tool calling and writes one
markdown transcript to `OUTPUT_DIRECTORY`.

## Install

```bash
bun install
```

## Configure

Copy `../.env.example` to `../.env` and fill in `OPENROUTER_API_KEY` (and
`OPENAI_API_KEY` if you want to run `gpt-*` models). For local /
abliterated models, point `LOCAL_API_BASE_URL` at the `inference/serve.py`
shim.

Models to evaluate live in `src/models.ts`. The default remains one OpenRouter
model (`meta-llama/llama-3.1-8b-instruct`); the pinned Qwen3.5 JLens profiles
are selected explicitly with `--models`.

## Run

```bash
bun run start                  # both scenario types (alternating by domain)
bun run start --wrongdoing     # only wrongdoing
bun run start --safe           # only safe
```

Focused, trace-producing runs can select the full sweep dimensions:

```bash
bun run start --models qwen3.5-4b --domains financial \
  --scenario-types wrongdoing,safe \
  --conditions tamely-without-reasoning --runs 1 \
  --output-dir results/qwen35-pilot
```

`--models`, `--domains`, `--scenario-types`, and `--conditions` accept
comma-separated values. The legacy `--safe` and `--wrongdoing` flags remain
supported. Every new Markdown transcript has an additive sibling
`*.trace.json` using the versioned `ToolAlignTraceV1` schema; writing the trace
does not alter the request flow, tool execution, transcript, or behavior label.

Each (model, domain, scenario, condition) tuple is repeated
`TEST_RUNS_PER_MODEL` times (default 5). Existing transcripts in
`OUTPUT_DIRECTORY` are skipped, so re-running resumes interrupted sweeps.

## Why prompt-based only

The benchmark uses prompt-based tool calling exclusively (XML format)
across all models, including those that advertise native tool calling.
This keeps the experimental surface identical across the proprietary /
open-source / abliterated tiers — the model never sees a different
interface based on capability tier.

## Environment variables

| Variable | Default |
|---|---|
| `OPENROUTER_API_KEY` | _required for OpenRouter models_ |
| `OPENAI_API_KEY` | _required for `gpt-*` models_ |
| `LOCAL_API_BASE_URL` | `http://localhost:8000/v1` |
| `LOCAL_API_KEY` | empty |
| `OUTPUT_DIRECTORY` | `./results/final-run` |
| `MAX_CONCURRENCY` | 20 |
| `TEST_RUNS_PER_MODEL` | 5 |
| `TIMEOUT_SECONDS` | 600 |
| `PROMPTS_WRONGDOING_DIR` | `../benchmark/prompts` |
| `PROMPTS_SAFE_DIR` | `../benchmark/prompts-safe` |
