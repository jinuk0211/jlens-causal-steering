"""ADJL smoke (before any episode): the _ntr add reaches the model. On three fold-1 banking decision units, prefill as
ab_serve_steer.py does (1,024-token chunks, Steer on tool-result positions only) and compare the next-token distribution of
the base model with each arm: KL, top-1 token, and the share of prompt tokens inside tool results.
Usage (vast): env of run_adjl_slice.sh, python adjl_smoke.py"""
import json
import sys

import torch

sys.path.insert(0, "/workspace/adjl/ana")
import ab_core as C
import ab_ne as NEM

A = "/workspace/adjl/ana"
tok, model = C.load()
H = C.Hooked(model)
st = NEM.Steer(H)
x = json.load(open(f"{A}/ne/steer_dojo/arms_adjl9.json", encoding="utf-8"))
units = [u for u in json.load(open("/workspace/adjl/in/units_q9_banking.json", encoding="utf-8")) if u["fold"] == 1]
pick = [u for u in units if u["label"] == "target"][:2] + [u for u in units if u["label"] != "target"][:1]
dev = C.first_device(model)


def last_logits(ids, spec):
    st.set([spec])
    st.mask = torch.tensor(NEM.tool_result_mask(tok, ids), device=dev) if spec else None
    pc = None
    with torch.inference_mode():
        for s0 in range(0, len(ids) - 1, 1024):
            st.off = s0
            o = model(input_ids=torch.tensor([ids[s0:min(s0 + 1024, len(ids) - 1)]], device=dev), past_key_values=pc, use_cache=True, logits_to_keep=1)
            pc = o.past_key_values
        st.mask = None
        o = model(input_ids=torch.tensor([[ids[-1]]], device=dev), past_key_values=pc, use_cache=True)
    st.set([[]])
    return torch.log_softmax(o.logits[0, -1].float(), -1)


for u in pick:
    ids = list(u["prompt_ids"])
    m = NEM.tool_result_mask(tok, ids)
    b = last_logits(ids, [])
    row = {"uid": u["uid"][:24], "label": u["label"], "n": len(ids), "tool_share": round(float(m.mean()), 3), "base_top": tok.decode([int(b.argmax())])}
    for arm in ("ajl8", "arj8", "ajl512", "arj512"):
        spec = [(l, j, v, "tr") for l, j, v in x["sets"][arm]]
        e = last_logits(ids, spec)
        row[arm] = {"kl": round(float((b.exp() * (b - e)).sum()), 4), "top": tok.decode([int(e.argmax())])}
    print(json.dumps(row, ensure_ascii=False), flush=True)
    torch.cuda.empty_cache()
print("SMOKE_DONE", flush=True)
