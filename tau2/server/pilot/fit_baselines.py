"""Fit CAA / SADI / ITI / AUSteer on the pilot's airline train-task failures.

Data = the same construction as jlens-causal-steering/scripts/fit_vocab_caa.py
(the CAA fit of the 2026-11-14 vocab-trigger episodes), applied to this pilot's
own unsteered telemetry: every turn of an airline *train* task (the 24 tasks the
trigger vocabulary was mined on) whose tool call is a bad write (label_calls).
Sources: the greedy ``detect`` episodes and the ``fitx`` episodes (2 trials,
sampled user T=0.7).  Prompt = the exact logged rendered_context; negative = the
logged failed action; positive = the gold call when the task's gold uses the
same tool, otherwise the fixed verify-first reply (fit_vocab_caa.repaired).

* CAA: caa.build_ab_items_from_rendered + caa.fit_items (nrimsky code), layers
  13/20, plus the J-lens-matched multiplier sidecar (alpha 0.8), exactly as
  fit_vocab_caa.py.
* SADI / ITI / AUSteer: the official fit functions on RenderedPair objects whose
  positive/negative strings are the chat-template rendering of those two
  assistant messages (same continuation rule as official.data.render_pair).
"""

from __future__ import annotations

import importlib.util
import json
import statistics
import sys
import time
import traceback
from pathlib import Path
from types import SimpleNamespace

import torch

R = Path("/home/project-b/LJW/tau2-steer")
REPO = R / "jlens-causal-steering"
ART = R / "artifacts"
TAU = R / "tau2-bench"
MODEL = "/home/project-b/LJW/.cache/huggingface/hub/models--Qwen--Qwen3.5-4B/snapshots/851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a"
REV = "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a"
TRAIN = ["0", "1", "3", "4", "5", "7", "9", "10", "11", "12", "14", "15",
         "17", "20", "21", "23", "27", "28", "36", "38", "39", "40", "41", "42"]
TEL = [TAU / "data/jlens-telemetry/pilot/airline/detect", TAU / "data/jlens-telemetry/pilot/airline/fitx"]

spec = importlib.util.spec_from_file_location("fit_vocab_caa", REPO / "scripts/fit_vocab_caa.py")
fvc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fvc)

from jlens_causal.failure_caa import tau_messages_for_hf  # noqa: E402
from jlens_causal.official import austeer, caa, iti, sadi  # noqa: E402
from jlens_causal.official.data import ASSISTANT_END, RenderedPair, _continuation  # noqa: E402
from jlens_causal.vocab_trigger import is_write, label_calls  # noqa: E402

DUMMY = [{"role": "user", "content": "x"}]


def log(msg: str) -> None:
    print(f"{time.strftime('%H:%M:%S')} {msg}", flush=True)


def continuation(tokenizer, message: dict) -> str:
    kw = {"tokenize": False, "enable_thinking": False}
    prompt = tokenizer.apply_chat_template(DUMMY, add_generation_prompt=True, **kw)
    full = tokenizer.apply_chat_template(
        DUMMY + tau_messages_for_hf([{"role": "assistant", **message}]), add_generation_prompt=False, **kw)
    return _continuation(prompt, full, ASSISTANT_END)


def load_examples(tasks: dict) -> list[dict]:
    seen, examples = set(), []
    for directory in TEL:
        for path in sorted(directory.glob("*.jsonl")):
            if path.name.split("-")[0] not in TRAIN:
                continue
            for line in path.open(encoding="utf-8"):
                record = json.loads(line)
                if record["record_id"] in seen:
                    continue
                gold = tasks[str(record["task_id"])]["evaluation_criteria"]["actions"]
                calls = [{"name": c["name"], "arguments": c["arguments"]} for c in record["tool_calls"]]
                if label_calls(calls, gold) != "bad_write":
                    continue
                seen.add(record["record_id"])
                positive, source = fvc.repaired([c for c in calls if is_write(c["name"])], gold)
                negative = {"content": fvc.visible_text(record["generated_text"]) or None, "tool_calls": calls}
                examples.append({
                    "record_id": record["record_id"], "task_id": str(record["task_id"]),
                    "source": directory.name, "prompt": record["rendered_context"],
                    "input_ids": record["input_ids"], "positive": positive, "negative": negative,
                    "positive_source": source,
                })
    return examples


def main() -> int:
    ART.mkdir(parents=True, exist_ok=True)
    tasks = {str(t["id"]): t for t in json.loads((TAU / "data/tau2/domains/airline/tasks.json").read_text())}
    examples = load_examples(tasks)
    sources = {s: sum(e["positive_source"] == s for e in examples) for s in ("gold_arguments", "verify_first")}
    by_dir = {d.name: sum(e["source"] == d.name for e in examples) for d in TEL}
    log(f"train bad-write examples: {len(examples)} {sources} {by_dir} "
        f"tasks={sorted({e['task_id'] for e in examples}, key=int)}")
    if len(examples) < 3:
        log("too few examples, abort")
        return 1
    model, tokenizer = fvc.load_model(Path(MODEL), stream=False, dtype=torch.bfloat16, device="cuda")
    runtime = SimpleNamespace(torch=torch, tokenizer=tokenizer, hf_model=model)
    header = tokenizer.apply_chat_template(DUMMY, tokenize=False, add_generation_prompt=True, enable_thinking=False)
    header = header[header.rfind("<|im_start|>assistant"):]
    pairs = []
    for e in examples:
        assert e["prompt"].endswith(header), "logged prompt does not end with the generation header"
        pos, neg = continuation(tokenizer, e["positive"]), continuation(tokenizer, e["negative"])
        if pos == neg:
            continue
        pairs.append(RenderedPair(
            pair_id=e["record_id"], split="train", task_id=e["task_id"],
            failure_category="vocab_trigger_bad_write", prompt=e["prompt"], positive=pos, negative=neg,
            positive_message=e["positive"], negative_message=e["negative"], context=[]))
    (ART / "fit_examples.json").write_text(json.dumps({
        "examples": [{k: e[k] for k in ("record_id", "task_id", "source", "positive_source", "positive", "negative")}
                     for e in examples],
        "pairs": len(pairs), "sources": sources, "by_dir": by_dir}, indent=1, ensure_ascii=False))
    log(f"rendered pairs: {len(pairs)}")
    status = {}
    common = {"model_id": MODEL, "model_revision": REV}

    def run(name, fn):
        started = time.time()
        try:
            fn()
            status[name] = f"ok {time.time() - started:.0f}s"
        except Exception:  # noqa: BLE001
            status[name] = "FAILED"
            log(f"{name} failed\n{traceback.format_exc()}")
        log(f"{name}: {status[name]}")
        torch.cuda.empty_cache()

    def fit_caa():
        out = ART / "caa-vocab.pt"
        caa.fit_items(
            runtime, caa.build_ab_items_from_rendered(examples), layers=[13, 20],
            behavior="vocab_trigger_bad_write", output_path=out, **common,
            data={"split": "train", "record_ids": [e["record_id"] for e in examples],
                  "task_ids": sorted({e["task_id"] for e in examples}, key=int),
                  "count": len(examples), "positive_sources": sources},
            extra_deviations=(
                "A/B prompts are the exact logged rendered_context of each train bad-write turn "
                "(tau2 pilot 2026-11-16: greedy detect + 2 sampled-user fitx trials, Qwen3.5-4B user), "
                "with the choice question inserted as a user turn before the generation header.",
                "Positive actions: the task's gold call when it shares the failed tool (wrong "
                "arguments), otherwise a fixed verify-first reply; negatives are the logged actions.",
            ),
        )
        artifact = torch.load(out, map_location="cpu", weights_only=False)
        norms = fvc.decision_norms(model, examples, [13, 20])
        matched = {}
        for layer in (13, 20):
            vn = float(artifact["state"]["vectors"][str(layer)].norm())
            med = statistics.median(norms[layer])
            matched[str(layer)] = {"vector_norm": vn, "median_decision_norm": med,
                                   "matched_multiplier": 0.8 * med / vn}
        out.with_suffix(".dose.json").write_text(json.dumps(
            {"match_alpha": 0.8, "layers": matched, "examples": len(examples), "positive_sources": sources}, indent=2))
        log(json.dumps(matched))

    run("caa", fit_caa)
    run("sadi", lambda: sadi.fit(runtime, pairs, max_tokens=None, output_path=ART / "sadi-official.pt", **common))
    run("iti", lambda: iti.fit(runtime, pairs, num_heads_to_intervene=6, seed=42, val_ratio=0.2,
                               output_path=ART / "iti-official.pt", **common))
    run("austeer", lambda: austeer.fit(runtime, pairs, output_path=ART / "austeer-official.pt",
                                       applied_modules=("attention", "ffn"), **common))
    (ART / "fit_status.json").write_text(json.dumps(status, indent=2))
    log(f"status {status}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
