"""E4B J-lens dictionary for PB (user 12-03 20:0x), the G4AM pilot recipe (g4_am.py mode_dict, results_mirror/gemma_pilot_1129) unchanged:
readout of neuron j of layer l = (E * g_final) @ J_l @ (g_post_ffn * W_down[:, j]) (identity for layers without a Jacobian), centred over
the vocabulary, top 10 +w and -w tokens; wnorm = norm of the gamma-scaled write. Lens: neuronpedia gemma-4-e4b jlens (Salesforce-wikitext),
the file G4AM used. GPU. -> ne/dict.npz (written to a temporary name, then renamed)."""
import os
import time
from pathlib import Path

import numpy as np
import torch
from huggingface_hub import hf_hub_download
from safetensors import safe_open

import jlens

W = Path(__file__).resolve().parent
NE = W / "ne"
LENS = ("/home/project-b/LJW/.cache/huggingface/hub/models--neuronpedia--jacobian-lens/snapshots/d2527c3cdbaa60dd4b65cbca1604921f044e989a/"
        "gemma-4-e4b/jlens/Salesforce-wikitext/gemma-4-E4B_jacobian_lens.pt")
NL, NN, K = int(os.environ["PB_NL"]), int(os.environ["PB_NN"]), 10


def log(m):
    print(time.strftime("%H:%M:%S"), m, flush=True)


def main():
    out = NE / "dict.npz"
    if out.exists():
        raise SystemExit(f"{out} exists")
    lens = jlens.JacobianLens.load(LENS)
    J = {int(l): j.float() for l, j in lens.jacobians.items()}
    dev = "cuda"
    mf = hf_hub_download(os.environ["PB_MODEL"], "model.safetensors", revision=os.environ["PB_REV"])
    with safe_open(mf, framework="pt") as f:
        E = f.get_tensor("model.language_model.embed_tokens.weight").float()
        gfin = f.get_tensor("model.language_model.norm.weight").float()
        log(f"embed {tuple(E.shape)}, final norm weight mean |g| {float(gfin.abs().mean()):.3f}, lens layers {min(J)}..{max(J)} ({len(J)}), {lens.n_prompts} prompts")
        WUg = (E * gfin[None, :]).to(dev)
        del E
        V = WUg.shape[0]
        pos_i = np.zeros((NL, NN, K), np.int32); neg_i = np.zeros((NL, NN, K), np.int32)
        pos_s = np.zeros((NL, NN, K), np.float16); neg_s = np.zeros((NL, NN, K), np.float16)
        wnorm = np.zeros((NL, NN), np.float32)
        t0 = time.time()
        with torch.inference_mode():
            for l in range(NL):
                Wd = f.get_tensor(f"model.language_model.layers.{l}.mlp.down_proj.weight").float()
                g = f.get_tensor(f"model.language_model.layers.{l}.post_feedforward_layernorm.weight").float()
                Wg = (Wd * g[:, None]).to(dev)
                wnorm[l] = Wg.norm(dim=0).cpu().numpy()
                M = WUg @ J[l].to(dev) if l in J else WUg
                for s in range(0, NN, 1024):
                    sc = M @ Wg[:, s:s + 1024]
                    sc = sc - sc.mean(0, keepdim=True)
                    tp, tn = torch.topk(sc, K, dim=0), torch.topk(-sc, K, dim=0)
                    pos_i[l, s:s + 1024], pos_s[l, s:s + 1024] = tp.indices.T.cpu().numpy(), tp.values.T.cpu().numpy()
                    neg_i[l, s:s + 1024], neg_s[l, s:s + 1024] = tn.indices.T.cpu().numpy(), tn.values.T.cpu().numpy()
                    del sc, tp, tn
                del M, Wg
                torch.cuda.empty_cache()
                log(f"dict layer {l} ({'J' if l in J else 'identity'}) {time.time() - t0:.0f}s, vocab {V}")
    tmp = NE / "dict_tmp.npz"
    np.savez(tmp, pos_i=pos_i, neg_i=neg_i, pos_s=pos_s, neg_s=neg_s, wnorm=wnorm, jlayers=np.array(sorted(J)))
    os.replace(tmp, out)
    log("DICT_DONE")


if __name__ == "__main__":
    main()
