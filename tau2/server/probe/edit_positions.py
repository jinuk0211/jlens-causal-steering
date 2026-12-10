"""F-run (b): CAA, AUSteer and MERA stay on the chunked hooked prefill.  Evidence that the set of edited positions under the
production chunked prefill (prompt[:-1] in 4096-token chunks + the last prompt token alone) equals the upstream single
full-prompt forward, per method and layer, on one airline TRAIN prompt > 4096 tokens (max_new_tokens=1, so only the prompt
forward(s) and no decode).  Recorded without touching the edits:
  CAA     - upstream utils.helpers.add_vector_from_position is wrapped: absolute positions with position_id >= from_pos;
  AUSteer - forward pre-hooks next to the adapter's on o_proj of the masked layers: absolute positions of every call
            (the upstream mask line edits every position of every call);
  MERA    - upstream MERA.steer / optimise_steering_closed_form are wrapped: absolute positions where the closed-form
            condition moved the activation (per probed layer).
Usage (from tau2-bench/): CUDA_VISIBLE_DEVICES=<g> python edit_positions.py.  Prints EDIT_POSITIONS PASS / FAIL."""

import dataclasses
import glob
import json
import sys
import types
from pathlib import Path

R = Path("/home/project-b/LJW/tau2-steer")
sys.path.insert(0, str(R / "tmp_f"))
import pool  # noqa: E402

assert "/tmp_f/" in pool.__file__
TRAIN = set(json.loads(pool.F_MANIFEST.read_text())["splits"]["train_task_ids"])
CONDS = {"caa": "f_caa_s1", "austeer": "f_austeer_s20", "mera": "f_mera_s0.331"}
REC: dict = {}


def prompt():
    recs = []
    for f in sorted(glob.glob("data/jlens-telemetry/pilot/airline/hdetect/*.jsonl")):
        if Path(f).name.split("-")[0] in TRAIN:
            recs += [json.loads(x) for x in open(f)]
    recs = sorted((r for r in recs if 6000 <= len(r["input_ids"]) <= 12000), key=lambda r: len(r["input_ids"]))
    return recs[len(recs) // 2]


def install_recorders(model):
    from jlens_causal.official import caa, mera, upstream
    from jlens_causal.official.modelparts import decoder_layers, full_attention_layers

    real_import = upstream.import_upstream

    class Up:
        def __getattr__(self, key):
            return getattr(upstream, key)

        def import_upstream(self, method, name, *a, **kw):
            mod = real_import(method, name, *a, **kw)
            if method == "caa" and name == "utils.helpers":
                ns = types.SimpleNamespace(**{k: getattr(mod, k) for k in dir(mod) if not k.startswith("__")})

                def add_vector_from_position(matrix, vector, position_ids, from_pos=None):
                    from_id = from_pos if from_pos is not None else position_ids.min().item() - 1
                    REC.setdefault("caa", set()).update(int(p) for p in position_ids[position_ids >= from_id].tolist())
                    return mod.add_vector_from_position(matrix=matrix, vector=vector, position_ids=position_ids, from_pos=from_pos)

                ns.add_vector_from_position = add_vector_from_position
                return ns
            return mod

    caa.upstream = Up()
    by_mera = mera._modules()[2]
    base_steer, base_opt = by_mera.MERA.steer, by_mera.MERA.optimise_steering_closed_form
    state = {"seen": {}, "cur": None}

    def steer(self, activations, layer_idx):
        n = activations.shape[-2]
        start = state["seen"].get(layer_idx, 0)
        state["seen"][layer_idx] = start + n
        state["cur"] = (layer_idx, start)
        return base_steer(self, activations, layer_idx)

    def optimise(self, activations, vector):
        result = base_opt(self, activations, vector)
        layer_idx, start = state["cur"]
        cond = result[2].reshape(-1).tolist()
        REC.setdefault(("mera", layer_idx), set()).update(start + i for i, c in enumerate(cond) if c)
        return result

    by_mera.MERA.steer, by_mera.MERA.optimise_steering_closed_form = steer, optimise
    blocks = decoder_layers(model)
    seen = {}

    def pre(layer):
        def hook(module, args):
            if REC.get("_austeer_on"):
                n = args[0].shape[1]
                start = seen.get(layer, 0)
                seen[layer] = start + n
                REC.setdefault(("austeer", layer), set()).update(range(start, start + n))
        return hook

    for layer in full_attention_layers(model):
        blocks[layer].self_attn.o_proj.register_forward_pre_hook(pre(layer))
    return state, seen


def main():
    import torch

    uuid = str(torch.cuda.get_device_properties(0).uuid)
    assert pool.gpu_ok(uuid), uuid
    from tau2.agent.jlens_agent import backend_config_from_agent_args
    from tau2.agent.jlens_backend import InstrumentedHFBackend
    from tau2.domains.airline.environment import get_environment

    tools = get_environment().get_tools()
    r = prompt()
    n = len(r["input_ids"])
    print(f"prompt: airline task {r.get('task_id')} turn {r['turn_index']}, {n} tokens", flush=True)
    backend = None
    mstate = aseen = None
    rows, ok_all = [], True
    for method, cond in CONDS.items():
        argv = pool.tau2_argv("airline", "0", cond)
        args = json.loads(argv[argv.index("--agent-llm-args") + 1])
        args.pop("jlens_telemetry_path")
        args["max_new_tokens"] = 1
        cfg = backend_config_from_agent_args(llm=pool.MODEL, llm_args=args, task_id="edit-positions")
        assert cfg.intervention.trigger_spec_path is None and cfg.prefill_chunk == 4096
        if backend is None:
            backend = InstrumentedHFBackend(cfg)
            mstate, aseen = install_recorders(backend.bundle.model)
        device = backend.bundle.model.device
        sets = {}
        for label, chunk in (("chunked", 4096), ("full", 0)):
            REC.clear()
            mstate["seen"].clear()
            aseen.clear()
            REC["_austeer_on"] = method == "austeer"
            backend.config = dataclasses.replace(cfg, prefill_chunk=chunk)
            ids = torch.tensor([r["input_ids"]], device=device)
            backend._render = lambda messages, tools, ids=ids, **kw: (ids, torch.ones_like(ids), "", {})
            gen = backend.generate(messages=[], tools=tools, task_id="0", turn_index=r["turn_index"],
                                   boundaries=("after_user_message",))
            iv = gen.telemetry_record.get("intervention") or {}
            active_layers = None
            if method == "austeer":
                active_layers = {int(k) for k in (iv.get("official") or {}).get("units", {})}
            got = {}
            for key, pos in REC.items():
                if key == "_austeer_on":
                    continue
                if method == "austeer" and (key[0] != "austeer" or key[1] not in active_layers):
                    continue
                if method in ("caa", "mera") and (key if isinstance(key, str) else key[0]) != method:
                    continue
                got[str(key)] = sorted(p for p in pos if p < n)
            sets[label] = {"positions": got, "edits": iv.get("applied_official_edits"), "active": iv.get("active"),
                           "reused": iv.get("prefix_cache_reused")}
        same = sets["chunked"]["positions"] == sets["full"]["positions"] and bool(sets["full"]["positions"])
        ok_all &= same
        summary = {k: (len(v), v[0] if v else None, v[-1] if v else None) for k, v in sets["full"]["positions"].items()}
        row = {"method": method, "cond": cond, "prompt_tokens": n, "same_positions": same,
               "layers": len(sets["full"]["positions"]), "full (count, first, last) per layer": summary,
               "chunked_layers_differing": [k for k in sets["full"]["positions"]
                                            if sets["chunked"]["positions"].get(k) != sets["full"]["positions"][k]],
               "edits": {k: v["edits"] for k, v in sets.items()}, "prefix_reused": {k: v["reused"] for k, v in sets.items()}}
        rows.append(row)
        print(json.dumps(row), flush=True)
    json.dump(rows, open(R / "probe/edit_positions.json", "w"), indent=1)
    print(f"EDIT_POSITIONS {'PASS' if ok_all else 'FAIL'}: prompt {n} tokens; "
          + "; ".join(f"{x['method']} {'same' if x['same_positions'] else 'DIFFERENT'} edited prompt positions on "
                      f"{x['layers']} layer(s)" for x in rows), flush=True)


if __name__ == "__main__":
    main()
