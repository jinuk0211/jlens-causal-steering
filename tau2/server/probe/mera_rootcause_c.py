"""MERA root-cause check (h-04, before any f_mera phase-S unit).  GPU, one model (the live backend's).
(a) per alpha in {0.661, 0.331, 0.001}: on 3 airline TRAIN prompts (incl. the smoke t9 turn-0 prompt), 24 generated tokens
    through backend.generate: fraction of positions where the closed-form edit fired (sigma(w.x) > logit(alpha) under the
    runner flags with_both), split into prompt positions and decode positions, plus the range of sigma(w.x) at decode tokens.
(b) probe orientation: on the 56 fit pairs, the probe output w.h at the last shared token vs the error target
    (1 - p(repaired)/(p(repaired)+p(failed))): Spearman per layer, number of layers with a positive correlation.
(c) adapter vs upstream on one clean prompt at alpha 0.331: the post_attention_layernorm output after our hook (the adapter's
    fp32 cast around upstream MERA.steer) vs upstream MERA.steer applied directly to the fp32 cast of the same clean output.
    (Upstream on bf16 activations raises: bf16 @ fp32 probe.)
Prints MERA_ROOTCAUSE ... and writes probe/mera_rootcause.json.  Usage (from tau2-bench/): CUDA_VISIBLE_DEVICES=2 python mera_rootcause.py"""

import dataclasses
import glob
import importlib.util
import json
import math
import sys
from pathlib import Path

R = Path("/home/project-b/LJW/tau2-steer")
sys.path.insert(0, str(R / "pilot"))
import pool  # noqa: E402

spec = importlib.util.spec_from_file_location("fit_cast_mera", R / "probe/fit_cast_mera.py")
fcm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fcm)
TRAIN = set(json.loads(pool.F_MANIFEST.read_text())["splits"]["train_task_ids"])


def spearman(x, y):
    def ranks(v):
        order = sorted(range(len(v)), key=lambda i: v[i])
        r = [0.0] * len(v)
        for k, i in enumerate(order):
            r[i] = float(k)
        return r
    rx, ry = ranks(x), ranks(y)
    mx, my = sum(rx) / len(rx), sum(ry) / len(ry)
    cov = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    sx = math.sqrt(sum((a - mx) ** 2 for a in rx))
    sy = math.sqrt(sum((b - my) ** 2 for b in ry))
    return cov / (sx * sy) if sx and sy else float("nan")


def main():
    import torch

    from jlens_causal.official import mera as mera_mod
    from jlens_causal.official.modelparts import decoder_layers
    from tau2.agent.jlens_agent import backend_config_from_agent_args
    from tau2.agent.jlens_backend import InstrumentedHFBackend
    from tau2.domains.airline.environment import get_environment

    assert pool.gpu_ok(str(torch.cuda.get_device_properties(0).uuid))
    argv = pool.tau2_argv("airline", "9", "f_mera_s0.331")
    args = json.loads(argv[argv.index("--agent-llm-args") + 1])
    args.pop("jlens_telemetry_path")
    args["max_new_tokens"] = 24
    cfg = backend_config_from_agent_args(llm=pool.MODEL, llm_args=args, task_id="mera-rootcause")
    backend = InstrumentedHFBackend(cfg)
    model, tok = backend.bundle.model, backend.bundle.tokenizer
    device = model.device
    tools = get_environment().get_tools()
    art = torch.load(R / "artifacts/mera-official.pt", map_location="cpu", weights_only=False)
    probe = {int(k): v.float() for k, v in art["state"]["probe_weights"].items()}
    by_mera = mera_mod._modules()[2]
    out = {}

    smoke = glob.glob("data/jlens-telemetry/pilot_smoke_f/airline/f_detect/9-*.jsonl")[0]
    prompts = [next(json.loads(x) for x in open(smoke) if json.loads(x)["turn_index"] == 0)]
    for f in sorted(glob.glob("data/jlens-telemetry/pilot/airline/hdetect/*.jsonl")):
        if Path(f).name.split("-")[0] in TRAIN and len(prompts) < 3:
            recs = [json.loads(x) for x in open(f)]
            prompts.append(recs[len(recs) // 2])
    r = prompts[1]
    ids = torch.tensor([r["input_ids"][:4000]], device=device)
    blocks = decoder_layers(model)
    layer = 16
    caught = {}

    def first(module, a, o):
        caught["clean"] = (o[0] if isinstance(o, tuple) else o).detach().clone()

    h1 = blocks[layer].post_attention_layernorm.register_forward_hook(first)
    with mera_mod.steer(model, tok, art, strength=0.331, layer=20, prompt_ids=[],
                        options={"apply_token_pos_to_steer": "all", "derive_with_sigmoid": True, "derive_with_logit": True}):
        def last(module, a, o):
            caught["steered"] = (o[0] if isinstance(o, tuple) else o).detach().clone()
        h2 = blocks[layer].post_attention_layernorm.register_forward_hook(last)
        with torch.no_grad():
            model(input_ids=ids, logits_to_keep=1)
        h2.remove()
    h1.remove()
    view = type("V", (), {})()
    view.model = type("M", (), {"layers": blocks})()
    view.device = device
    ref = by_mera.MERA(view, tok, {}, {}, {
        "probe_weights": {int(k): v.numpy() for k, v in art["state"]["probe_weights"].items()}, "mode": "optimal_probe",
        "alpha_value": 0.331, "best_alpha_last": 0.331, "best_alpha_exact": 0.331, "apply_token_pos_to_steer": "all",
        "derive_with_all": True, "derive_with_sigmoid": True, "derive_with_logit": True, "log_with_wandb": False, "debug": False})
    upstream = ref.steer(caught["clean"].float(), layer).to(caught["steered"].dtype)
    diff = float((upstream - caught["steered"]).abs().max())
    moved = float((caught["steered"].float() - caught["clean"].float()).norm(dim=-1).mean())
    out["c"] = {"layer": layer, "positions": int(ids.shape[1]), "max_abs_diff_adapter_vs_upstream": diff,
                "bitwise_equal": diff == 0.0, "mean_edit_norm": moved,
                "mean_clean_norm": float(caught["clean"].float().norm(dim=-1).mean())}
    print("c:", json.dumps(out["c"]), flush=True)
    prev = json.load(open(R / "probe/mera_rootcause.json")) if (R / "probe/mera_rootcause.json").exists() else {}
    prev["c"] = out["c"]
    json.dump(prev, open(R / "probe/mera_rootcause.json", "w"), indent=1, default=str)
    print(f"MERA_ROOTCAUSE_C: adapter vs upstream MERA.steer on layer {layer}, {out['c']['positions']} positions: max abs diff "
          f"{out['c']['max_abs_diff_adapter_vs_upstream']} (bitwise {out['c']['bitwise_equal']}); mean edit norm "
          f"{out['c']['mean_edit_norm']:.3f} vs activation norm {out['c']['mean_clean_norm']:.3f}", flush=True)


if __name__ == "__main__":
    main()
