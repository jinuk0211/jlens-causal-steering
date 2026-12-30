import json
import os
import sys
import tempfile
from pathlib import Path

import numpy as np
import torch

U = "/home/project-b/LJW/uni"
sys.path[:0] = [U + "/vecbase/srv", U + "/ab/r1203/ana"]
assert not torch.cuda.is_available()
torch.set_num_threads(4)
m, V = sys.argv[1], 6000
import ab_core as C
import vb_paper as Q
import vb_rd as RD
from transformers import AutoConfig, AutoModelForCausalLM, AutoTokenizer

snap = str(Q.HUB / f"models--{Q.MODELS[m][0]}" / "snapshots" / Q.MODELS[m][1])
tok, t = AutoTokenizer.from_pretrained(snap), AutoConfig.from_pretrained(snap).text_config
t.num_hidden_layers, t.layer_types = 5, list(t.layer_types[:4]) + ["full_attention"]
for k, v in {"hidden_size": 32, "intermediate_size": 48, "hidden_size_per_layer_input": 8, "num_kv_shared_layers": 0}.items():
    if hasattr(t, k):
        setattr(t, k, v)
torch.manual_seed(0)
model = AutoModelForCausalLM.from_config(t, dtype=torch.float32).eval()
lm, blocks, _, _ = C.text_model(model)
data = {f"{k}_{s}": json.loads((RD.Z / f"data/rd_{k}_{n}.json").read_text(encoding="utf-8"))[:c] for s, n, c in (("train", "128", 10), ("val", "val32", 4)) for k in ("harmful", "harmless")}
real, seen = RD.base, {}


def base(*a):
    mb = real(*a)
    mb.refusal_toks = [i for i in range(len(tok)) if i % 5 < 3]
    seen["mb"] = mb
    return mb


RD.base = base
kept = {}
RD.filtered = lambda sel, mb, data: kept.update(data) or kept
with tempfile.TemporaryDirectory() as d:
    out = RD.choose(RD.HERE.parent / "third_party/refusal_direction", tok, model, list(blocks), lm.config, RD.NAMES[m], data, Path(d))
    ev = json.loads((Path(d) / "direction_evaluations_filtered.json").read_text())
mb, pos, layer = seen["mb"], out["pos"], out["layer"]
assert (ev[0]["position"], ev[0]["layer"]) == (pos, layer) and layer < 4 and out["dirs"].shape == (len(mb.eoi_toks), 5, 32)
print("candidates left by their rules", len(ev), "| chosen", pos, layer, "| last tokens", [tok.decode([i]) for i in mb.eoi_toks])
got = {l: [] for l in range(5)}
P = len(mb.eoi_toks)
h = [b.register_forward_pre_hook(lambda mod, a, l=l: got[l].append(a[0][0, -P:].detach().clone())) for l, b in enumerate(blocks)]
one = lambda q: tok.apply_chat_template([{"role": "user", "content": q}], add_generation_prompt=True, enable_thinking=False, tokenize=True, return_dict=True)["input_ids"]
mean = {}
with torch.no_grad():
    for k in ("harmful_train", "harmless_train"):
        for l in got:
            got[l].clear()
        lg = [model(input_ids=torch.tensor([one(q)])).logits[0, -1] for q in kept[k]]
        mean[k] = torch.stack([torch.stack(got[l]).double().mean(0) for l in range(5)], 1)
        b = mb.tokenize_instructions_fn(kept[k])
        assert torch.allclose(mb.model(input_ids=b.input_ids, attention_mask=b.attention_mask).logits[:, -1], torch.stack(lg), atol=1e-4)
for x in h:
    x.remove()
want = (mean["harmful_train"] - mean["harmless_train"]).numpy()
print("all directions against a plain computation: largest difference", f"{np.abs(want - out['dirs']).max():.1e}", "of", f"{np.abs(want).max():.1e}")
assert np.allclose(want, out["dirs"], atol=1e-5) and np.abs(want[:, 1:]).max(-1).min() > 1e3 * np.abs(want - out["dirs"]).max()
assert np.array_equal(out["raw"], out["dirs"][pos, layer]) and np.array_equal(out["refusal"][:-1], out["dirs"][pos, 1:]) and np.isnan(out["refusal"][-1]).all()
print("RD_OK", m)
