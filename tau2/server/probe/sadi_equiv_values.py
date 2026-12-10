"""SADI gate criterion (ii), edited values: for the same trigger prompts as sadi_equiv.py, run A (chunk-aware tmp_sadi/sadi.py,
chunked prefill 4096) and B (live upstream sadi.py, one full-prompt forward) and capture, per layer, the hidden output at
absolute position ntoks-1 right after SADI's edit hook (the upstream nethook.TraceDict edit_output is wrapped; the edit
itself is untouched).  Per prompt and layer: same position edited, same units, max |A - B| / ||B|| <= 1e-2.
Prints SADI_VALUES PASS / FAIL.  Usage (from tau2-bench/): CUDA_VISIBLE_DEVICES=<2|5> python sadi_equiv_values.py"""

import dataclasses
import importlib
import json
import sys
import types
from pathlib import Path

R = Path("/home/project-b/LJW/tau2-steer")
sys.path.insert(0, str(R / "probe"))
sys.path.insert(0, str(R / "pilot"))
import pool  # noqa: E402
import sadi_equiv as se  # noqa: E402

CAP: dict = {}
CALLS: dict = {}
CHANGE: dict = {}
NTOKS = [0]


def proxy_upstream():
    real = importlib.import_module("jlens_causal.official.upstream")

    class Proxy:
        def __getattr__(self, key):
            return getattr(real, key)

        def import_upstream(self, method, name, *a, **kw):
            mod = real.import_upstream(method, name, *a, **kw)
            if name != "util.nethook":
                return mod
            real_td = mod.TraceDict

            def trace_dict(model, layers=None, *args, edit_output=None, **kwargs):
                seen = {}

                def wrapped(output, layer):
                    h = output[0] if isinstance(output, tuple) else output
                    start = seen.get(layer, 0)
                    seen[layer] = start + h.shape[1]
                    t = NTOKS[0] - 1 - start
                    before = h[0, t, :].float().cpu().clone() if 0 <= t < h.shape[1] else None
                    out = edit_output(output, layer)
                    h2 = out[0] if isinstance(out, tuple) else out
                    if len(CALLS.setdefault(layer, [])) < 6:
                        CALLS[layer].append([start, int(h.shape[1]), h2 is h, bool(h.is_contiguous())])
                    if before is not None:
                        CAP[layer] = h[0, t, :].float().cpu().clone()
                        CHANGE[layer] = float((CAP[layer] - before).abs().max())
                    return out

                return real_td(model, layers, *args, edit_output=wrapped if edit_output else None, **kwargs)

            ns = types.SimpleNamespace(**{k: getattr(mod, k) for k in dir(mod) if not k.startswith("__")})
            ns.TraceDict = trace_dict
            return ns

    return Proxy()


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
    argv = pool.tau2_argv("airline", "0", "h3_sadi")
    args = json.loads(argv[argv.index("--agent-llm-args") + 1])
    args.pop("jlens_telemetry_path")
    args["max_new_tokens"] = 1024
    cfg = backend_config_from_agent_args(llm=pool.MODEL, llm_args=args, task_id="sadi-values")
    backend = InstrumentedHFBackend(cfg)
    device = backend.bundle.model.device
    up = proxy_upstream()

    def run(r, dom, module_path, chunk):
        mod = se.load_module(module_path)
        mod.upstream = up
        CAP.clear()
        CALLS.clear()
        CHANGE.clear()
        NTOKS[0] = len(r["input_ids"])
        backend.config = dataclasses.replace(cfg, prefill_chunk=chunk)
        ids = torch.tensor([r["input_ids"]], device=device)
        backend._render = lambda messages, tools, ids=ids, **kw: (ids, torch.ones_like(ids), "", {})
        gen = backend.generate(messages=[], tools=tools[dom], task_id=str(r.get("task_id")), turn_index=r["turn_index"],
                               boundaries=("after_user_message",))
        off = (gen.telemetry_record.get("intervention") or {}).get("official") or {}
        last = max(CALLS, key=lambda k: int(k.split(".")[-2])) if CALLS else None
        return {"cap": dict(CAP), "units": off.get("units"), "edits": off.get("applied_edits"),
                "ids": list(gen.telemetry_record["generated_ids"]),
                "calls_last_layer": {last: CALLS.get(last)} if last else {},
                "edit_change_max": max(CHANGE.values()) if CHANGE else None,
                "edit_change_by_layer": {k.split(".")[-2]: round(v, 4) for k, v in CHANGE.items()}}

    ok_all, rows = True, []
    for dom, f, r in se.pick():
        A = run(r, dom, patched, 4096)
        B = run(r, dom, live, 0)
        layers = sorted(B["cap"])
        rel = []
        for layer in layers:
            a, b = A["cap"].get(layer), B["cap"][layer]
            rel.append(float("inf") if a is None else float((a - b).abs().max() / b.norm().clamp_min(1e-12)))
        ok = (len(layers) == len(A["cap"]) == B["edits"] == A["edits"] and A["units"] == B["units"]
              and max(rel) <= 1e-2)
        ok_all &= ok
        row = {"domain": dom, "file": Path(f).name, "turn": r["turn_index"], "prompt_tokens": len(r["input_ids"]),
               "layers_captured": {"A": len(A["cap"]), "B": len(layers)}, "edits": {"A": A["edits"], "B": B["edits"]},
               "units_equal": A["units"] == B["units"], "max_rel_diff": max(rel), "exact_layers": sum(x == 0 for x in rel),
               "A_eq_B_tokens": A["ids"] == B["ids"], "ok": ok,
               "calls_last_layer": {"A": A["calls_last_layer"], "B": B["calls_last_layer"]},
               "edit_change_max": {"A": A["edit_change_max"], "B": B["edit_change_max"]},
               "edit_change_by_layer": {"A": A["edit_change_by_layer"], "B": B["edit_change_by_layer"]}}
        rows.append(row)
        print(json.dumps(row), flush=True)
    json.dump(rows, open(R / "probe/sadi_equiv_values.json", "w"), indent=1)
    print(f"SADI_VALUES {'PASS' if ok_all else 'FAIL'}: {len(rows)} prompts; per prompt edited layers A/B "
          f"{[r['layers_captured']['A'] for r in rows]}/{[r['layers_captured']['B'] for r in rows]}, units equal "
          f"{sum(r['units_equal'] for r in rows)}/{len(rows)}, max rel diff of the edited hidden "
          f"{max(r['max_rel_diff'] for r in rows):.2e} (bitwise-equal layers {sum(r['exact_layers'] for r in rows)}/"
          f"{sum(r['layers_captured']['B'] for r in rows)})", flush=True)


if __name__ == "__main__":
    main()
