"""Option F gate for CAST and ITI (F-run): with the tmp_ff backend (official SADI/CAST/ITI active turn -> one full-prompt
forward), F = production config (prefill_chunk 4096) vs B = upstream reference (prefill_chunk 0, no prefix at all) must be
token-identical on every prompt; C = the deployed backend's chunked path (CAST/ITI re-prefilled in chunks) shows what the
fix changes.  Logged: CAST condition_met / similarities / edits, ITI edits.  Prompts: 4 airline TRAIN turns (h3_detect or
hdetect telemetry; one of them > 20k tokens).  Usage (from tau2-bench/): PYTHONPATH=<R>/tmp_ff/src CUDA_VISIBLE_DEVICES=<g>
python ff_equiv.py.  C swaps the predicate back to SADI-only in-process.  Prints FF_EQUIV PASS / FAIL."""

import dataclasses
import glob
import json
import sys
import time
from pathlib import Path

R = Path("/home/project-b/LJW/tau2-steer")
sys.path.insert(0, str(R / "tmp_f"))
import pool  # noqa: E402

assert "/tmp_f/" in pool.__file__

TRAIN = set(json.loads((R / "jlens-causal-steering/configs/taubench_airline_official_baselines_qwen35_4b.json")
                       .read_text())["splits"]["train_task_ids"])
CONDS = {"cast": "f_cast_s1.5", "iti": "f_iti_s10"}


def prompts():
    recs = []
    for f in sorted(glob.glob("data/jlens-telemetry/pilot/airline/hdetect/*.jsonl")):
        if Path(f).name.split("-")[0] not in TRAIN:
            continue
        for line in open(f):
            r = json.loads(line)
            if 30 <= len(r["generated_ids"]) <= 300:
                recs.append(r)
    recs.sort(key=lambda r: len(r["input_ids"]))
    pick = [recs[len(recs) // 5], recs[len(recs) // 2], recs[(4 * len(recs)) // 5]]
    assert all(len(r["input_ids"]) > 4096 for r in pick)
    long = [r for r in recs if len(r["input_ids"]) > 20000]
    return pick + (long[-1:] if long else [recs[-1]])


def main():
    import torch

    import tau2.agent.jlens_backend as jb

    assert "/tmp_ff/src/" in jb.__file__, jb.__file__
    uuid = str(torch.cuda.get_device_properties(0).uuid)
    assert pool.gpu_ok(uuid), uuid
    from tau2.agent.jlens_agent import backend_config_from_agent_args
    from tau2.domains.airline.environment import get_environment

    tools = get_environment().get_tools()
    rows, ok_all = [], True
    for method, cond in CONDS.items():
        argv = pool.tau2_argv("airline", "0", cond)
        args = json.loads(argv[argv.index("--agent-llm-args") + 1])
        args.pop("jlens_telemetry_path")
        args["max_new_tokens"] = 512
        cfg = backend_config_from_agent_args(llm=pool.MODEL, llm_args=args, task_id="ff-equiv")
        assert cfg.prefill_chunk == 4096 and cfg.intervention.trigger_spec_path is None
        backend = jb.InstrumentedHFBackend(cfg)
        device = backend.bundle.model.device

        def run(r, chunk, full_forward=True):
            backend.config = dataclasses.replace(cfg, prefill_chunk=chunk)
            ids = torch.tensor([r["input_ids"]], device=device)
            backend._render = lambda messages, tools, ids=ids, **kw: (ids, torch.ones_like(ids), "", {})
            saved = jb._full_prompt_official
            if not full_forward:
                jb._full_prompt_official = lambda iv: iv is not None and iv.method == "sadi"
            torch.cuda.reset_peak_memory_stats()
            t0 = time.time()
            try:
                gen = backend.generate(messages=[], tools=tools, task_id="0", turn_index=r["turn_index"],
                                       boundaries=("after_user_message",))
            finally:
                jb._full_prompt_official = saved
            iv = gen.telemetry_record.get("intervention") or {}
            off = iv.get("official") or {}
            return {"ids": list(gen.telemetry_record["generated_ids"]), "active": iv.get("active"),
                    "iti_layers": len(off.get("layers") or []),
                    "edits": iv.get("applied_official_edits"), "condition_met": off.get("condition_met"),
                    "similarity": off.get("condition_similarity"), "reused": iv.get("prefix_cache_reused"),
                    "s": round(time.time() - t0, 1), "peak": round(torch.cuda.max_memory_allocated() / 2**30, 2)}

        for r in prompts():
            F = run(r, 4096)
            B = run(r, 0)
            C = run(r, 4096, full_forward=False)
            ok = (F["active"] and F["ids"] == B["ids"] and F["edits"] == B["edits"] and F["condition_met"] == B["condition_met"]
                  and F["similarity"] == B["similarity"])
            extra = {}
            if method == "iti":
                L = F["iti_layers"]
                extra = {"iti_layers": L, "decode_steps_F": len(F["ids"]) - 1, "edits_per_layer_F": F["edits"] / L if L else None,
                         "edits_per_layer_C": C["edits"] / L if L else None, "generated_C": len(C["ids"])}
                ok = ok and L > 0 and F["edits"] == (len(F["ids"]) - 1) * L
                extra["chunked_edits_last_prompt_token_too"] = C["edits"] == len(C["ids"]) * L
            if method == "cast":
                ok = ok and F["condition_met"] is not None and bool(F["similarity"])
            ok_all &= ok
            row = {"method": method, "task": str(r.get("task_id")), "turn": r["turn_index"], "prompt_tokens": len(r["input_ids"]),
                   "F_eq_B": F["ids"] == B["ids"], "edits": {"F": F["edits"], "B": B["edits"], "C_chunked": C["edits"]},
                   "condition_met": {"F": F["condition_met"], "B": B["condition_met"], "C_chunked": C["condition_met"]},
                   "similarity": {"F": F["similarity"], "C_chunked": C["similarity"]},
                   "C_eq_B": C["ids"] == B["ids"], "tokens": {"F": len(F["ids"]), "B": len(B["ids"]), "C": len(C["ids"])},
                   "peak_gb": {"F": F["peak"], "C": C["peak"]}, "ok": ok, **extra}
            rows.append(row)
            print(json.dumps(row), flush=True)
        del backend
        torch.cuda.empty_cache()
    json.dump(rows, open(R / "probe/ff_equiv.json", "w"), indent=1)
    print(f"FF_EQUIV {'PASS' if ok_all else 'FAIL'}: F == B token-identical {sum(r['F_eq_B'] for r in rows)}/{len(rows)} "
          f"(cast {sum(r['F_eq_B'] for r in rows if r['method'] == 'cast')}/{sum(r['method'] == 'cast' for r in rows)}, "
          f"iti {sum(r['F_eq_B'] for r in rows if r['method'] == 'iti')}/{sum(r['method'] == 'iti' for r in rows)}); "
          f"chunked path == B {sum(r['C_eq_B'] for r in rows)}/{len(rows)}; CAST condition_met F/C "
          f"{[(r['condition_met']['F'], r['condition_met']['C_chunked']) for r in rows if r['method'] == 'cast']}; "
          f"ITI edits F/C {[(r['edits']['F'], r['edits']['C_chunked']) for r in rows if r['method'] == 'iti']}; "
          f"peak GB F {max(r['peak_gb']['F'] for r in rows)}", flush=True)


if __name__ == "__main__":
    main()
