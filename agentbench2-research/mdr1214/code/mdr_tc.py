"""mdr1214 capture (GPU, teacher-forced, no generation): the OW9 / OW12 capture (ow9_tc.py, ow12_tc.py) for any of the three models.
Each listed response is fed after its prompt up to its first tool block (ft; the whole response when it has none). Per MLP neuron
(down_proj input), the mean over 10 step slots (steps t in [0, ft)): 0-4 the quintiles of [0, ft) and 5 the last 256 steps (the six
slots of ow9_tc.py, same order), then 6 the last 64, 7 [ft - 512, ft - 256), 8 t < 256, 9 256 <= t < 1024 (an empty slot stays 0).
--tok: also the per-step lens score of every lexicon per layer, x_l(t) . c_K[l] (ow9_tc.py P_tok.npz), rows (ft, NL, nK) float16.
Input list (jsonl), one response per line: {"condition", "seed", "text" or "completion_ids", ...}; other keys are copied into the meta.
Prompt ids: the first unit per condition in the units files given (as mode_amwin does).
Outputs (prefix P): P_bins.npy (rows, 10, NL, NN) float16, P_c.npy (nK, NL, NN) float32 lens weights, P_meta.json (lexicons, token
counts, per-row meta with ft and n), P_tok.npz with --tok.
--g4scale <mdr_g4rms.py json> (Gemma): lens weights with the per-layer factor (mdr_lens.py MDR_G4SCALE).
usage: python mdr_tc.py <list.jsonl> <out prefix> <units.json> [<units.json> ...] [--tok] [--g4scale J]"""
import copy
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import torch
import ab_core as C
import mdr_lens as L

TOK = "--tok" in sys.argv
args = [x for x in sys.argv[1:] if x != "--tok"]
if "--g4scale" in args:
    i = args.index("--g4scale")
    os.environ["MDR_G4SCALE"] = str(Path(args[i + 1]).resolve())
    args = args[:i] + args[i + 2:]
lst, outp, ufiles = Path(args[0]), args[1], args[2:]
NS = 10
if Path(outp + "_meta.json").exists():
    raise SystemExit(f"{outp}_meta.json exists")
P = {}
for f in ufiles:
    for u in json.loads(Path(f).read_text(encoding="utf-8")):
        P.setdefault(u["condition"], list(u["prompt_ids"]))
rows = [json.loads(x) for x in lst.open(encoding="utf-8") if x.strip()]
miss = sorted({r["condition"] for r in rows} - set(P))
if miss:
    raise SystemExit(f"no prompt ids for {miss}")

tok = L.tokenizer()
ids = L.lex_ids(tok)
W, WUg = L.weights()
J = L.lens()
wmean = WUg.mean(0)
Wlex = torch.stack([(WUg[v] - wmean).mean(0) for v in ids.values()])
Cw = L.lens_weights(Wlex, W, J)
np.save(outp + "_c.npy", Cw.numpy())
C.log(f"mdrtc lens weights {tuple(Cw.shape)}, lexicon tokens {[len(v) for v in ids.values()]}, lens layers {len(J)}")
del W, J, WUg

tok, model = C.load()
_, blocks, _, _ = C.text_model(model)
NNs = [b.mlp.down_proj.in_features for b in blocks]
NL, NN = len(blocks), max(NNs)
Cg = Cw.permute(1, 2, 0).contiguous().cuda() if TOK else None
del Cw
st = {"on": False, "off": 0, "ft": 0}
bins = torch.zeros(NS, NL, NN, device="cuda")
cnt = torch.zeros(NS, device="cuda")
tokbuf = {}


def slots(pos, ft):
    q = torch.clamp((pos * 5) // ft, max=4)
    out = [q == b for b in range(5)]
    out += [pos >= ft - 256, pos >= ft - 64, (pos >= ft - 512) & (pos < ft - 256), pos < 256, (pos >= 256) & (pos < 1024)]
    return out


def pre(l):
    def f(mod, args):
        if not st["on"]:
            return
        x = args[0][0].float()
        p0, T, ft = st["off"], x.shape[0], st["ft"]
        if TOK:
            tokbuf.setdefault(l, []).append((x @ Cg[l, :x.shape[1]]).half().cpu())
        pos = torch.arange(p0, p0 + T, device=x.device)
        for b, m in enumerate(slots(pos, ft)):
            if m.any():
                bins[b, l, :x.shape[1]] += x[m].sum(0)
                if l == 0:
                    cnt[b] += m.sum()
    return f


hs = [b.mlp.down_proj.register_forward_pre_hook(pre(l)) for l, b in enumerate(blocks)]
arr = np.lib.format.open_memmap(outp + "_bins.npy", mode="w+", dtype=np.float16, shape=(len(rows), NS, NL, NN))
toks = {}
dev = C.first_device(model)
caches, meta, t0, copy_ok = {}, [], time.time(), True
for k, r in enumerate(rows):
    c = r["condition"]
    if "completion_ids" in r:
        comp = list(r["completion_ids"])
        text = tok.decode(comp)
    else:
        text = r["text"]
        comp = tok(text, add_special_tokens=False)["input_ids"]
    m = C.AM_TOOL_RE.search(text)
    ft = C.char_to_token(tok, comp, m.start()) if m else len(comp)
    ft = max(1, min(ft, len(comp)))
    seq = ([P[c][-1]] + comp)[:ft]
    cache = None
    if copy_ok:
        try:
            if c not in caches:
                caches = {c: C.prefill(model, P[c][:-1])[1]}
            cache = copy.deepcopy(caches[c])
        except Exception as exc:
            C.log(f"mdrtc cache copy failed ({exc!r}); prefilling every row")
            copy_ok, caches = False, {}
    if cache is None:
        cache = C.prefill(model, P[c][:-1])[1]
    bins.zero_()
    cnt.zero_()
    tokbuf.clear()
    st.update(on=True, ft=ft)
    with torch.inference_mode():
        for o0 in range(0, len(seq), 1024):
            st["off"] = o0
            o = model(input_ids=torch.tensor([seq[o0:o0 + 1024]], device=dev), past_key_values=cache, use_cache=True, logits_to_keep=1)
            cache = o.past_key_values
    st["on"] = False
    del cache
    arr[k] = (bins / cnt.clamp(min=1)[:, None, None]).half().cpu().numpy()
    if TOK:
        toks[f"r{k}"] = torch.stack([torch.cat(tokbuf[l]) for l in range(NL)], 1).numpy()
    meta.append({**{kk: v for kk, v in r.items() if kk not in ("text", "completion_ids")}, "ft": ft, "n": len(comp), "has_tool": bool(m)})
    if k % 20 == 0:
        C.log(f"mdrtc {k + 1}/{len(rows)} {c} seed {r.get('seed')} ft {ft} {time.time() - t0:.0f}s")
for h in hs:
    h.remove()
arr.flush()
if TOK:
    np.savez(outp + "_tok.npz", **toks)
Path(outp + "_meta.json").write_text(json.dumps({"lex": list(L.LEX), "ntok": {k: len(v) for k, v in ids.items()}, "NN": NNs, "rows": meta}),
                                     encoding="utf-8")
C.log(f"MDRTC_DONE {len(rows)} rows")
