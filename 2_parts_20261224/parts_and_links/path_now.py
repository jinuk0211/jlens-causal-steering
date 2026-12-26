"""CPU: the nodes of the shared unpushed path (cptn_wide.py all_64), per word family, with J-lens words. Usage: python path_now.py wide OUT.json"""
import json, sys, gzip, collections, os
os.environ["CUDA_VISIBLE_DEVICES"] = ""
from pathlib import Path
import torch
sys.path.insert(0, "/workspace/agentbench2-research/code")
import ab_core as AB, cptn_wide as W
from transformers import AutoTokenizer, Qwen3_5ForConditionalGeneration
from huggingface_hub import hf_hub_download
torch.set_num_threads(16)
AB.patch_gdn()
d = Path(sys.argv[1])
tok = AutoTokenizer.from_pretrained(AB.MODEL, revision=AB.REV)
m = Qwen3_5ForConditionalGeneration.from_pretrained(AB.MODEL, revision=AB.REV, dtype=torch.float32)
m.model.visual = None
spec = json.load(gzip.open("UNITS_cn256_rfork.json.gz", "rt"))["units"][0]["spec"]
C = W.Wide(m, 1)
C.label({int(l): [int(x[0]) for x in v] for l, v in spec["pool"].items()})
items = json.load(open(d / "wide_items.json"))
S, shared, sc, fs, ds, pos = W.make_sets(C, items, d)
R = W.K.Reader(m, torch.load(hf_hub_download(AB.LENS_REPO, AB.LENS_FILE, revision=AB.LENS_REV), map_location="cpu", weights_only=True)["J"], 16)
want = {tuple(c) for c in C.ids_of(S["all_64"])}
for v in list(fs.values()):
    want |= {tuple(c) for c in C.ids_of(C.top(v, 14))}
want |= {tuple(c) for c in C.ids_of(C.top(shared, 24, C.cl < 8))} | {tuple(c) for c in C.ids_of(C.top(shared, 24, C.part == 0))}
V, info = [], []
for l, g, j in sorted(want):
    hd = 1 if g == 0 else C.hd[l]
    v = ds[(l, g)][j * hd:(j + 1) * hd].float()
    V.append((l, m.model.language_model.layers[l].mlp.down_proj.weight[:, j].float() * v[0].sign() if g == 0 else C.oproj[l].weight.float()[:, j * hd:(j + 1) * hd] @ v))
    i = C.index[(l, g, j)]
    info.append({"n": f"L{l} {'NH'[g]}{j}", "part": W.K.PARTN[int(C.part[i])], "s": round(float(shared[i]), 3), "all64": bool(S["all_64"][i]), "fam": {f: round(float(x[i]), 3) for f, x in fs.items()},
                 "rank": {f: int((x > x[i]).sum()) + 1 for f, x in fs.items()}, "pos": {s: round(float(x[i]), 2) for s, x in pos.items()}})
for e, r in zip(info, R.readout(V, [0], [0], tok)):
    e["w"] = r["w"]
json.dump(info, open(sys.argv[2], "w"), ensure_ascii=False)
print("PATH_NOW_OK", len(info))
