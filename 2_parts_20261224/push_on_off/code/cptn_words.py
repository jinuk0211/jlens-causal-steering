"""Meaning (J-lens top words) of every node in the segment and family sets, on the CPU only (no GPU memory). Same readout as cptn_dense. Usage: CUDA_VISIBLE_DEVICES= python cptn_words.py wide"""
import json, os, sys, gzip
from pathlib import Path
assert os.environ.get("CUDA_VISIBLE_DEVICES") == ""
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "agentbench2-research" / "code")]
import torch
import ab_core as AB
import cptn_dense as D
from cptn_dense import K, N, W, Dense, nm
from huggingface_hub import hf_hub_download
from transformers import AutoTokenizer, AutoModelForCausalLM
d = Path(sys.argv[1])
torch.set_num_threads(12)
tok = AutoTokenizer.from_pretrained(AB.MODEL, revision=AB.REV)
model = AutoModelForCausalLM.from_pretrained(AB.MODEL, revision=AB.REV, dtype=torch.float16).eval()
for p in model.parameters():
    p.requires_grad_(False)
spec = K.CT.norm_spec(json.load(gzip.open(HERE / "UNITS_cn256_rfork.json.gz", "rt", encoding="utf-8"))["units"][0]["spec"])
C = Dense(model, 2)
C.label({l: [int(x[0]) for x in v] for l, v in spec["pool"].items()})
ds = W.make_sets(C, json.load(open(d / "wide_items.json", encoding="utf-8")), d)[4]
S = json.load(open(d / "seg_sets.json"))
V = sorted({tuple(c[:3]) for k, v in S.items() if k[:2] in ("A_", "M_") for c in v} | {tuple(c) for c in S["path12"]}, key=lambda c: (c[0], -c[1], c[2]))
U = N.directions(C, V, ds)
vec = [(c[0], C.layers[c[0]].mlp.down_proj.weight[:, c[2]].float() * float(U[c][0].sign() or 1) if c[1] == 0 else C.oproj[c[0]].weight.float()[:, C.sl(c)] @ U[c].float()) for c in V]
lz = torch.load(hf_hub_download(AB.LENS_REPO, AB.LENS_FILE, revision=AB.LENS_REV), map_location="cpu", weights_only=True)
out = {nm(c): {"w": x["w"][:6], "pool": int(C.part[C.index[c]]) == 0} for c, x in zip(V, K.Reader(model, lz["J"], 12).readout(vec, [0], [0], tok))}
json.dump(out, open(d / "seg_words.json", "w", encoding="utf-8"), ensure_ascii=False)
old = {n["n"]: n["w"] for n in json.load(open(d / "dense_net.json", encoding="utf-8"))["nodes"]}
both = [n for n in out if n in old]
print(len(out), "nodes read;", sum(out[n]["w"][0] == old[n][0] for n in both), "of", len(both), "have the same first word as in the dense run")
