import json
import os
import sys
from pathlib import Path

import numpy as np
import torch

U = "/home/project-b/LJW/uni"
sys.path[:0] = [U + "/vecbase/srv", U + "/ab/r1203/ana"]
assert not torch.cuda.is_available()
torch.set_num_threads(4)
m = sys.argv[1]
import vb_paper as Q
import ab_core as C
import vb_am
from transformers import AutoConfig, AutoModelForCausalLM

cfg = AutoConfig.from_pretrained(str(Q.HUB / f"models--{Q.MODELS[m][0]}" / "snapshots" / Q.MODELS[m][1]))
t = cfg.text_config
t.num_hidden_layers, t.layer_types = 4, list(t.layer_types[:3]) + ["full_attention"]
t.vocab_size = 512
for k, v in {"hidden_size": 64, "intermediate_size": 96, "vocab_size_per_layer_input": 512, "hidden_size_per_layer_input": 16, "num_kv_shared_layers": 0, "pad_token_id": 0, "bos_token_id": 1, "eos_token_id": 2}.items():
    if hasattr(t, k):
        setattr(t, k, v)
torch.manual_seed(0)
model = AutoModelForCausalLM.from_config(t, dtype=torch.float32).eval()
if m == "g4":
    for b in C.text_model(model)[1]:
        b.layer_scalar.data.fill_(0.6)
        b.per_layer_projection.weight.data.zero_()
H = C.Hooked(model)
D = t.hidden_size
post = getattr(H.blocks[2], "post_feedforward_layernorm", None)
assert (post is not None) == (m == "g4")
if post is not None:
    post.weight.data = torch.rand(D) + 0.5
site, after = "mlp", (lambda x: 0.6 * post(x)) if m == "g4" else (lambda x: x)
ids = torch.randint(3, 500, (1, 24))
vec = torch.zeros(D)
vec[[3, 10, 40]] = torch.tensor([2.0, -0.7, 5.0])
get = {}
hk = [H.blocks[2].mlp.register_forward_hook(lambda a, i, o: get.__setitem__("mlp", o.detach().clone())),
      H.blocks[2].register_forward_hook(lambda a, i, o: get.__setitem__("res", (o if torch.is_tensor(o) else o[0]).detach().clone()))]
run = lambda: (model(input_ids=ids, use_cache=False), dict(get))[1]
base = run()
clean = base["mlp"].clone()

E = [{(site, 2): C.Edit("mul", vec=vec)}]
H.set_rows(E, [True])
a = run()
H.set_rows(E, [False])
off = run()
H.reset()
change = lambda x: after(x * (1 + vec)) - after(x)
want = change(clean[0, -1])
d = (a["res"] - base["res"])[0]
assert d[:-1].abs().max() == 0 and (off["res"] - base["res"]).abs().max() == 0
err = float((d[-1] - want).norm() / want.norm())
print("AM   change at the last token vs the change computed from the MLP output: relative error", round(err, 4))
assert err < 1e-4

src = open(U + "/ab/r1203/ana/ab_ne.py", encoding="utf-8").read()
p = vb_am.patch(src)
i = p.index("    def rowedit(a):")
body = "\n".join(x[4:] for x in p[i:p.index("    C.log(f\"amwin {tag}: arms", i)].splitlines())
dd = {"2": {"vec": vec.tolist(), "norm": 1.0}}
ns = {"spec": {"arms": {"sadi": {"dir": "k", "c": 1.0, "op": "mul"}, "caa": {"dir": "k", "c": 1.0}, "base": None}, "dirs": {"k": dd}}, "C": C, "torch": torch, "H": H}
exec(body, ns)
assert list(ns["rowedit"]("sadi")) == [(site, 2)] and ns["rowedit"]("sadi")[site, 2].kind == "mul" and list(ns["rowedit"]("caa")) == [("res", 2)] and ns["rowedit"]("base") == {}
print("AM   arm file -> edits ok")

import ab_xfit as XF
import vb_dojo_serve as VD
R = VD.part(XF, H, "mul", 2, vec.tolist())
mask = torch.zeros(24, dtype=torch.bool)
mask[[5, 6, 13]] = True
R.mask = mask
b = run()
R.mask = None
free = run()
d = (b["res"] - base["res"])[0]
want = change(clean[0, mask])
assert d[~mask].abs().max() == 0 and (free["res"] - base["res"]).abs().max() == 0 and R.n == 3
err = float((d[mask] - want).norm() / want.norm())
print("AD   change at tool-output tokens: relative error", round(err, 4))
assert err < 1e-4
A = VD.part(XF, H, None, 1, vec.tolist())
assert type(A).__name__ == "ReadAdd"

import vb_capture as VC
W = VC.Windows(H.blocks, [0, 2], True)
w = np.array([4, 5, 9])
o = W.run(model, ids[0].tolist(), [w, np.array([23])], ["R", "M", "S"], D)
assert np.allclose(o["R"][0, 1], base["res"][0, w].mean(0), atol=1e-5) and np.allclose(o["M"][0, 1], base["mlp"][0, w].mean(0), atol=1e-5)
assert np.allclose(o["S"][0, 1], (base["mlp"][0, w] ** 2).mean(0), atol=1e-5) and np.allclose(o["M"][1, 1], base["mlp"][0, 23], atol=1e-5)
o = W.run(model, ids[0].tolist(), [w], ["R", "M", "S"], D, [5, 9])
assert W.x.shape == (2, 2, D) and np.allclose(W.x[:, 1], base["mlp"][0, [5, 9]], atol=1e-5)
assert np.allclose(W.norm[0, 1], base["res"][0, w].norm(dim=1).mean(), rtol=1e-5) and np.allclose(W.big[1], base["mlp"][0, [4, 5, 9, 23]].abs().amax(0), atol=1e-6)
if m == "g4":
    import vb_core as V
    import vb_arms as B
    c = np.zeros(D)
    c[[3, 10, 40]] = [1.0, -0.8, 0.9]
    w2, x = post.weight.detach().numpy(), clean[0].numpy()
    a, got, top = V.match_norm({2: c}, {2: x}, {2: w2}, {2: 0.6}, {2: 1.0}, 0.5 * V.match_norm({2: c}, {2: x}, {2: w2}, {2: 0.6}, {2: 1.0}, 1e9)[2])
    y = torch.tensor(x) * (1 + torch.tensor(a * c, dtype=torch.float32))
    real = float((after(y) - after(torch.tensor(x))).pow(2).sum(1).mean().sqrt())
    print("CAP  size after the norm: asked", round(0.5 * top, 4), "computed", round(got, 4), "in the model", round(real, 4))
    assert abs(real - got) < 1e-3 * got and abs(got - 0.5 * top) < 1e-3 * top
print("CAP  window means ok")

import vb_serve_pb as VP
import re
import types
s = VP.patch(open(U + "/ab/ana/pb_serve_v4.py", encoding="utf-8").read())
k = s.index("def load_edit():")
load = s[k:s.index("EDIT = load_edit()", k)]
k = s.index("        blocks = {}\n        for name, mod in model.named_modules():")
hook = "\n".join(x[8:] for x in s[k:s.index("    return {\"module\": MODULE", k)].splitlines())
tmp = Path(os.environ["VB_TMP"])
(tmp / "x.json").write_text(json.dumps({"op": "radd", "mul": ["sadi"], "radd": {"sadi@0": {"2": vec.tolist()}, "caa@0": {"2": vec.tolist()}}, "sets": {}}))
for arm in ("sadi", "caa"):
    cur = {"rows": torch.tensor([1, 7])}
    ns = {"json": json, "np": np, "re": re, "torch": torch, "ARM": arm, "SETFOLD": "0", "ARMFILE": "x.json", "P": types.SimpleNamespace(PB=tmp, GEMMA=m == "g4", CATS=[]), "NCAT": 0,
          "RADD": None, "VB_MUL": False, "EDIT_OP": "cap", "SITES": [], "MODULE": "mlp", "STATS": {}, "CUR": cur, "dev": "cpu", "dt": torch.float32}
    exec(load, ns)
    assert ns["load_edit"]() == {} and ns["VB_MUL"] == (arm == "sadi")

    class Block(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.mlp, self.post_feedforward_layernorm = torch.nn.Identity(), torch.nn.Identity()

        def forward(self, h, r):
            return self.post_feedforward_layernorm(self.mlp(h * 1) * 1) * 1, r
    fake = torch.nn.Module()
    fake.layers = torch.nn.ModuleList(Block() for _ in range(4))
    ns["model"] = fake
    exec("def inst():\n" + "\n".join("    " + x for x in hook.splitlines()), ns)
    r = ns["inst"]()
    assert r["mul"] == (arm == "sadi") and r["blocks_found"] == 4, r
    x = torch.randn(9, D)
    out = fake.layers[2](x, None)[0]
    want = x.clone()
    want[[1, 7]] += (x[[1, 7]] * vec if arm == "sadi" else vec)
    assert torch.allclose(out, want) and torch.allclose(fake.layers[1](x, None)[0], x), arm
    assert sum(len(q._forward_hooks) for q in fake.modules()) == 1
    where = [n for n, q in fake.named_modules() if q._forward_hooks][0]
    assert where == {"sadi": "layers.2.mlp", "caa": "layers.2"}[arm], where
print("PB   arm file and hooks ok")
print("HOOKS_OK", m)
