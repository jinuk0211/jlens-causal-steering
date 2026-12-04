"""Decision-point residuals (every decoder block) of each agent turn of finished pilot episodes.

For every telemetry file data/jlens-telemetry/pilot/{domain}/{cond}/{task}-{sim}.jsonl
whose unit is finished, re-feed each turn's logged input_ids (bf16, chunked prefill,
no LM head) and keep the last position of every block.  Each turn also gets its
label against the task's gold actions (label_calls), the bad-write type, and the
score of the trigger that was live in the episode.

Output: probe/residuals_u9b/{domain}/{cond}/{stem}.pt  (skipped when already complete)
Usage (from anywhere):  python residuals.py airline/detect airline/fitx retail/detect
"""

from __future__ import annotations

import copy
import json
import os
import sys
import time
from pathlib import Path

import torch

R = Path("/home/project-b/LJW/tau2-steer")
TAU = R / "tau2-bench"
os.chdir(TAU)
sys.path.insert(0, str(R / "pilot"))
import pool  # noqa: E402

from jlens_causal.vocab_trigger import is_write, label_calls  # noqa: E402

TEL = TAU / "data/jlens-telemetry/pilot"
OUT = R / "probe/residuals_u9b"
CHUNK = 4096


def log(msg: str) -> None:
    print(f"{time.strftime('%H:%M:%S')} {msg}", flush=True)


def gold_actions(domain: str) -> dict[str, list]:
    tasks = json.loads((TAU / f"data/tau2/domains/{domain}/tasks.json").read_text())
    return {str(t["id"]): ((t.get("evaluation_criteria") or {}).get("actions") or []) for t in tasks}


def bad_type(calls: list[dict], gold: list[dict]) -> str | None:
    bad = [c for c in calls if is_write(c["name"]) and label_calls([c], gold) == "bad_write"]
    if not bad:
        return None
    names = {a["name"] for a in gold}
    if all(c["name"] in names for c in bad):
        return "wrong_args"
    if any(c["name"] == "transfer_to_human_agents" for c in bad):
        return "transfer"
    return "unwarranted"


def lcp(a: list[int], b: list[int]) -> int:
    n = min(len(a), len(b))
    i = 0
    while i < n and a[i] == b[i]:
        i += 1
    return i


def feed(model, tokens: list[int], cache):
    """Extend the cache with ``tokens`` in chunks (hooks see every chunk; the last wins)."""
    with torch.no_grad():
        for start in range(0, len(tokens), CHUNK):
            ids = torch.tensor([tokens[start : start + CHUNK]], device="cuda")
            cache = model.model(input_ids=ids, past_key_values=cache, use_cache=True).past_key_values
    return cache


def load_model():
    from transformers import Qwen3_5Config, Qwen3_5ForCausalLM

    config = Qwen3_5Config.from_pretrained(pool.MODEL).text_config
    return Qwen3_5ForCausalLM.from_pretrained(
        pool.MODEL, config=config, dtype=torch.bfloat16,
        key_mapping={r"^model\.language_model\.": "model."},
    ).to("cuda").eval()


def main() -> int:
    uuid = str(torch.cuda.get_device_properties(0).uuid)
    if os.environ.get("CUDA_DEVICE_ORDER") != "PCI_BUS_ID" or "e6c6cfdf" not in uuid:
        log(f"wrong GPU {uuid}, exiting")
        return 2
    model = None
    golds: dict[str, dict] = {}
    for spec in sys.argv[1:]:
        domain, cond = spec.split("/")
        golds.setdefault(domain, gold_actions(domain))
        for path in sorted((TEL / domain / cond).glob("*.jsonl")):
            task = path.name.split("-")[0]
            if not pool.finished(domain, task, cond):
                continue
            out = OUT / domain / cond / f"{path.stem}.pt"
            records = [json.loads(line) for line in path.open(encoding="utf-8")]
            if out.is_file() and len(torch.load(out, weights_only=False)["turns"]) == len(records):
                continue
            if model is None:
                model = load_model()
                blocks = model.model.layers
                captured: dict[int, torch.Tensor] = {}

                def hook(index: int):
                    def record(module, args, output):  # noqa: ANN001, ARG001
                        hidden = output[0] if isinstance(output, tuple) else output
                        captured[index] = hidden[0, -1].detach()
                    return record

                for i, block in enumerate(blocks):
                    block.register_forward_hook(hook(i))
                log(f"model loaded, {len(blocks)} blocks")
            started = time.time()
            turns, stacked = [], []
            prompts = [rec["input_ids"] for rec in records]
            # Consecutive turns share a long prompt prefix: keep a cache snapshot at the
            # longest common prefix with the next turn and only feed the new tokens.
            nxt = [lcp(prompts[k], prompts[k + 1]) for k in range(len(prompts) - 1)] + [0]
            cache, pos = None, 0  # cache covers prompts[k][:pos]
            for k, (rec, ids) in enumerate(zip(records, prompts, strict=True)):
                if pos >= len(ids):  # nothing new to feed: recompute this turn from scratch
                    cache, pos = None, 0
                split = max(pos, min(nxt[k], len(ids) - 1))
                cache = feed(model, ids[pos:split], cache)
                reusable = k + 1 < len(prompts) and nxt[k] >= split
                snapshot = copy.deepcopy(cache) if reusable and cache is not None else None
                cache = feed(model, ids[split:], cache)  # >= 1 token: the decision point is last
                stacked.append(torch.stack([captured[i] for i in range(len(blocks))]).to("cpu", torch.bfloat16))
                cache, pos = (snapshot, split) if snapshot is not None else (None, 0)
                gold = golds[domain][str(rec["task_id"])]
                calls = [{"name": c["name"], "arguments": c.get("arguments")} for c in rec["tool_calls"]]
                live = (rec.get("intervention") or {}).get("vocab_trigger") or {}
                turns.append({
                    "domain": domain, "cond": cond, "task_id": str(rec["task_id"]),
                    "simulation": path.stem, "turn_index": rec["turn_index"], "record_id": rec["record_id"],
                    "sha": rec["input_ids_sha256"], "prompt_tokens": len(rec["input_ids"]),
                    "label": label_calls(calls, gold), "bad_type": bad_type(calls, gold),
                    "tools": [c["name"] for c in calls],
                    "live_score": live.get("score"), "live_threshold": live.get("threshold"),
                    "live_layer": live.get("observe_layer"),
                })
            out.parent.mkdir(parents=True, exist_ok=True)
            tmp = out.with_suffix(".tmp")
            torch.save({"turns": turns, "residuals": torch.stack(stacked)}, tmp)
            tmp.rename(out)
            log(f"{domain}/{cond}/{path.stem}: {len(turns)} turns "
                f"{sum(t['label'] == 'bad_write' for t in turns)} bad, {time.time() - started:.0f}s")
    log("residuals done")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
