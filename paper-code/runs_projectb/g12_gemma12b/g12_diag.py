import sys
import time

import torch
import torch.nn.functional as F
import transformers as T

sys.path.insert(0, "/home/project-b/LJW/agentbench2/g12")
import g12_lens as L

kind = sys.argv[1]
name, rev = L.MODELS[kind]
tok = T.AutoTokenizer.from_pretrained(name, revision=rev)
cfg = T.AutoConfig.from_pretrained(name, revision=rev)
model = getattr(T, cfg.architectures[0]).from_pretrained(name, revision=rev, dtype=torch.bfloat16)
for nm in ("vision_tower", "audio_tower", "embed_vision", "embed_audio"):
    if hasattr(model.model, nm):
        setattr(model.model, nm, None)
model = model.cuda().eval()
lm = model.model.language_model
print(type(model).__name__, type(lm).__name__, "layers", len(lm.layers), "norm", type(lm.norm).__name__,
      "norm w mean", float(lm.norm.weight.float().mean()), flush=True)
blk = lm.layers[0]
print("block children", [n for n, _ in blk.named_children()], "buffers", [(n, tuple(b.shape)) for n, b in blk.named_buffers()][:6], flush=True)
data = L.chunks(tok, n=8)
print("chunk 0 text:", repr(tok.decode(data[0][:60])), flush=True)
cap = cfg.get_text_config().final_logit_softcapping
caught = {}
hk = [b.register_forward_hook(lambda m, a, o, i=i: caught.__setitem__(i, (o if torch.is_tensor(o) else o[0]).detach())) for i, b in enumerate(lm.layers)]
with torch.inference_mode():
    acc = n = 0
    for ids in data:
        out = model(input_ids=torch.tensor([ids]).cuda(), output_hidden_states=True)
        hs = out.hidden_states
        fin = out.logits[0, :-1].float()
        tgt = torch.tensor(ids[1:]).cuda()
        acc += int((fin.argmax(-1) == tgt).sum()); n += len(ids) - 1
    print(f"next-token accuracy of the model on the chunks: {acc / n:.1%} over {n} tokens", flush=True)
    print("hidden_states entries", len(hs), "shape", tuple(hs[0].shape), flush=True)
    z = model.lm_head(lm.norm(hs[-1])).float()
    z = cap * torch.tanh(z / cap)
    print("max |lm_head(norm(hs[-1])) - logits|", float((z - out.logits.float()).abs().max()), flush=True)
    z2 = model.lm_head(hs[-1]).float()
    z2 = cap * torch.tanh(z2 / cap)
    print("max |lm_head(hs[-1]) - logits| (hs[-1] already normed?)", float((z2 - out.logits.float()).abs().max()), flush=True)
    NL = len(lm.layers)
    for i in (0, NL // 2, NL - 2, NL - 1):
        d = float((caught[i][0].float() - hs[i + 1][0].float()).abs().max())
        print(f"layer {i}: max |hook output - hidden_states[{i + 1}]| = {d:.4g}, rms hook {float(caught[i][0].float().pow(2).mean().sqrt()):.3g}, "
              f"rms hs {float(hs[i + 1][0].float().pow(2).mean().sqrt()):.3g}", flush=True)
    fin = out.logits[0, 1:].float()
    lp_f = F.log_softmax(fin, -1)
    for i in (NL - 3, NL - 2, NL - 1):
        h = caught[i][0, 1:]
        zz = model.lm_head(lm.norm(h)).float()
        zz = cap * torch.tanh(zz / cap)
        lp = F.log_softmax(zz, -1)
        kl = float((lp_f.exp() * (lp_f - lp)).sum(-1).mean())
        print(f"logit lens on hook output of layer {i}: KL {kl:.2f}, top1 {float((zz.argmax(-1) == fin.argmax(-1)).float().mean()):.1%}", flush=True)
for h in hk:
    h.remove()
