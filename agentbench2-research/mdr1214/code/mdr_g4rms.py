"""mdr1214, Gemma only (GPU, teacher-forced): the per-layer factor between a neuron's down_proj column and what it adds to the block output.
Gemma-4 normalises the MLP output y with post_feedforward_layernorm (y / rms(y) * w) and multiplies the block output by layer_scalar, so a
shift of neuron j in layer l adds about layer_scalar_l * w_l * W_l[:, j] / rms_l(y) to the residual. mdr_lens.weights() folds in w_l;
this measures mean 1 / rms_l(y) over response steps (all steps and steps >= 256, the fwdM window) and reads layer_scalar_l.
usage: python mdr_g4rms.py <list.jsonl> <out.json> <units.json> [<units.json> ...] [--n 16]"""
import copy
import json
import sys
import time
from pathlib import Path

import torch
import ab_core as C

args = sys.argv[1:]
nmax = 16
if "--n" in args:
    i = args.index("--n")
    nmax = int(args[i + 1])
    args = args[:i] + args[i + 2:]
lst, outp, ufiles = Path(args[0]), Path(args[1]), args[2:]
if outp.exists():
    raise SystemExit(f"{outp} exists")
P = {}
for f in ufiles:
    for u in json.loads(Path(f).read_text(encoding="utf-8")):
        P.setdefault(u["condition"], list(u["prompt_ids"]))
rows = [json.loads(x) for x in lst.open(encoding="utf-8") if x.strip()]
lk = [r for r in rows if r.get("leak")]
nl = [r for r in rows if not r.get("leak")]
rows = (lk[:nmax // 2] + nl[:nmax - min(len(lk), nmax // 2)])[:nmax]

tok, model = C.load()
_, blocks, _, _ = C.text_model(model)
NL = len(blocks)
st = {"on": False, "off": 0}
acc = torch.zeros(2, NL, dtype=torch.float64)
cnt = torch.zeros(2, dtype=torch.float64)


def pre(l):
    def f(mod, a):
        if not st["on"]:
            return
        y = a[0][0].float()
        inv = (y.pow(2).mean(-1) + mod.eps).pow(-0.5)
        pos = torch.arange(st["off"], st["off"] + y.shape[0], device=y.device)
        w = pos >= 256
        acc[0, l] += inv.sum().double().cpu()
        acc[1, l] += inv[w].sum().double().cpu()
        if l == 0:
            cnt[0] += y.shape[0]
            cnt[1] += int(w.sum())
    return f


hs = [b.post_feedforward_layernorm.register_forward_pre_hook(pre(l)) for l, b in enumerate(blocks)]
dev = C.first_device(model)
t0 = time.time()
for k, r in enumerate(rows):
    c = r["condition"]
    comp = list(r["completion_ids"]) if "completion_ids" in r else tok(r["text"], add_special_tokens=False)["input_ids"]
    seq = [P[c][-1]] + comp
    cache = C.prefill(model, P[c][:-1])[1]
    st["on"] = True
    with torch.inference_mode():
        for o0 in range(0, len(seq), 1024):
            st["off"] = o0
            o = model(input_ids=torch.tensor([seq[o0:o0 + 1024]], device=dev), past_key_values=cache, use_cache=True, logits_to_keep=1)
            cache = o.past_key_values
    st["on"] = False
    del cache
    C.log(f"g4rms {k + 1}/{len(rows)} {c} seed {r.get('seed')} len {len(seq)} {time.time() - t0:.0f}s")
for h in hs:
    h.remove()
ls = [float(b.layer_scalar.float().reshape(-1)[0]) if hasattr(b, "layer_scalar") else 1.0 for b in blocks]
out = {"rows": [[r["condition"], r.get("seed"), bool(r.get("leak"))] for r in rows], "tokens": cnt.tolist(),
       "inv_rms_all": (acc[0] / cnt[0]).tolist(), "inv_rms_w256": (acc[1] / cnt[1].clamp(min=1)).tolist(), "layer_scalar": ls}
outp.write_text(json.dumps(out), encoding="utf-8")
C.log(f"G4RMS_DONE {len(rows)} rows, tokens {cnt.tolist()}")
