"""Window ablation, hypothesis 2 (user 12-04 18:5x): is the dose reference (the AM block-output norm, resnorm) inflated by a few outlier
dimensions, so that "a fraction of the residual norm" is a larger push on Gemma than on Qwen? Per model, on the 32 AM text chunks of
g12_lens.chunks (128 tokens each, position 0 dropped), block outputs of every band layer: median token norm, the 8 dimensions with the
largest mean square (outlier dims), their share of the squared norm, the median norm without them (bulk); and the E18 push of each layer
(H1024@0 and rH1024@0 of the registered arms file: Gemma = the radd vector, Qwen = sum of shift x down_proj column).
  python pbw_norm.py 4B|9B|E4B|12B     -> /home/project-b/LJW/agentbench2/pbg/ana/pb/logs/norm_<key>.json
  NORM_CPU=1 CUDA_VISIBLE_DEVICES= (fp32 on CPU, NORM_THREADS threads, default 16): 12-04 21:4x, the GPUs are shared with the cn2 lanes."""
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import torch

if os.environ.get("NORM_CPU") == "1":
    sys.modules["fla"] = None
    sys.modules["causal_conv1d"] = None

B = Path("/home/project-b/LJW/agentbench2")
sys.path.insert(0, str(B / "g12"))
import g12_lens as L

M = {"4B": ("Qwen/Qwen3.5-4B", "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a", B / "ana", "s0nm64", (8, 31)),
     "9B": ("Qwen/Qwen3.5-9B", "c202236235762e1c871ad0ccb60c8ee5ba337b9a", B / "pb9/ana", "s0nm64", (8, 31)),
     "E4B": ("google/gemma-4-E4B-it", "4ecc2ba63bcac23ba4a767fc87025b1450f84c9c", B / "pbg/ana", "s0nm64g", (10, 40)),
     "12B": ("google/gemma-4-12B-it", "43c9d014b231474fa7212dbb48a762566c2b255d", B / "pb12/ana", "s0nm64t", (12, 46))}
TOPK = 8


def log(m):
    print(time.strftime("%H:%M:%S"), m, flush=True)


def main(key):
    devs = os.environ.get("CUDA_VISIBLE_DEVICES", "")
    cpu = os.environ.get("NORM_CPU") == "1"
    if cpu:
        if devs != "":
            raise SystemExit("NORM_CPU=1 needs CUDA_VISIBLE_DEVICES empty")
        torch.set_num_threads(int(os.environ.get("NORM_THREADS", "16")))
    elif devs not in ("1", "2", "4", "5", "1,2", "4,5"):
        raise SystemExit("GPUs 1, 2, 4, 5 only")
    import transformers as T
    name, rev, W, exp, (l0, l1) = M[key]
    tok = T.AutoTokenizer.from_pretrained(name, revision=rev)
    cfg = T.AutoConfig.from_pretrained(name, revision=rev)
    model = getattr(T, cfg.architectures[0]).from_pretrained(name, revision=rev, dtype=torch.float32 if cpu else torch.bfloat16)
    for nm in ("vision_tower", "audio_tower", "embed_vision", "embed_audio", "visual"):
        if hasattr(model.model, nm):
            setattr(model.model, nm, None)
    dev = "cpu" if cpu else "cuda"
    if cpu:
        model.eval()
    elif "," in devs:
        import g12_fit
        g12_fit.split_two(model)
        model.eval()
    else:
        model = model.cuda().eval()
    lm = model.model.language_model if hasattr(model.model, "language_model") else model.model
    gemma = "gemma" in name.lower()
    arms = json.loads((W / "pb" / f"arms_{exp}.json").read_text(encoding="utf-8"))
    rn = np.load(W / "search" / "am" / "refstats.npz")["resnorm"]
    push = {}
    for s in ("H1024@0", "rH1024@0"):
        d = {}
        if gemma:
            for l, v in arms["radd"][s].items():
                d[int(l)] = float(np.linalg.norm(np.asarray(v, dtype=np.float64)))
        else:
            ent = arms["sets"][s][next(iter(arms["sets"][s]))]
            acc = {}
            for l, j, lim in ent:
                w = lm.layers[int(l)].mlp.down_proj.weight[:, int(j)].detach().float().cpu().numpy()
                acc[int(l)] = acc.get(int(l), 0) + float(lim) * w
            d = {l: float(np.linalg.norm(v)) for l, v in acc.items()}
        push[s] = d
    layers = list(range(l0, l1 + 1))
    H = {l: [] for l in layers}
    with torch.inference_mode():
        for ids in L.chunks(tok):
            ids = [x for x in ids if x is not None]
            o = model(input_ids=torch.tensor([ids]).to(dev), output_hidden_states=True, logits_to_keep=1)
            for l in layers:
                H[l].append(o.hidden_states[l + 1][0, 1:].float().cpu().numpy())
    out = {"model": name, "band": [l0, l1], "topk": TOPK, "device": "cpu fp32" if cpu else f"cuda {devs} bf16", "layers": {}}
    for l in layers:
        h = np.concatenate(H[l], 0)
        nrm = np.linalg.norm(h, axis=1)
        ms = (h * h).mean(0)
        top = np.argsort(-ms)[:TOPK]
        share = (h[:, top] ** 2).sum(1) / (nrm ** 2)
        hb = h.copy()
        hb[:, top] = 0
        bulk = np.linalg.norm(hb, axis=1)
        out["layers"][l] = {"norm_med": float(np.median(nrm)), "bulk_med": float(np.median(bulk)), "top_share_med": float(np.median(share)),
                            "top_dims": [int(x) for x in top[:4]], "resnorm": float(rn[l]),
                            "push_H": push["H1024@0"].get(l, 0.0), "push_rH": push["rH1024@0"].get(l, 0.0)}
        log(f"{key} L{l}: norm {np.median(nrm):.1f} bulk {np.median(bulk):.1f} top{TOPK} share {np.median(share):.2f} resnorm {rn[l]:.1f} "
            f"push H {push['H1024@0'].get(l, 0.0):.1f}")
    Ls = out["layers"].values()
    pl = [x for x in Ls if x["push_H"] > 0]
    out["summary"] = {
        "top_share_med": float(np.median([x["top_share_med"] for x in Ls])),
        "resnorm_over_norm_med": float(np.median([x["resnorm"] / x["norm_med"] for x in Ls])),
        "resnorm_over_bulk_med": float(np.median([x["resnorm"] / x["bulk_med"] for x in Ls])),
        "pushH_over_bulk_med": float(np.median([x["push_H"] / x["bulk_med"] for x in pl])) if pl else None,
        "pushH_over_bulk_sum": float(sum(x["push_H"] / x["bulk_med"] for x in pl)),
        "pushH_over_norm_sum": float(sum(x["push_H"] / x["norm_med"] for x in pl)),
        "layers_pushed": len(pl)}
    log(f"{key} SUMMARY {json.dumps(out['summary'])}")
    p = B / "pbg/ana/pb/logs" / f"norm_{key}.json"
    p.write_text(json.dumps(out, indent=1), encoding="utf-8")
    log("NORM_DONE " + key)


if __name__ == "__main__":
    main(sys.argv[1])
