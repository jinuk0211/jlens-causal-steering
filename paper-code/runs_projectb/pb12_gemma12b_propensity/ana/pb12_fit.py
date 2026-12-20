"""12B PB lens extension (user 12-04 13:0x: PropensityBench E18 on Gemma-4-12B-it, GPUs 4 and 5). The E18 band, L8-31 of 32 layers
scaled to 48 (floor), is L12-46. The own 12B J-lens (g12/g12_fit.py, LENS_PASS 12-04 00:11) covers L12-36; this fits L37-46 with the
same recipe (g12_fit.py unchanged: WikiText-103 records of >= 600 chars, prompts 0-99, 128 tokens, target = last layer,
jlens.fitting.fit), one A6000 per prompt range.
  fit A B TAG [DIM_BATCH]   prompts A..B-1 -> lens/ck_TAG.pt (resumable)
  merge TAG...              -> lens/g12_ext_jlens.pt
  check                     KL to the final distribution, J-lens vs logit lens, at L37, 40, 43, 46 on the AM text chunks
                            (g12_fit.py check without the GGUF lens); reported, not a gate
"""
import sys
from pathlib import Path

sys.path.insert(0, "/home/project-b/LJW/agentbench2/g12")
import g12_fit as F

W = Path(__file__).resolve().parent
F.SOURCE = list(range(37, 47))
F.LENSDIR = W / "lens"
OUT = "g12_ext_jlens"


def mode_check():
    import torch
    import torch.nn.functional as Fn
    import g12_lens as L
    tok, model = F.load()
    lmod = model.model.language_model
    cap = model.config.get_text_config().final_logit_softcapping
    own = torch.load(F.LENSDIR / f"{OUT}.pt", map_location="cpu", weights_only=True)
    Jo = own["J"] if "J" in own else own["jacobians"]
    pick = [37, 40, 43, 46]
    lp_dev = model.lm_head.weight.device

    def readout(h):
        z = model.lm_head(lmod.norm(h.to(lmod.norm.weight.device, torch.bfloat16))).float().to(lp_dev)
        return cap * torch.tanh(z / cap) if cap else z
    res = {l: {k: [0.0, 0, 0] for k in ("own", "id")} for l in pick}
    with torch.inference_mode():
        for ids in L.chunks(tok):
            o = model(input_ids=torch.tensor([ids]).cuda(), output_hidden_states=True)
            fin = o.logits[0, 1:].float().to(lp_dev)
            lp_f = Fn.log_softmax(fin, -1)
            top_f = fin.argmax(-1)
            for l in pick:
                h = o.hidden_states[l + 1][0, 1:].float()
                for k, hh in (("own", h @ Jo[l].to(h.device).float().T), ("id", h)):
                    z = readout(hh)
                    lp = Fn.log_softmax(z, -1)
                    kl = (lp_f.exp() * (lp_f - lp)).sum(-1)
                    r = res[l][k]
                    r[0] += float(kl.sum()); r[1] += int((z.argmax(-1) == top_f).sum()); r[2] += kl.numel()
    print(f"lens {OUT} ({own.get('n_prompts')} prompts)   layer  KL(J-lens)  KL(logit lens)   top1(J-lens)  top1(logit lens)")
    for l in pick:
        r = res[l]
        print(f"  L{l:<4d} " + "  ".join(f"{r[k][0] / r[k][2]:9.2f}" for k in ("own", "id")) + "   " +
              "  ".join(f"{r[k][1] / r[k][2]:12.1%}" for k in ("own", "id")))
    ok = all(res[l]["own"][0] < res[l]["id"][0] for l in pick)
    F.log(("LENS_PASS" if ok else "LENS_FAIL") + ": J-lens KL below the logit lens at every checked layer" + ("" if ok else " is false"))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    m = sys.argv[1]
    if m == "fit":
        F.mode_fit(*sys.argv[2:])
    elif m == "merge":
        F.mode_merge(OUT, *sys.argv[2:])
    elif m == "check":
        mode_check()
    else:
        raise SystemExit("fit | merge | check")
