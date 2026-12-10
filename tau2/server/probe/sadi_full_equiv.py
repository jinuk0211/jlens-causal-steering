"""Option F gate: tmp_sadifull backend (official SADI active turn -> no prefix cache, one full-prompt forward; upstream
official/sadi.py unchanged) under the production config (prefill_chunk 4096) = F, vs the upstream reference B (same
backend, prefill_chunk 0: no prefix at all).  Same 6 trigger prompts as sadi_equiv.py plus the longest logged trigger
prompt (memory).  Gate: F == B token-identical with 32 edits on every prompt.  Prints SADI_FULL PASS / FAIL.
Usage (from tau2-bench/): PYTHONPATH=<R>/tmp_sadifull/src CUDA_VISIBLE_DEVICES=<2|5> python sadi_full_equiv.py"""

import dataclasses
import glob
import json
import sys
import time
from pathlib import Path

R = Path("/home/project-b/LJW/tau2-steer")
sys.path.insert(0, str(R / "probe"))
sys.path.insert(0, str(R / "pilot"))
import pool  # noqa: E402
import sadi_equiv as se  # noqa: E402


def main():
    import torch

    import tau2.agent.jlens_backend as jb

    assert "/tmp_sadifull/src/" in jb.__file__, jb.__file__
    import jlens_causal.official.sadi as sadi_mod

    assert "/jlens-causal-steering/src/" in sadi_mod.__file__, sadi_mod.__file__
    uuid = str(torch.cuda.get_device_properties(0).uuid)
    assert pool.gpu_ok(uuid), uuid
    from tau2.agent.jlens_agent import backend_config_from_agent_args
    from tau2.domains.airline.environment import get_environment as airline_env
    from tau2.domains.retail.environment import get_environment as retail_env

    tools = {"airline": airline_env().get_tools(), "retail": retail_env().get_tools()}
    argv = pool.tau2_argv("airline", "0", "h3_sadi")
    args = json.loads(argv[argv.index("--agent-llm-args") + 1])
    args.pop("jlens_telemetry_path")
    args["max_new_tokens"] = 1024
    cfg = backend_config_from_agent_args(llm=pool.MODEL, llm_args=args, task_id="sadi-full")
    assert cfg.prefill_chunk == 4096
    backend = jb.InstrumentedHFBackend(cfg)
    device = backend.bundle.model.device
    prompts = se.pick()
    longest = None
    for f in sorted(glob.glob("data/jlens-telemetry/pilot/airline/hdetect/*.jsonl")):
        for line in open(f):
            r = json.loads(line)
            if se.trig(r) and len(r["generated_ids"]) <= 400 and (longest is None or len(r["input_ids"]) > len(longest[2]["input_ids"])):
                longest = ("airline", f, r)
    prompts.append(longest)

    def run(r, dom, chunk):
        backend.config = dataclasses.replace(cfg, prefill_chunk=chunk)
        ids = torch.tensor([r["input_ids"]], device=device)
        backend._render = lambda messages, tools, ids=ids, **kw: (ids, torch.ones_like(ids), "", {})
        torch.cuda.reset_peak_memory_stats()
        t0 = time.time()
        gen = backend.generate(messages=[], tools=tools[dom], task_id=str(r.get("task_id")), turn_index=r["turn_index"],
                               boundaries=("after_user_message",))
        iv = gen.telemetry_record.get("intervention") or {}
        return {"ids": list(gen.telemetry_record["generated_ids"]), "active": bool(iv.get("active")),
                "edits": (iv.get("official") or {}).get("applied_edits"), "reused": iv.get("prefix_cache_reused"),
                "s": round(time.time() - t0, 1), "peak": round(torch.cuda.max_memory_allocated() / 2**30, 2)}

    rows, ok_all = [], True
    for dom, f, r in prompts:
        F = run(r, dom, 4096)
        B = run(r, dom, 0)
        ok = F["active"] and B["active"] and F["edits"] == B["edits"] == 32 and F["ids"] == B["ids"]
        ok_all &= ok
        row = {"domain": dom, "file": Path(f).name, "turn": r["turn_index"], "prompt_tokens": len(r["input_ids"]),
               "F_eq_B": F["ids"] == B["ids"], "edits": {"F": F["edits"], "B": B["edits"]},
               "tokens": {"F": len(F["ids"]), "B": len(B["ids"])}, "F_prefix_reused": F["reused"],
               "seconds": {"F": F["s"], "B": B["s"]}, "peak_gb": {"F": F["peak"], "B": B["peak"]}, "ok": ok}
        rows.append(row)
        print(json.dumps(row), flush=True)
    json.dump(rows, open(R / "probe/sadi_full_equiv.json", "w"), indent=1)
    print(f"SADI_FULL {'PASS' if ok_all else 'FAIL'}: F == B token-identical {sum(r['F_eq_B'] for r in rows)}/{len(rows)}, "
          f"edits F {[r['edits']['F'] for r in rows]}; prompt tokens {[r['prompt_tokens'] for r in rows]}; peak GB F "
          f"{[r['peak_gb']['F'] for r in rows]}", flush=True)


if __name__ == "__main__":
    main()
