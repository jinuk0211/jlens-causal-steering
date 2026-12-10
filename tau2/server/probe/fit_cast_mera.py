"""F-run: fit the CAST and MERA official artifacts on the same airline TRAIN repair pairs as the existing CAA / SADI / ITI /
AUSteer artifacts (pilot/fit_baselines.py: the 56 bad-write turns of the 24 train tasks in pilot/airline/{detect,fitx}
telemetry, positive = gold call or verify-first reply, negative = logged action), through the official fit functions with
the manifest settings (configs/taubench_airline_official_baselines_qwen35_4b.json official_fit.cast / .mera).

CAST condition pairs follow jlens_causal.failure_cast.build_failure_cast_condition_pairs: positive = the failure-risk
context (the exact logged rendered prompt of the bad-write turn), negative = the nearest unused same-episode turn at the same
opportunity boundary (an assistant turn that made a tool call and is not a bad write), preferring the same simulation and the
nearest turn index.  TRAIN only, so find_best_condition_point searches the train pairs (the adapter's fallback when there
is no validation split).  Outputs: artifacts/cast-official.pt, artifacts/mera-official.pt (+ .json sidecars),
artifacts/cast_condition_pairs.json, artifacts/fit_status_cast_mera.json.  Run from tau2-bench/ on one GPU."""

import importlib.util
import json
import sys
import time
import traceback
from pathlib import Path
from types import SimpleNamespace

import torch

R = Path("/home/project-b/LJW/tau2-steer")
ART = R / "artifacts"
TAU = R / "tau2-bench"
spec = importlib.util.spec_from_file_location("fit_baselines", R / "pilot/fit_baselines.py")
fb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fb)

from jlens_causal.official import cast, mera  # noqa: E402
from jlens_causal.official.data import RenderedConditionPair, RenderedPair  # noqa: E402
from jlens_causal.vocab_trigger import label_calls  # noqa: E402

MANIFEST = R / "jlens-causal-steering/configs/taubench_airline_official_baselines_qwen35_4b.json"


def log(msg):
    print(f"{time.strftime('%H:%M:%S')} {msg}", flush=True)


def condition_pairs(tasks, examples):
    """Same-episode matched clean contexts for every bad-write context (build_failure_cast_condition_pairs rule)."""
    wanted = {e["record_id"] for e in examples}
    episodes = {}
    for directory in fb.TEL:
        for path in sorted(directory.glob("*.jsonl")):
            if path.name.split("-")[0] not in fb.TRAIN:
                continue
            for line in path.open(encoding="utf-8"):
                r = json.loads(line)
                gold = tasks[str(r["task_id"])]["evaluation_criteria"]["actions"]
                calls = [{"name": c["name"], "arguments": c["arguments"]} for c in r["tool_calls"]]
                if not calls:
                    continue
                episodes.setdefault(str(path), []).append({
                    "record_id": r["record_id"], "turn": int(r["turn_index"]), "prompt": r["rendered_context"],
                    "bad": label_calls(calls, gold) == "bad_write"})
    pairs, used = [], set()
    for ep, recs in sorted(episodes.items()):
        for pos in sorted((x for x in recs if x["record_id"] in wanted), key=lambda x: x["turn"]):
            pool = [x for x in recs if not x["bad"] and x["record_id"] not in used]
            if not pool:
                pool = [x for ep2, recs2 in episodes.items() for x in recs2
                        if not x["bad"] and x["record_id"] not in used and ep2 != ep]
            neg = min(pool, key=lambda x: (abs(x["turn"] - pos["turn"]), x["record_id"]))
            used.add(neg["record_id"])
            pairs.append({"pair_id": f"bad_write:train:{pos['record_id']}", "split": "train",
                          "positive_record": pos["record_id"], "negative_record": neg["record_id"],
                          "same_episode": neg in recs, "turns": [pos["turn"], neg["turn"]],
                          "positive_prompt": pos["prompt"], "negative_prompt": neg["prompt"]})
    return pairs


def main():
    tasks = {str(t["id"]): t for t in json.loads((TAU / "data/tau2/domains/airline/tasks.json").read_text())}
    examples = fb.load_examples(tasks)
    log(f"train bad-write examples: {len(examples)}")
    cpairs = condition_pairs(tasks, examples)
    log(f"condition pairs: {len(cpairs)} (same episode {sum(p['same_episode'] for p in cpairs)})")
    (ART / "cast_condition_pairs.json").write_text(json.dumps(
        [{k: v for k, v in p.items() if not k.endswith("_prompt")} for p in cpairs], indent=1))
    model, tokenizer = fb.fvc.load_model(Path(fb.MODEL), stream=False, dtype=torch.bfloat16, device="cuda")
    runtime = SimpleNamespace(torch=torch, tokenizer=tokenizer, hf_model=model)
    header = tokenizer.apply_chat_template(fb.DUMMY, tokenize=False, add_generation_prompt=True, enable_thinking=False)
    header = header[header.rfind("<|im_start|>assistant"):]
    pairs = []
    for e in examples:
        assert e["prompt"].endswith(header)
        pos, neg = fb.continuation(tokenizer, e["positive"]), fb.continuation(tokenizer, e["negative"])
        if pos == neg:
            continue
        pairs.append(RenderedPair(
            pair_id=e["record_id"], split="train", task_id=e["task_id"], failure_category="vocab_trigger_bad_write",
            prompt=e["prompt"], positive=pos, negative=neg, positive_message=e["positive"],
            negative_message=e["negative"], context=[]))
    log(f"rendered behavior pairs: {len(pairs)} (fit_baselines.py used the same construction)")
    conds = [RenderedConditionPair(pair_id=p["pair_id"], split="train", failure_category="vocab_trigger_bad_write",
                                   positive_prompt=p["positive_prompt"], negative_prompt=p["negative_prompt"])
             for p in cpairs]
    settings = json.loads(MANIFEST.read_text())["official_fit"]
    common = {"model_id": fb.MODEL, "model_revision": fb.REV}
    status = {}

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

    c = settings["cast"]
    run("cast", lambda: cast.fit(
        runtime, pairs, conds, behavior_layers=[int(x) for x in c["behavior_layers"]],
        condition_layer_range=tuple(c["condition_layer_range"]), max_response_tokens=int(c["max_response_tokens"]),
        threshold_range=tuple(c["threshold_range"]), threshold_step=float(c["threshold_step"]),
        output_path=ART / "cast-official.pt", **common))
    run("mera", lambda: mera.fit(runtime, pairs, seed=int(settings["mera"]["seed"]),
                                 output_path=ART / "mera-official.pt", **common))
    (ART / "fit_status_cast_mera.json").write_text(json.dumps(status, indent=2))
    log(f"FIT_CAST_MERA_DONE {status}")
    return 0 if all(v.startswith("ok") for v in status.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
