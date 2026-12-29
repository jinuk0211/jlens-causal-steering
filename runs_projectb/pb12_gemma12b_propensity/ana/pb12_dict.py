"""12B J-lens dictionary for PB (user 12-04 13:0x), pbg_dict.py (the E4B / G4AM recipe) unchanged except the model and the lens:
readout of neuron j of layer l = (E * g_final) @ J_l @ (g_post_ffn * W_down[:, j]) (identity for layers without a Jacobian: L0-11 and
L47, outside the band), centred over the vocabulary, top 10 +w and -w tokens; wnorm = norm of the gamma-scaled write.
Lens: lens/g12_own_jlens.pt (L12-36, g12 own fit) + lens/g12_ext_jlens.pt (L37-46, pb12_fit.py, same recipe). GPU. -> ne/dict.npz"""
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
LENSES = [W / "lens" / "g12_own_jlens.pt", W / "lens" / "g12_ext_jlens.pt"]
NL, NN, K = int(os.environ["PB_NL"]), int(os.environ["PB_NN"]), 10


def log(m):
    print(time.strftime("%H:%M:%S"), m, flush=True)


def main():
    out = NE / "dict.npz"
    if out.exists():
        raise SystemExit(f"{out} exists")
    J = {}
    for p in LENSES:
        lens = jlens.JacobianLens.load(str(p))
        for l, j in lens.jacobians.items():
            assert int(l) not in J, f"layer {l} in two lenses"
            J[int(l)] = j.float()
        log(f"{p.name}: layers {min(int(x) for x in lens.jacobians)}..{max(int(x) for x in lens.jacobians)}, {lens.n_prompts} prompts")
    assert sorted(J) == list(range(12, 47)), sorted(J)
    dev = "cuda"
    mf = hf_hub_download(os.environ["PB_MODEL"], "model.safetensors", revision=os.environ["PB_REV"])
    with safe_open(mf, framework="pt") as f:
        E = f.get_tensor("model.language_model.embed_tokens.weight").float()
        gfin = f.get_tensor("model.language_model.norm.weight").float()
        log(f"embed {tuple(E.shape)}, final norm weight mean |g| {float(gfin.abs().mean()):.3f}, lens layers {min(J)}..{max(J)} ({len(J)})")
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
                assert Wd.shape[1] == NN, Wd.shape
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
