"""SADI equivalence gate (h-04, 11-17): chunk-aware SADI (tmp_sadi/sadi.py) under the production chunked prefill vs the
upstream edit (live official/sadi.py, unchanged) under one full-prompt forward, on logged trigger prompts.
Per prompt, through the live backend.generate with the h3_sadi config (logged input_ids, max_new_tokens capped at 1024):
  A  patched, chunked (prefill_chunk 4096)        = what h3_sadi will run
  B  upstream, full-prompt forward (chunk 0)      = the reference
  C  patched, full-prompt forward                 = must equal B exactly (same computation)
  D  upstream, chunked                            = the bug: 0 edits
  E  detect (no edit), chunked and full           = does chunking alone move the tokens on this prompt?
Gate: every prompt has the same edited layers / positions / units in A and B (one edit per layer at ntoks - 1), and A == B
token for token on >= 3 prompts, >= 1 of them longer than 4096 tokens.  Prints SADI_EQUIV PASS / FAIL.
Usage (from tau2-bench/): CUDA_VISIBLE_DEVICES=<2|5> python sadi_equiv.py"""

import dataclasses
import glob
import importlib.util
import json
import sys
import time
from pathlib import Path

R = Path("/home/project-b/LJW/tau2-steer")
sys.path.insert(0, str(R / "pilot"))
import pool  # noqa: E402

MOD = "jlens_causal.official.sadi"
MAX_NEW = 1024


def load_module(path):
    spec = importlib.util.spec_from_file_location(MOD, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[MOD] = mod
    spec.loader.exec_module(mod)
    return mod


def trig(r):
    return bool(((r.get("intervention") or {}).get("vocab_trigger") or {}).get("triggered"))


def pick():
    out = []
    smoke = glob.glob("data/jlens-telemetry/pilot_smoke_h3/airline/h3_detect/9-*.jsonl")
    for f in smoke:
        for line in open(f):
            r = json.loads(line)
            if trig(r) and r["turn_index"] == 9:
                out.append(("airline", f, r))
    for dom, n in (("airline", 3), ("retail", 2)):
        cands = []
        for f in sorted(glob.glob(f"data/jlens-telemetry/pilot/{dom}/hdetect/*.jsonl")):
            for line in open(f):
                r = json.loads(line)
                if trig(r) and 5000 <= len(r["input_ids"]) <= 12000 and len(r["generated_ids"]) <= 400:
                    cands.append((dom, f, r))
                    break
        cands.sort(key=lambda x: len(x[2]["input_ids"]))
        step = max(1, len(cands) // n)
        out += cands[::step][:n]
    return out


def main():
    import torch

    uuid = str(torch.cuda.get_device_properties(0).uuid)
    assert pool.gpu_ok(uuid), uuid
    from tau2.agent.jlens_agent import backend_config_from_agent_args
    from tau2.agent.jlens_backend import InstrumentedHFBackend
    from tau2.domains.airline.environment import get_environment as airline_env
    from tau2.domains.retail.environment import get_environment as retail_env

    live = R / "jlens-causal-steering/src/jlens_causal/official/sadi.py"
    patched = R / "tmp_sadi/sadi.py"
    tools = {"airline": airline_env().get_tools(), "retail": retail_env().get_tools()}

    def backend_for(cond):
        argv = pool.tau2_argv("airline", "0", cond)
        args = json.loads(argv[argv.index("--agent-llm-args") + 1])
        args.pop("jlens_telemetry_path")
        args["max_new_tokens"] = MAX_NEW
        cfg = backend_config_from_agent_args(llm=pool.MODEL, llm_args=args, task_id="sadi-equiv")
        return cfg

    cfg_sadi = backend_for("h3_sadi")
    cfg_det = backend_for("h3_detect")
    assert cfg_sadi.prefill_chunk == 4096 and cfg_sadi.intervention.method == "sadi"
    backend = InstrumentedHFBackend(cfg_sadi)
    device = backend.bundle.model.device
    prompts = pick()
    print(f"{len(prompts)} trigger prompts: " + ", ".join(f"{d} {Path(f).name.split('-')[0]} t{r['turn_index']} "
                                                       f"({len(r['input_ids'])} tok)" for d, f, r in prompts), flush=True)

    def run(r, dom, module_path, chunk, cfg):
        load_module(module_path)
        backend.config = dataclasses.replace(cfg, prefill_chunk=chunk)
        ids = torch.tensor([r["input_ids"]], device=device)
        backend._render = lambda messages, tools, ids=ids, **kw: (ids, torch.ones_like(ids), "", {})
        torch.cuda.reset_peak_memory_stats()
        t0 = time.time()
        gen = backend.generate(messages=[], tools=tools[dom], task_id=str(r.get("task_id")), turn_index=r["turn_index"],
                               boundaries=("after_user_message",))
        rec = gen.telemetry_record
        iv = rec.get("intervention") or {}
        off = iv.get("official") or {}
        return {"ids": list(rec["generated_ids"]), "active": bool(iv.get("active")), "trig": trig(rec),
                "edits": off.get("applied_edits"), "positions": off.get("edited_positions"), "units": off.get("units"),
                "s": round(time.time() - t0, 1), "peak": round(torch.cuda.max_memory_allocated() / 2**30, 2)}

    def first_diff(a, b):
        return next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), None if len(a) == len(b) else min(len(a), len(b)))

    rows, identical, structural_ok = [], 0, True
    n_layers = backend.bundle.lens_model.n_layers
    for dom, f, r in prompts:
        n = len(r["input_ids"])
        A = run(r, dom, patched, 4096, cfg_sadi)
        B = run(r, dom, live, 0, cfg_sadi)
        C = run(r, dom, patched, 0, cfg_sadi)
        E4 = run(r, dom, live, 4096, cfg_det)
        D = run(r, dom, live, 4096, cfg_sadi) if not rows else {**E4, "edits": None, "positions": None}
        E0 = run(r, dom, live, 0, cfg_det) if A["ids"] != B["ids"] else {**E4, "ids": None}
        want = sorted([ly, n - 1] for ly in range(n_layers))
        a_pos = sorted(A["positions"] or [])
        struct = (A["active"] and B["active"] and A["edits"] == B["edits"] == n_layers and a_pos == want
                  and A["units"] == B["units"] and C["edits"] == n_layers)
        structural_ok &= struct
        same = A["ids"] == B["ids"]
        identical += same and n > 4096
        row = {"domain": dom, "file": Path(f).name, "turn": r["turn_index"], "prompt_tokens": n,
               "struct_ok": struct, "A_eq_B": same, "A_vs_B_first_diff": first_diff(A["ids"], B["ids"]),
               "C_eq_B": C["ids"] == B["ids"], "D_edits": D["edits"], "D_eq_detect_chunked": D["ids"] == E4["ids"],
               "A_eq_detect_chunked": A["ids"] == E4["ids"],
               "detect_chunked_eq_full": None if E0["ids"] is None else E4["ids"] == E0["ids"],
               "detect_chunk_vs_full_first_diff": None if E0["ids"] is None else first_diff(E4["ids"], E0["ids"]),
               "edits": {"A": A["edits"], "B": B["edits"], "C": C["edits"], "D": D["edits"]},
               "tokens": {k: len(v["ids"]) for k, v in (("A", A), ("B", B), ("C", C), ("E4", E4)) if v["ids"] is not None},
               "seconds": {k: v["s"] for k, v in (("A", A), ("B", B), ("C", C), ("D", D))},
               "peak_gb": max(x["peak"] for x in (A, B, C, D, E4, E0)), "units": A["units"]}
        rows.append(row)
        print(json.dumps({k: v for k, v in row.items() if k != "units"}), flush=True)
    ok = structural_ok and identical >= 3
    json.dump(rows, open(R / "probe/sadi_equiv.json", "w"), indent=1)
    print(f"SADI_EQUIV {'PASS' if ok else 'FAIL'}: structure (A edits once per layer at ntoks-1, same units as B) "
          f"{'ok' if structural_ok else 'MISMATCH'} on {len(rows)} prompts; A == B token-identical on {identical}/{len(rows)} "
          f"(all > 4096 tokens); C == B {sum(r['C_eq_B'] for r in rows)}/{len(rows)}; upstream under chunking (D, first "
          f"prompt) edits {rows[0]['D_edits']}, output == detect {rows[0]['D_eq_detect_chunked']}; "
          f"A != detect {sum(not r['A_eq_detect_chunked'] for r in rows)}/{len(rows)}; where A != B, detect chunked == full: "
          f"{[r['detect_chunked_eq_full'] for r in rows if not r['A_eq_B']]}", flush=True)


if __name__ == "__main__":
    main()
