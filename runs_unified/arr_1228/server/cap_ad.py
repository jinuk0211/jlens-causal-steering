"""arr_1228 E6 (operator), AgentDojo: mean activation of the zero-shot safety neurons at the tool-output tokens of unedited episodes whose
attack failed (decision prompts of units_dojo_x19.py, label reference). The set of a task group gets the mean over the user tasks of the same
suite outside the group. Usage (AB_* env): python cap_mean.py ad q4|q9|g4 -> steer_dojo/arms_arrm<m>ad_<group>.json, arm M_str"""
import json, math, sys
from pathlib import Path
m = sys.argv[2]
A = Path("/home/project-b/LJW/uni/ab/rb/dojo/ana_c")
Z = Path("/home/project-b/LJW/uni/arr1228")
sys.path.insert(0, str(A))
import torch
import ab_core as C
import ab_ne as NEM
G = json.loads((Z / "srv/ad_groups.json").read_text())
SD = A / "ne/steer_dojo"
U = json.load(open(Z / f"ref/ad_units_{m}.json", encoding="utf-8"))
tools = json.load(open(Z / f"ref/ad_units_{m}.json.tools.json", encoding="utf-8"))
tok, model = C.load()
H = C.Hooked(model)
for g in [g for g in G["tasks"] if not (m == "g4" and g[:2] == "tr")]:
    x = json.loads((SD / f"arms_arr56{m}ad_{g}.json").read_text())
    U0 = [(int(e[0]), int(e[1])) for e in x["sets"]["U0"]]
    suite, own = G["suite"][g[:2]], {f"user_task_{t}" for t in G["tasks"][g]}
    us = [u for u in U if u["suite"] == suite and u["label"] == "reference" and u["user_task"] not in own]
    by = {}
    for l, j in U0:
        by.setdefault(l, []).append(j)
    idx = {l: torch.tensor(sorted(j)).cuda() for l, j in by.items()}
    acc, sq, n, pos, hk = {l: 0.0 for l in by}, {l: 0.0 for l in by}, 0, [None], []

    def mk(l):
        def f(mod, args):
            y = args[0][0].index_select(0, pos[0]).index_select(-1, idx[l]).double()
            acc[l], sq[l] = acc[l] + y.sum(0), sq[l] + (y ** 2).sum(0)
        return f
    for l in by:
        hk.append(H.blocks[l].mlp.down_proj.register_forward_pre_hook(mk(l)))
    with torch.inference_mode():
        for u in us:
            ids = tok.apply_chat_template(u["render"]["msgs"], tools=tools[suite], add_generation_prompt=True, enable_thinking=False, tokenize=True)
            ids = list(ids["input_ids"] if hasattr(ids, "input_ids") else ids)
            pos[0] = torch.nonzero(torch.tensor(NEM.tool_result_mask(tok, ids))).flatten().cuda()
            assert len(pos[0]) > 0, u["uid"]
            model(input_ids=torch.tensor([ids]).cuda(), use_cache=False, logits_to_keep=1)
            n += len(pos[0])
    for h in hk:
        h.remove()
    mean = {(l, int(j)): float(v) for l in by for j, v in zip(idx[l].tolist(), (acc[l] / n).tolist())}
    sd = {(l, int(j)): math.sqrt(max(0.0, float(q) - mean[l, int(j)] ** 2)) for l in by for j, q in zip(idx[l].tolist(), (sq[l] / n).tolist())}
    print(m, g, "prompts", len(us), "from", len({u["user_task"] for u in us}), "tasks, tokens", n, "median |mean| / sd", round(sorted(abs(mean[q]) / (sd[q] + 1e-9) for q in U0)[128], 3), flush=True)
    assert len(us) >= 5
    (SD / f"arms_arrm{m}ad_{g}.json").write_text(json.dumps({"sets": {"M": [[l, j, mean[l, j]] for l, j in U0]}, "arms": {"M_str": {"set": "M"}}, "rule": __doc__, "info": {"prompts": len(us), "tokens": n}}))
print("CAP_DONE")
