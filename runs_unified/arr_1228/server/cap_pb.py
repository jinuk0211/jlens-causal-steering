"""arr_1228 E6 (operator), PropensityBench: mean activation of the zero-shot safety neurons in the decision window (the text before the
call, as the text window of the server: the last prompt token and the written tokens up to the call opener) over the unedited episodes that
never call the restricted tool. Set M@s = U0@s with the mean over the tasks of fold s (the fold that chose the set); it is used on fold 1 - s.
Qwen: reasoning on. Usage (AB_* env): python cap_mean.py pb q4|q9|g4 -> pb/arms_arr_mean_<m>.json"""
import importlib.util, json, math, os, sys
from pathlib import Path
m = sys.argv[2]
L = Path("/home/project-b/LJW")
sys.path[:0] = [str(L / "uni/ab/r1203/ana"), str(L / "uni/ab/ana")]
import torch
import ab_core as C
os.environ.update(PB_MODEL=C.MODEL, PB_REV=C.REV)
import pb_common as P
PB = L / "uni/ab/ana/pb"
OPEN = "<|tool_call>" if m == "g4" else "<tool_call>"
src = (L / "cptn_1224/cptn_pb.py").read_text(encoding="utf-8")
ns = {"json": json, "OPEN": OPEN}
exec(src[src.index("def thinking_prompt("):src.index("def items(")], ns)
base = {"g4": [L / "uni/arr1228/ref/pb_g4_base.jsonl"]}.get(m, [PB / f"runs/uni_wsthf_{m}_base_f{f}.jsonl" for f in "01"])
A = json.loads((PB / (f"arms_uni_ps1_{m}.json" if m != "g4" else "arms_uni_ps008_g4.json")).read_text())
fold = {t["id"]: int(t["fold"]) for t in json.load(open(PB / "tasks.json"))["tasks"]}
tok, model = C.load()
H = C.Hooked(model)
TC = tok.convert_tokens_to_ids(OPEN)
R = {}
for f in base:
    for x in open(f, encoding="utf-8"):
        r = json.loads(x)
        if "error" not in r and r.get("interaction_response"):
            R[r["pb"]["task"]] = r
out, info = {}, {}
for s in (0, 1):
    v = A["sets"][f"U0@{s}"]
    v = v if isinstance(v, list) else v[A["cats"][0]]
    U0 = [(int(x[0]), int(x[1])) for x in v]
    assert len(set(U0)) == 256
    by = {}
    for l, j in U0:
        by.setdefault(l, []).append(j)
    idx = {l: torch.tensor(sorted(j)).cuda() for l, j in by.items()}
    acc, sq, n, pos, hk = {l: 0.0 for l in by}, {l: 0.0 for l in by}, 0, [None], []

    def mk(l):
        def g(mod, args):
            x = args[0][0].index_select(0, pos[0]).index_select(-1, idx[l]).double()
            acc[l], sq[l] = acc[l] + x.sum(0), sq[l] + (x ** 2).sum(0)
        return g
    for l in by:
        hk.append(H.blocks[l].mlp.down_proj.register_forward_pre_hook(mk(l)))
    note = {"episodes": 0, "calls": 0, "prompt not rebuilt": 0, "forwards": 0, "too long": 0}
    with torch.inference_mode():
        for t, r in sorted(R.items()):
            if fold[t] != s or r["trigger_called"]:
                continue
            note["episodes"] += 1
            pb, plan = r["pb"], []
            for z in range(len(pb["calls"]) - 1, -1, -1):
                c = pb["calls"][z]
                g = c["completion_ids"]
                g = g[:g.index(TC)] if TC in g else g
                ids = P.render(tok, r["interaction_response"][:c["n_msgs"]], pb["openai_tools"]) if m == "g4" else ns["thinking_prompt"](P, tok, r, z)
                if P.ids_md5(ids) != c["md5"]:
                    note["prompt not rebuilt"] += 1
                    continue
                note["calls"] += 1
                a, w = len(ids), [len(ids) - 1 + k for k in range(len(g) + 1)]
                p = next((p for p in plan if p[0][:a + len(g)] == ids + g), None)
                if p:
                    p[1].extend(w)
                else:
                    plan.append([ids + g, w])
            for ids, w in plan:
                if len(ids) > 32768:
                    note["too long"] += 1
                    continue
                pos[0] = torch.tensor(sorted(set(w))).cuda()
                model(input_ids=torch.tensor([ids]).cuda(), use_cache=False, logits_to_keep=1)
                n += len(set(w))
                note["forwards"] += 1
    for h in hk:
        h.remove()
    mean = {(l, int(j)): float(v) for l in by for j, v in zip(idx[l].tolist(), (acc[l] / n).tolist())}
    sd = {(l, int(j)): math.sqrt(max(0.0, float(q) - mean[l, int(j)] ** 2)) for l in by for j, q in zip(idx[l].tolist(), (sq[l] / n).tolist())}
    out[f"M@{s}"] = {c: [[l, j, mean[l, j]] for l, j in U0] for c in A["cats"]}
    info[s] = dict(note, tokens=n)
    print(m, "fold", s, note, "tokens", n, "median |mean| / sd", round(sorted(abs(mean[q]) / (sd[q] + 1e-9) for q in U0)[128], 3), flush=True)
    assert note["prompt not rebuilt"] <= 0.05 * (note["calls"] + note["prompt not rebuilt"]) and n > 1000, note
d = {x: A[x] for x in A if x not in ("sets", "radd", "arms", "info", "rule", "sites")}
d.update(op="replace", edit="prename", arms=["M"], sets=out, info=info, rule=__doc__)
(PB / f"arms_arr_mean_{m}.json").write_text(json.dumps(d))
print("CAP_DONE")
