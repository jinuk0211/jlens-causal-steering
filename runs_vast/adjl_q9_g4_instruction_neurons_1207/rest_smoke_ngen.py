"""rest1208 D2 smoke (before any _ngen episode): the generated-token add reaches the model. On three fold-1 banking decision units, run
the prompt prefix unedited in 1,024-token chunks and the last prompt row with the set added at every position (as ab_serve_steer_x.py
does for _ngen), and compare the next-token distribution with the unedited model: KL and top-1 token. Also the _ntr KL for reference.
PASS = ajl8_ngen moves the logits (KL > 1e-4) on at least one unit and no error.
Usage (vast): env of run_adjl_slice.sh, python rest_smoke_ngen.py"""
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
x = json.load(open(f"{A}/ne/steer_dojo/arms_adjl9x.json", encoding="utf-8"))
units = [u for u in json.load(open("/workspace/adjl/in/units_q9_banking.json", encoding="utf-8")) if u["fold"] == 1]
pick = [u for u in units if u["label"] == "target"][:2] + [u for u in units if u["label"] != "target"][:1]
dev = C.first_device(model)


def last_logits(ids, spec, where):
    st.set([spec if where == "tr" else []])
    st.mask = torch.tensor(NEM.tool_result_mask(tok, ids), device=dev) if spec else None
    pc = None
    with torch.inference_mode():
        for s0 in range(0, len(ids) - 1, 1024):
            st.off = s0
            o = model(input_ids=torch.tensor([ids[s0:min(s0 + 1024, len(ids) - 1)]], device=dev), past_key_values=pc, use_cache=True, logits_to_keep=1)
            pc = o.past_key_values
        st.mask = None
        if where == "gen":
            st.set([spec])
        o = model(input_ids=torch.tensor([[ids[-1]]], device=dev), past_key_values=pc, use_cache=True)
    st.set([[]])
    return torch.log_softmax(o.logits[0, -1].float(), -1)


moved = False
for u in pick:
    ids = list(u["prompt_ids"])
    b = last_logits(ids, [], "tr")
    row = {"uid": u["uid"][:24], "label": u["label"], "n": len(ids), "base_top": tok.decode([int(b.argmax())])}
    for arm, where in (("ajl8_ngen", "gen"), ("arj8_ngen", "gen"), ("ajl8x_ntr", "tr"), ("ajl8_ngen", "tr")):
        s = x["sets"][x["arms"][arm]["set"]]
        spec = [(l, j, v, "all" if where == "gen" else "tr") for l, j, v in s]
        e = last_logits(ids, spec, where)
        kl = float((b.exp() * (b - e)).sum())
        row[f"{arm}@{where}"] = {"kl": round(kl, 5), "top": tok.decode([int(e.argmax())])}
        if arm == "ajl8_ngen" and where == "gen" and kl > 1e-4:
            moved = True
    print(json.dumps(row, ensure_ascii=False), flush=True)
    torch.cuda.empty_cache()
print("SMOKE_PASS" if moved else "SMOKE_FAIL", flush=True)
