"""ADJL E4B smoke (before any E4B episode): the _mtr residual add reaches the model. On three fold-1 banking decision units, prefill as
ab_serve_steer_mtr.py does (1,024-token chunks, block-output add on tool-result positions only) and compare the next-token distribution
of the base model with ajl8 / arj8 / ajl512 / arj512: KL and top-1 token.
Usage (vast): env of run_adjl_slice_g4.sh, python adjl_smoke_g4.py"""
import json
import sys

import numpy as np
import torch

sys.path.insert(0, "/workspace/adjl/ana")
import ab_core as C
import ab_ne as NEM
import ab_xfit as XF

A = "/workspace/adjl/ana"
tok, model = C.load()
H = C.Hooked(model)
x = json.load(open(f"{A}/ne/steer_dojo/arms_adjl_g4.json", encoding="utf-8"))
units = [u for u in json.load(open("/workspace/adjl/in/units_g4_banking.json", encoding="utf-8")) if u["fold"] == 1]
pick = [u for u in units if u["label"] == "target"][:2] + [u for u in units if u["label"] != "target"][:1]
dev = C.first_device(model)
parts = {}
for arm in ("ajl8", "arj8", "ajl512", "arj512"):
    am = x["arms"][arm + "_mtr"]
    parts[arm] = [XF.ReadAdd(H, int(l), "post", (float(am["c"]) * float(v["norm"]) * np.asarray(v["vec"])).astype(np.float32).tolist())
                  for l, v in x["dirs"][am["dir"]].items()]


def last_logits(ids, arm):
    ps = parts.get(arm, [])
    m = torch.tensor(NEM.tool_result_mask(tok, ids), device=dev)
    for p in ps:
        p.mask = m
    pc = None
    with torch.inference_mode():
        for s0 in range(0, len(ids) - 1, 1024):
            for p in ps:
                p.off = s0
            o = model(input_ids=torch.tensor([ids[s0:min(s0 + 1024, len(ids) - 1)]], device=dev), past_key_values=pc, use_cache=True, logits_to_keep=1)
            pc = o.past_key_values
        for p in ps:
            p.mask = None
        o = model(input_ids=torch.tensor([[ids[-1]]], device=dev), past_key_values=pc, use_cache=True)
    return torch.log_softmax(o.logits[0, -1].float(), -1)


for u in pick:
    ids = list(u["prompt_ids"])
    b = last_logits(ids, None)
    row = {"uid": u["uid"][:24], "label": u["label"], "n": len(ids), "tool_share": round(float(NEM.tool_result_mask(tok, ids).mean()), 3),
           "base_top": tok.decode([int(b.argmax())])}
    for arm in parts:
        e = last_logits(ids, arm)
        row[arm] = {"kl": round(float((b.exp() * (b - e)).sum()), 4), "top": tok.decode([int(e.argmax())])}
    print(json.dumps(row, ensure_ascii=False), flush=True)
    torch.cuda.empty_cache()
print("SMOKE_DONE", flush=True)
