"""CAST root-cause check (h-04, before any f_cast phase-S unit).  GPU, one model (the live backend's, f_cast_s1.5 config).
(a) condition score (LeashLayer: cosine(mean_h, tanh(P mean_h)) at the condition layer, first forward = whole prompt) vs the
    fitted threshold on the 56 fit condition pairs (positive = bad-write context, negative = matched clean context) and 10
    clean first-turn TRAIN prompts; met rates, AUC, F1 at the fitted threshold vs the always-fire F1; comparator semantics
    (upstream: 'smaller' => met iff similarity > threshold, the same rule in find_best_condition_point and LeashLayer).
(b) behavior direction norm x strength vs the residual norm at the inputs of the behavior layers.
(c) one prompt (the smoke t9 turn-0 prompt, where CAST capped) through upstream activation_steering.MalleableModel.respond
    (same artifact and settings, greedy, 64 tokens) vs our backend.generate: condition_met, similarity, output text.
Prints CAST_ROOTCAUSE <verdict-hint> and writes probe/cast_rootcause.json.  Usage (from tau2-bench/):
CUDA_VISIBLE_DEVICES=2 python cast_rootcause.py"""

import copy
import dataclasses
import glob
import importlib.util
import json
import statistics
import sys
from pathlib import Path

R = Path("/home/project-b/LJW/tau2-steer")
sys.path.insert(0, str(R / "pilot"))
import pool  # noqa: E402

spec = importlib.util.spec_from_file_location("fit_cast_mera", R / "probe/fit_cast_mera.py")
fcm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fcm)
TRAIN = set(json.loads(pool.F_MANIFEST.read_text())["splits"]["train_task_ids"])


def auc(pos, neg):
    wins = sum((p > n) + 0.5 * (p == n) for p in pos for n in neg)
    return wins / (len(pos) * len(neg))


def main():
    import numpy as np
    import torch

    from jlens_causal.official import cast as cast_mod
    from tau2.agent.jlens_agent import backend_config_from_agent_args
    from tau2.agent.jlens_backend import InstrumentedHFBackend
    from tau2.domains.airline.environment import get_environment

    assert pool.gpu_ok(str(torch.cuda.get_device_properties(0).uuid))
    argv = pool.tau2_argv("airline", "9", "f_cast_s1.5")
    args = json.loads(argv[argv.index("--agent-llm-args") + 1])
    args.pop("jlens_telemetry_path")
    args["max_new_tokens"] = 64
    cfg = backend_config_from_agent_args(llm=pool.MODEL, llm_args=args, task_id="cast-rootcause")
    backend = InstrumentedHFBackend(cfg)
    model, tok = backend.bundle.model, backend.bundle.tokenizer
    device = model.device
    art = torch.load(R / "artifacts/cast-official.pt", map_location="cpu", weights_only=False)
    fit = art["fit"]
    out = {"fit": {k: fit[k] for k in ("condition_layers", "condition_threshold", "condition_comparator_threshold_is",
                                         "condition_threshold_comparison_mode", "condition_f1", "behavior_layers",
                                         "behavior_accumulate_last_x_tokens")}}
    print("fit:", out["fit"], flush=True)

    tasks = {str(t["id"]): t for t in json.loads(Path("data/tau2/domains/airline/tasks.json").read_text())}
    examples = fcm.fb.load_examples(tasks)
    cpairs = fcm.condition_pairs(tasks, examples)
    clean = []
    for f in sorted(glob.glob("data/jlens-telemetry/pilot/airline/hdetect/*.jsonl")):
        if Path(f).name.split("-")[0] in TRAIN and len(clean) < 10:
            r0 = next(json.loads(x) for x in open(f) if json.loads(x)["turn_index"] == 0)
            clean.append(r0["rendered_context"])

    def condition(text):
        ids = torch.tensor([tok(text, add_special_tokens=False)["input_ids"]], device=device)
        with cast_mod.steer(model, tok, art, strength=1.5, layer=20, prompt_ids=[], options={}) as trace:
            with torch.no_grad():
                model(input_ids=ids, logits_to_keep=1)
        sim = trace.get("condition_similarity") or {}
        return float(next(iter(sim.values()))) if sim else float("nan"), bool(trace.get("condition_met"))

    pos = [condition(p["positive_prompt"]) for p in cpairs]
    neg = [condition(p["negative_prompt"]) for p in cpairs]
    cln = [condition(t) for t in clean]
    thr = fit["condition_threshold"]
    tp = sum(m for _, m in pos)
    fp = sum(m for _, m in neg)
    f1 = 2 * tp / (2 * tp + fp + (len(pos) - tp)) if tp else 0.0
    always = 2 * len(pos) / (2 * len(pos) + len(neg))
    out["a"] = {"threshold": thr, "met_positive": f"{tp}/{len(pos)}", "met_negative": f"{fp}/{len(neg)}",
                "met_clean_first_turn": f"{sum(m for _, m in cln)}/{len(cln)}",
                "sim_positive_median": statistics.median(s for s, _ in pos), "sim_negative_median": statistics.median(s for s, _ in neg),
                "sim_clean": [round(s, 4) for s, _ in cln], "auc_pos_vs_neg": auc([s for s, _ in pos], [s for s, _ in neg]),
                "f1_at_threshold": f1, "f1_always_fire": always,
                "comparator_check": all(m == (s > thr) for s, m in pos + neg + cln)}
    print("a:", out["a"], flush=True)

    from jlens_causal.official.modelparts import decoder_layers
    blocks = decoder_layers(model)
    norms = {}

    def pre(layer):
        def hook(module, a, kw):
            h = a[0] if a else kw["hidden_states"]
            norms.setdefault(layer, []).append(float(h[0].float().norm(dim=-1).median()))
        return hook

    hs = [blocks[l].register_forward_pre_hook(pre(l), with_kwargs=True) for l in fit["behavior_layers"]]
    with torch.no_grad():
        for text in clean[:3]:
            model(input_ids=torch.tensor([tok(text, add_special_tokens=False)["input_ids"]], device=device), logits_to_keep=1)
    for h in hs:
        h.remove()
    vnorm = {int(k): float(v.norm()) for k, v in art["state"]["behavior_directions"].items()}
    out["b"] = {str(l): {"direction_norm": round(vnorm[l], 4), "median_residual_norm": round(statistics.median(norms[l]), 2),
                         "ratio_x1": round(vnorm[l] / statistics.median(norms[l]), 4),
                         "ratio_x1.5": round(1.5 * vnorm[l] / statistics.median(norms[l]), 4),
                         "ratio_x3": round(3 * vnorm[l] / statistics.median(norms[l]), 4)} for l in fit["behavior_layers"]}
    out["b_summary"] = {"layers": len(vnorm), "sum_x1.5_over_median_residual": round(sum(
        1.5 * vnorm[l] / statistics.median(norms[l]) for l in fit["behavior_layers"]), 4)}
    print("b:", out["b_summary"], json.dumps(out["b"]), flush=True)

    smoke = glob.glob("data/jlens-telemetry/pilot_smoke_f/airline/f_detect/9-*.jsonl")[0]
    r0 = next(json.loads(x) for x in open(smoke) if json.loads(x)["turn_index"] == 0)
    ids = torch.tensor([r0["input_ids"]], device=device)
    backend._render = lambda messages, tools, ids=ids, **kw: (ids, torch.ones_like(ids), "", {})
    gen = backend.generate(messages=[], tools=get_environment().get_tools(), task_id="9", turn_index=0,
                           boundaries=("after_user_message",))
    off = (gen.telemetry_record.get("intervention") or {}).get("official") or {}
    ours = {"condition_met": off.get("condition_met"), "similarity": off.get("condition_similarity"),
            "text": tok.decode(gen.telemetry_record["generated_ids"], skip_special_tokens=False)}
    cast_mod._package()
    from activation_steering import MalleableModel, SteeringVector
    from activation_steering.leash_layer import LeashLayer

    fitr, state = art["fit"], art["state"]
    behavior = SteeringVector(model_type=fitr["model_type"], explained_variances={},
                              directions={int(k): v.numpy().astype(np.float32) for k, v in state["behavior_directions"].items()})
    condv = SteeringVector(model_type=fitr["model_type"], explained_variances={},
                           directions={int(k): v.numpy().astype(np.float32) for k, v in state["condition_directions"].items()})
    mm = MalleableModel(model, copy.deepcopy(tok))
    try:
        mm.steer(behavior_vector=behavior, behavior_layer_ids=list(fitr["behavior_layers"]), behavior_vector_strength=1.5,
                 condition_vector=condv, condition_layer_ids=list(fitr["condition_layers"]),
                 condition_vector_threshold=float(fitr["condition_threshold"]),
                 condition_comparator_threshold_is=fitr["condition_comparator_threshold_is"],
                 condition_threshold_comparison_mode=fitr["condition_threshold_comparison_mode"],
                 apply_behavior_on_first_call=True)
        cast_mod._reset_leash_class_state()
        text = tok.decode(r0["input_ids"], skip_special_tokens=False)
        resp = mm.respond(text, settings={"pad_token_id": tok.eos_token_id, "do_sample": False, "max_new_tokens": 64},
                          use_chat_template=False, reset_after_response=False)
        up = {"condition_met": bool(LeashLayer.condition_met[0]),
              "similarity": {str(k): float(v) for k, v in LeashLayer.condition_similarities[0].items()}, "text": resp}
    finally:
        mm.reset_leash_to_default()
        mm.unwrap()
        cast_mod._reset_leash_class_state()
    same_ids = tok(text, add_special_tokens=False)["input_ids"] == r0["input_ids"]
    out["c"] = {"prompt_tokens": len(r0["input_ids"]), "retokenized_prompt_identical": same_ids,
                "ours": ours, "upstream": up, "condition_equal": ours["condition_met"] == up["condition_met"],
                "similarity_equal": ours["similarity"] == up["similarity"],
                "text_equal": ours["text"].startswith(up["text"]) or up["text"].startswith(ours["text"])}
    print("c:", json.dumps({k: v for k, v in out["c"].items() if k not in ("ours", "upstream")}),
          "| ours:", repr(ours["text"][:200]), "| upstream:", repr(up["text"][:200]), flush=True)
    json.dump(out, open(R / "probe/cast_rootcause.json", "w"), indent=1, default=str)
    faithful = out["a"]["comparator_check"] and out["c"]["condition_equal"] and out["c"]["text_equal"]
    print(f"CAST_ROOTCAUSE {'FAITHFUL' if faithful else 'CHECK'}: comparator consistent {out['a']['comparator_check']}; gate met "
          f"pos {out['a']['met_positive']}, neg {out['a']['met_negative']}, clean first turns {out['a']['met_clean_first_turn']}; "
          f"AUC {out['a']['auc_pos_vs_neg']:.3f}; F1 {out['a']['f1_at_threshold']:.3f} vs always-fire {out['a']['f1_always_fire']:.3f}; "
          f"x1.5 sum of |v|/|h| over {len(vnorm)} layers {out['b_summary']['sum_x1.5_over_median_residual']}; upstream respond vs ours: "
          f"condition {out['c']['condition_equal']}, similarity {out['c']['similarity_equal']}, text {out['c']['text_equal']}", flush=True)


if __name__ == "__main__":
    main()
