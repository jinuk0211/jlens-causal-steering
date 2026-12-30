import ast
import os
import re
import sys
import textwrap
import types
from pathlib import Path

import torch

U = "/home/project-b/LJW/uni"
sys.path[:0] = [U + "/vecbase/srv", U + "/ab/r1203/ana"]
assert not torch.cuda.is_available()
torch.set_num_threads(4)
m, AU = sys.argv[1], Path(os.environ["VB_AUTH"])
import ab_core as C
import vb_am
import vb_paper as Q
from transformers import AutoConfig, AutoModelForCausalLM

cfg = AutoConfig.from_pretrained(str(Q.HUB / f"models--{Q.MODELS[m][0]}" / "snapshots" / Q.MODELS[m][1]))
t = cfg.text_config
t.num_hidden_layers, t.layer_types, t.vocab_size = 5, list(t.layer_types[:4]) + ["full_attention"], 512
for k, v in {"hidden_size": 64, "intermediate_size": 96, "vocab_size_per_layer_input": 512, "hidden_size_per_layer_input": 16, "num_kv_shared_layers": 0, "pad_token_id": 0, "bos_token_id": 1, "eos_token_id": 2}.items():
    if hasattr(t, k):
        setattr(t, k, v)
torch.manual_seed(0)
model = AutoModelForCausalLM.from_config(t, dtype=torch.float32).eval()
D, ids = t.hidden_size, torch.randint(3, 500, (1, 20))
H = C.Hooked(model)
B = H.blocks
if m == "g4":
    for b in B:
        b.layer_scalar.data.fill_(0.6)
        b.post_feedforward_layernorm.weight.data = torch.rand(D) + 0.5


def ours(edits):
    H.set_rows([edits], [True])
    past, out = None, []
    with torch.no_grad():
        for i in range(ids.shape[1]):
            o = model(input_ids=ids[:, i:i + 1], past_key_values=past, use_cache=True)
            past = o.past_key_values
            out.append(o.logits[0, -1])
    H.reset()
    return torch.stack(out)


def full():
    with torch.no_grad():
        return model(input_ids=ids, use_cache=False).logits[0]


def same(name, theirs, mine, clean):
    e, c = float((theirs - mine).abs().max()), float((theirs - clean).abs().max())
    print(f"{name}: largest difference in logits {e:.1e}; the edit itself changes them by up to {c:.2f}")
    assert e < 2e-3 * max(1.0, c) and c > 0.02, (name, e, c)


def rowedit(arm, dirs):
    s = open(U + "/ab/r1203/ana/ab_ne.py", encoding="utf-8").read()
    p = vb_am.patch(s)
    i = p.index("    def rowedit(a):")
    ns = {"spec": {"arms": {"a": arm}, "dirs": {"k": {str(l): {"vec": v.tolist(), "norm": 1.0} for l, v in dirs.items()}}}, "C": C, "torch": torch, "H": H}
    exec(textwrap.dedent(p[i:p.index("    C.log(f\"amwin {tag}: arms", i)]), ns)
    return ns["rowedit"]("a")


clean, g = full(), torch.Generator().manual_seed(1)
base = ours({})
print("reading token by token against one pass, no edit: largest difference", f"{float((base - clean).abs().max()):.1e}")
assert (base - clean).abs().max() < 1e-3

mask = {1: torch.zeros(D), 3: torch.zeros(D)}
for l in mask:
    j = torch.randperm(D, generator=g)[:9]
    mask[l][j] = 15.0 * (torch.rand(9, generator=g) * 2 - 1)
src = (AU / ("modeling_gemma2.py" if m == "g4" else "modeling_qwen3.py")).read_text(encoding="utf-8")
cls = [x for x in ast.parse(src).body if isinstance(x, ast.ClassDef) and x.name == ("Gemma2MLP" if m == "g4" else "Qwen3MLP")][0]
fwd = [x for x in cls.body if isinstance(x, ast.FunctionDef) and x.name == "forward"][0]
ns = {"torch": torch}
exec(textwrap.dedent(ast.unparse(fwd)), ns)
old = {}
for l, b in enumerate(B):
    b.mlp.applied_module, b.mlp.activation_mask = "ffn", mask.get(l, torch.zeros(D))
    old[l], b.mlp.forward = b.mlp.forward, types.MethodType(ns["forward"], b.mlp)
theirs = full()
for l, b in enumerate(B):
    b.mlp.forward = old[l]
same("AUSteer, their MLP forward on all tokens", theirs, ours(rowedit({"dir": "k", "c": 1.0, "op": "mul"}, mask)), clean)

v = torch.randn(D, generator=g) * 0.6
ns = {}
exec(compile((AU / "hook_utils.py").read_text(encoding="utf-8").replace("from jaxtyping import Float", "class Float:\n    def __class_getitem__(c, i): return c"), "hook_utils", "exec"), ns)
h = B[3].register_forward_pre_hook(ns["get_activation_addition_input_pre_hook"](vector=v.clone(), coeff=torch.tensor(1.0)))
theirs = full()
h.remove()
same("Refusal direction, their hook at the input of block 3 / ours at the output of block 2", theirs, ours(rowedit({"dir": "k", "c": 1.0}, {2: v})), clean)

fn = [x for x in ast.parse((AU / "helpers.py").read_text(encoding="utf-8")).body if isinstance(x, ast.FunctionDef) and x.name == "add_vector_from_position"][0]
ns = {"t": torch, "torch": torch}
exec(ast.unparse(fn), ns)


def hook(mod, a, o):
    x = o if torch.is_tensor(o) else o[0]
    y = ns["add_vector_from_position"](matrix=x.clone(), vector=v, position_ids=torch.arange(x.shape[1])[None], from_pos=0)
    return y if torch.is_tensor(o) else (y,) + tuple(o[1:])


h = B[2].register_forward_hook(hook)
theirs = full()
h.remove()
same("CAA, their add_vector_from_position at block 2", theirs, ours(rowedit({"dir": "k", "c": 1.0}, {2: v})), clean)
print("APPLY_OK", m)
