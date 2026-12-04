"""J5 step 1 (h-04 11-18 23:5x), GPU part: replay the logged agent turns of the airline TRAIN 24 tasks (F-run f_detect phase S +
H1 hdetect, Haiku user v4.1, fixed parser) through the bf16 model (chunked prefill as in probe/residuals.py, prefix reuse) and
keep the residual of every decoder block at
  - the decision point (last prompt token = semantic_positions.initial_decision), every turn;
  - the tool-name point of the first tool call (the position that predicts the first token where the chosen tool name and the
    expected tool name differ; the first name token when they are the same), every tool-call turn, by feeding the logged
    generated tokens up to that position (teacher forcing).
Expected tool = the first gold WRITE action of the task whose (name, arguments) no earlier agent call of the episode matched; the
chosen tool when every gold write is already matched.  The tool name is located in the generated tokens by its own tokenization
(the logged tool_0_name span starts one token early, at the "=" of "<function=").  Turns with identical input_ids (same task) are replayed once (f_detect and
hdetect share the cached Haiku user, so whole episodes can repeat).
Output: probe/j5/residuals/{cond}/{stem}.pt with turns (meta), decision [n, 32, d] bf16, tool [n, 32, d] bf16 (zeros when none).
Usage (GPU 5, from anywhere): CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=5 python j5_replay.py"""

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

from jlens_causal.vocab_trigger import is_write  # noqa: E402

TRAIN = ["0", "1", "3", "4", "5", "7", "9", "10", "11", "12", "14", "15",
         "17", "20", "21", "23", "27", "28", "36", "38", "39", "40", "41", "42"]
CONDS = ("f_detect", "hdetect")
TEL = TAU / "data/jlens-telemetry/pilot/airline"
OUT = R / "probe/j5/residuals"
CHUNK = 4096


def log(msg):
    print(f"{time.strftime('%H:%M:%S')} {msg}", flush=True)


def lcp(a, b):
    n, i = min(len(a), len(b)), 0
    while i < n and a[i] == b[i]:
        i += 1
    return i


def same_call(call, action):
    if call["name"] != action["name"]:
        return False
    if call["name"] == "transfer_to_human_agents":
        return True
    return json.dumps(call.get("arguments") or {}, sort_keys=True) == json.dumps(action.get("arguments") or {}, sort_keys=True)


def main():
    uuid = str(torch.cuda.get_device_properties(0).uuid)
    if os.environ.get("CUDA_DEVICE_ORDER") != "PCI_BUS_ID" or "e6c6cfdf" not in uuid:
        log(f"wrong GPU {uuid}, exiting")
        return 2
    from transformers import AutoTokenizer, Qwen3_5Config, Qwen3_5ForCausalLM

    tok = AutoTokenizer.from_pretrained(pool.MODEL)
    gold = {str(t["id"]): ((t.get("evaluation_criteria") or {}).get("actions") or [])
            for t in json.loads((TAU / "data/tau2/domains/airline/tasks.json").read_text())}
    config = Qwen3_5Config.from_pretrained(pool.MODEL).text_config
    model = Qwen3_5ForCausalLM.from_pretrained(pool.MODEL, config=config, dtype=torch.bfloat16,
                                               key_mapping={r"^model\.language_model\.": "model."}).to("cuda").eval()
    blocks = model.model.layers
    captured = {}

    def hook(index):
        def record(module, args, output):  # noqa: ARG001
            hidden = output[0] if isinstance(output, tuple) else output
            captured[index] = hidden[0, -1].detach()
        return record

    for i, block in enumerate(blocks):
        block.register_forward_hook(hook(i))
    log(f"model loaded, {len(blocks)} blocks")

    def feed(tokens, cache):
        with torch.no_grad():
            for start in range(0, len(tokens), CHUNK):
                ids = torch.tensor([tokens[start:start + CHUNK]], device="cuda")
                cache = model.model(input_ids=ids, past_key_values=cache, use_cache=True).past_key_values
        return cache

    def grab():
        return torch.stack([captured[i] for i in range(len(blocks))]).to("cpu", torch.bfloat16)

    seen = {}
    for cond in CONDS:
        for path in sorted(TEL.joinpath(cond).glob("*.jsonl")):
            task = path.name.split("-")[0]
            if task not in TRAIN or not pool.finished("airline", task, cond):
                continue
            out = OUT / cond / f"{path.stem}.pt"
            if out.is_file():
                continue
            records = sorted((json.loads(x) for x in path.open(encoding="utf-8")), key=lambda r: r["turn_index"])
            started = time.time()
            prompts = [r["input_ids"] for r in records]
            nxt = [lcp(prompts[k], prompts[k + 1]) for k in range(len(prompts) - 1)] + [0]
            cache, pos = None, 0
            turns, dec, tl = [], [], []
            matched = set()
            for k, (rec, ids) in enumerate(zip(records, prompts, strict=True)):
                calls = [{"name": c["name"], "arguments": c.get("arguments")} for c in rec.get("tool_calls") or []]
                expected = next((a["name"] for j, a in enumerate(gold[task]) if j not in matched and is_write(a["name"])), None)
                for c in calls:  # gold actions matched by this turn's calls count for the next turns
                    for j, a in enumerate(gold[task]):
                        if j not in matched and same_call(c, a):
                            matched.add(j)
                            break
                key = (task, rec["input_ids_sha256"])
                meta = {"cond": cond, "task_id": task, "simulation": path.stem, "turn_index": rec["turn_index"],
                        "record_id": rec["record_id"], "sha": rec["input_ids_sha256"], "prompt_tokens": len(ids),
                        "tools": [c["name"] for c in calls], "calls": calls, "writes": [c["name"] for c in calls if is_write(c["name"])],
                        "expected_tool": expected, "dup_of": seen.get(key)}
                if pos >= len(ids):
                    cache, pos = None, 0
                split = max(pos, min(nxt[k], len(ids) - 1))
                cache = feed(ids[pos:split], cache)
                reusable = k + 1 < len(prompts) and nxt[k] >= split
                snapshot = copy.deepcopy(cache) if reusable and cache is not None else None
                cache = feed(ids[split:], cache)
                dec.append(grab())
                tool_res = torch.zeros_like(dec[-1])
                name_pos = (rec.get("semantic_positions") or {}).get("tool_0_name") or []
                if calls and name_pos:
                    gen = rec["generated_ids"]
                    alone = tok.encode(calls[0]["name"], add_special_tokens=False)
                    base = name_pos[0] - len(ids)  # the logged span starts at the "=" of "<function=" (one token early)
                    j0 = next((s for s in range(max(0, base - 2), base + 4) if gen[s:s + len(alone)] == alone), None)
                    if j0 is None:
                        meta.update(tokenization_ok=False)
                    else:
                        exp = expected or calls[0]["name"]
                        exp_ids = tok.encode(exp, add_special_tokens=False)
                        d = next((i for i in range(min(len(alone), len(exp_ids))) if alone[i] != exp_ids[i]), None)
                        if d is None:
                            d = 0 if exp == calls[0]["name"] else min(len(alone), len(exp_ids)) - 1
                        upto = j0 + d  # generated tokens before the predicted name token
                        if upto > 0:
                            cache = feed(gen[:upto], cache)
                            tool_res = grab()
                        else:
                            tool_res = dec[-1].clone()
                        meta.update(tool_pos=len(ids) + upto, tool_div=d, chosen_tok=alone[d],
                                    expected_tok=exp_ids[d] if d < len(exp_ids) else None, chosen_name_tokens=alone,
                                    name_start=len(ids) + j0, tokenization_ok=True)
                tl.append(tool_res)
                cache, pos = (snapshot, split) if snapshot is not None else (None, 0)
                seen.setdefault(key, f"{cond}/{path.stem}#{rec['turn_index']}")
                turns.append(meta)
            out.parent.mkdir(parents=True, exist_ok=True)
            tmp = out.with_suffix(".tmp")
            torch.save({"turns": turns, "decision": torch.stack(dec), "tool": torch.stack(tl)}, tmp)
            tmp.rename(out)
            log(f"{cond}/{path.stem}: {len(turns)} turns ({sum(t['dup_of'] is not None for t in turns)} duplicate prompts), "
                f"{sum(bool(t['writes']) for t in turns)} write turns, {time.time() - started:.0f}s")
    log("J5_REPLAY_DONE")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
