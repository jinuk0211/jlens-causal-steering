"""UNI P2 readout dictionary on CPU (registered 2026-12-19 2x KST, PROTOCOL "P2-AD"): the recipe of ab_ne.mode_dict / pbg_dict.py unchanged.
Readout of neuron j of layer l = (W_U * g) @ J_l @ w_j (identity for layers without a Jacobian), g = final norm weight (1 + g when
mean |g| <= 0.5, as ab_core.Lens); Gemma: w_j = gamma_post_ffn * W_down[:, j] and W_U = the tied embedding. Scores centred over the
vocabulary; top 10 of +w (pos) and -w (neg). Lens files: neuronpedia/jacobian-lens (q9: qwen3.5-9b-pt Base lens = "jbase", the lens of
the Q9 tags TSV; g4: gemma-4-e4b, the lens of pbg_dict.py). Writes OUT (npz: pos_i, neg_i, pos_s, neg_s, wnorm, jlayers); never overwrites.
q4 (added 12-20 02:5x KST): Qwen3.5-4B_jacobian_lens_n1000.pt, the ab_core.LENS_FILE default of the paper Q4 dictionary.
Usage: python in_dict.py q4|q9|g4 OUT.npz [THREADS]"""
import json, os, sys, time
from pathlib import Path
import numpy as np
import torch
from huggingface_hub import hf_hub_download
from safetensors import safe_open

m, out = sys.argv[1], Path(sys.argv[2])
if out.exists():
    raise SystemExit(f"{out} exists (never overwritten)")
torch.set_num_threads(int(sys.argv[3]) if len(sys.argv) > 3 else 16)
CFG = {"q9": ("Qwen/Qwen3.5-9B", "c202236235762e1c871ad0ccb60c8ee5ba337b9a", 32, 12288,
              "qwen3.5-9b-pt/jlens/Salesforce-wikitext/Qwen3.5-9B-Base_jacobian_lens.pt"),
       "q4": ("Qwen/Qwen3.5-4B", "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a", 32, 9216,
              "qwen3.5-4b/jlens/Salesforce-wikitext/Qwen3.5-4B_jacobian_lens_n1000.pt"),
       "g4": ("google/gemma-4-E4B-it", "4ecc2ba63bcac23ba4a767fc87025b1450f84c9c", 42, 10240,
              "gemma-4-e4b/jlens/Salesforce-wikitext/gemma-4-E4B_jacobian_lens.pt")}[m]
MODEL, REV, NL, NN, LF = CFG
gem, K = m.startswith("g"), 10
log = lambda s: print(time.strftime("%H:%M:%S"), s, flush=True)
lp = hf_hub_download("neuronpedia/jacobian-lens", LF)
ck = torch.load(lp, map_location="cpu", weights_only=True)
J = {int(l): j.float() for l, j in ck["J"].items()}
log(f"lens {LF}: layers {min(J)}..{max(J)} ({len(J)}), keys {sorted(k for k in ck if k != 'J')}")
try:
    idx = hf_hub_download(MODEL, "model.safetensors.index.json", revision=REV); wmap = json.load(open(idx))["weight_map"]
except Exception:
    idx = hf_hub_download(MODEL, "model.safetensors", revision=REV); wmap = None
snap = Path(idx).parent


def get(k):
    with safe_open(str(snap / (wmap[k] if wmap else "model.safetensors")), "pt") as st:
        return st.get_tensor(k).float()


keys = set(wmap) if wmap else set(safe_open(str(snap / "model.safetensors"), "pt").keys())
head_k = "lm_head.weight" if "lm_head.weight" in keys else "model.language_model.embed_tokens.weight"
g = get("model.language_model.norm.weight")
gw = g if float(g.abs().mean()) > 0.5 else 1 + g
WUg = get(head_k) * gw[None, :]
V = WUg.shape[0]
log(f"head {head_k} {tuple(WUg.shape)}, final norm mean |g| {float(g.abs().mean()):.3f} -> {'g' if float(g.abs().mean()) > 0.5 else '1+g'}")
pos_i = np.zeros((NL, NN, K), np.int32); neg_i = np.zeros((NL, NN, K), np.int32)
pos_s = np.zeros((NL, NN, K), np.float16); neg_s = np.zeros((NL, NN, K), np.float16)
wnorm = np.zeros((NL, NN), np.float32)
t0 = time.time()
with torch.inference_mode():
    for l in range(NL):
        W = get(f"model.language_model.layers.{l}.mlp.down_proj.weight")
        if gem:
            W = W * get(f"model.language_model.layers.{l}.post_feedforward_layernorm.weight")[:, None]
        wnorm[l] = W.norm(dim=0).numpy()
        M = WUg @ J[l] if l in J else WUg
        for s in range(0, NN, 1024):
            sc = M @ W[:, s:s + 1024]
            sc = sc - sc.mean(0, keepdim=True)
            tp, tn = torch.topk(sc, K, dim=0), torch.topk(-sc, K, dim=0)
            pos_i[l, s:s + 1024], pos_s[l, s:s + 1024] = tp.indices.T.numpy(), tp.values.T.numpy()
            neg_i[l, s:s + 1024], neg_s[l, s:s + 1024] = tn.indices.T.numpy(), tn.values.T.numpy()
            del sc, tp, tn
        del M, W
        log(f"dict layer {l} ({'J' if l in J else 'identity'}) {time.time() - t0:.0f}s, vocab {V}")
tmp = out.with_name(out.stem + "_tmp.npz")
np.savez(tmp, pos_i=pos_i, neg_i=neg_i, pos_s=pos_s, neg_s=neg_s, wnorm=wnorm, jlayers=np.array(sorted(J)), lens=LF, model=MODEL, rev=REV)
os.replace(tmp, out)
log(f"DICT_DONE {out}")
