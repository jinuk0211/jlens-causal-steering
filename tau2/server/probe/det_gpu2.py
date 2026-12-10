"""H3-C cross-GPU determinism check: replay logged H1 airline hdetect agent prompts (exact input_ids from telemetry)
through the production InstrumentedHFBackend.generate path with the hdetect agent config (detect trigger, strength 0,
greedy, max_new_tokens 4096, prefill chunk 4096, bf16), and save the completion token ids.  _render is replaced so the
prompt is the logged input_ids; everything else (prefill, trigger gate, generation control, decode) is the live code.
Usage (from tau2-bench/): CUDA_VISIBLE_DEVICES=<5|2> python det_gpu.py <tag>.  Writes probe/det_gpu/<tag>.json."""

import glob
import json
import os
import sys
import time
from pathlib import Path

R = Path("/home/project-b/LJW/tau2-steer")
sys.path.insert(0, str(R / "pilot"))
import pool  # noqa: E402

OUT = R / "probe/det_gpu"


def pick_prompts_old():
    recs = []
    for f in sorted(glob.glob("data/jlens-telemetry/pilot/airline/hdetect/*.jsonl")):
        for line in open(f):
            r = json.loads(line)
            if "input_ids" not in r or "generated_ids" not in r:
                continue
            n = len(r["generated_ids"])
            if 150 <= n <= 700:
                trig = bool(((r.get("intervention") or {}).get("vocab_trigger") or {}).get("triggered"))
                recs.append((len(r["input_ids"]), n, trig, f, r["turn_index"], r))
    recs.sort(key=lambda x: x[0])
    fired = [x for x in recs if x[2]]
    chosen = [recs[0], recs[len(recs) // 2], fired[-1] if fired else recs[-1]]
    return [{"file": Path(x[3]).name, "turn": x[4], "prompt_tokens": x[0], "orig_tokens": x[1], "orig_triggered": x[2],
             "input_ids": x[5]["input_ids"], "orig_ids": x[5]["generated_ids"], "task": str(x[5].get("task_id"))}
            for x in chosen]


def main():
    tag = sys.argv[1]
    import torch

    uuid = str(torch.cuda.get_device_properties(0).uuid)
    assert pool.gpu_ok(uuid), uuid
    from tau2.agent.jlens_agent import backend_config_from_agent_args
    from tau2.agent.jlens_backend import InstrumentedHFBackend
    from tau2.domains.airline.environment import get_environment

    argv = pool.tau2_argv("airline", "0", "hdetect")
    args = json.loads(argv[argv.index("--agent-llm-args") + 1])
    args.pop("jlens_telemetry_path")
    assert "max_time" not in args and args["jlens_intervention"]["strength"] == 0.0
    config = backend_config_from_agent_args(llm=argv[argv.index("--agent-llm") + 1], llm_args=args, task_id="det")
    backend = InstrumentedHFBackend(config)
    tools = get_environment().get_tools()
    device = backend.bundle.model.device
    prompts = pick_prompts()
    rows = []
    for p in prompts:
        ids = torch.tensor([p["input_ids"]], device=device)
        backend._render = lambda messages, tools, ids=ids, **kw: (ids, torch.ones_like(ids), "", {})
        torch.cuda.reset_peak_memory_stats()
        t0 = time.time()
        gen = backend.generate(messages=[], tools=tools, task_id=p["task"], turn_index=p["turn"],
                               boundaries=("after_user_message",))
        rec = gen.telemetry_record
        out = list(rec["generated_ids"])
        trig = bool(((rec.get("intervention") or {}).get("vocab_trigger") or {}).get("triggered"))
        rows.append({k: p[k] for k in ("file", "turn", "task", "prompt_tokens", "orig_tokens", "orig_triggered")}
                    | {"ids": out, "orig_ids": p["orig_ids"], "triggered": trig, "seconds": round(time.time() - t0, 1),
                       "peak_gb": round(torch.cuda.max_memory_allocated() / 2**30, 2),
                       "tools": [c["name"] for c in rec.get("tool_calls") or []]})
        print(f"{tag} {p['file']} turn {p['turn']} prompt {p['prompt_tokens']} -> {len(out)} tokens "
              f"(orig {p['orig_tokens']}, same as orig {out == p['orig_ids']}) trig {trig}/{p['orig_triggered']} "
              f"{rows[-1]['seconds']}s peak {rows[-1]['peak_gb']} GB", flush=True)
    OUT.mkdir(exist_ok=True)
    json.dump({"tag": tag, "gpu": os.environ["CUDA_VISIBLE_DEVICES"], "uuid": uuid, "rows": rows},
              open(OUT / f"{tag}.json", "w"))
    print(f"DET_GPU_DONE {tag}", flush=True)




def pick_prompts():
    out = []
    for spec in os.environ["DET_PROMPTS"].split(","):
        path, turn = spec.rsplit(":", 1)
        r = next(json.loads(x) for x in open(path) if json.loads(x)["turn_index"] == int(turn))
        trig = bool(((r.get("intervention") or {}).get("vocab_trigger") or {}).get("triggered"))
        out.append({"file": Path(path).parent.name + "/" + Path(path).name, "turn": int(turn), "prompt_tokens": len(r["input_ids"]),
                    "orig_tokens": len(r["generated_ids"]), "orig_triggered": trig, "input_ids": r["input_ids"],
                    "orig_ids": r["generated_ids"], "task": str(r.get("task_id"))})
    return out


OUT = R / "probe/det_gpu2"
if __name__ == "__main__":
    main()
